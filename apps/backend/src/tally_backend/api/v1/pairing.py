"""The connector's half of QR pairing: unauthenticated, by necessity.

A connector that has never been paired holds no credential, so the two routes it
needs here cannot require one. That makes this the second unauthenticated
surface in the product after ``public``, and it is kept in its own module for
the same reason -- what a caller with no token can reach should be a file, not
the result of a search.

What is actually exposed:

``POST /v1/pairing/claims``
    Ask for a code. Returns two random strings and nothing else. It reads no
    customer data, and cannot: at this point the caller is not associated with
    an account and neither is the row it creates.

``POST /v1/pairing/claims/collect``
    Present a code *and* the token that only the machine which asked for it
    holds, and receive the pairing an admin has since attached to it. Once.

``POST /v1/pairing/claims/sign-in``
    The same machine, holding the same code and token, plus an admin's email
    and password typed into the PC itself. It adopts the claim exactly as a scan
    from the app would, and the machine collects on the poll it already runs.

Neither of the first two routes takes anything an attacker can vary usefully.
A caller with no code learns nothing; a caller who photographed a code off a
shop screen still cannot collect, because the token never appeared on that
screen. The sign-in does take a password, so it shares the sign-in rate limit
(``RateLimitMiddleware``) and is no more of a guessing surface than
``/v1/auth/login`` already is.

The counterpart routes -- the ones that decide *which account* a claim belongs
to -- are in ``connectors.py`` behind an admin token, which is the whole point:
the unauthenticated half can create a waiting machine, and only a signed-in
owner can give it access to any books.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.errors import NotFound, PermissionDenied
from ...db.models import Connector, ConnectorStatus, Role
from ...services.audit import record
from ...services.entitlements import require_changes
from ...services.pairing import PairingService, seconds_until
from ..deps import AuthServiceDep, SessionDep
from ..schemas import (
    ClaimCollectRequest,
    ClaimCollectResponse,
    ClaimSignInRequest,
    ClaimSignInResponse,
    OpenClaimRequest,
    OpenClaimResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pairing", tags=["pairing"])


@router.post("/claims", response_model=OpenClaimResponse, status_code=status.HTTP_201_CREATED)
async def open_claim(
    payload: OpenClaimRequest, session: SessionDep, request: Request
) -> OpenClaimResponse:
    """Register a pairing claim for a connector that has no credentials yet."""
    service = PairingService(session, request.app.state.secret_box)
    claim = await service.open_claim(
        hostname=payload.hostname,
        os_name=payload.os,
        connector_version=payload.connector_version,
    )
    logger.info("pairing claim opened for %r", payload.hostname or "unnamed machine")
    return OpenClaimResponse(
        code=claim.code,
        token=claim.token,
        expires_in_seconds=seconds_until(claim.expires_at),
    )


@router.post("/claims/sign-in", response_model=ClaimSignInResponse)
async def sign_in_claim(
    payload: ClaimSignInRequest,
    session: SessionDep,
    auth: AuthServiceDep,
    request: Request,
) -> ClaimSignInResponse:
    """Adopt this PC's claim with an admin's email and password, typed at the PC.

    The keyboard half of pairing, beside the camera half in ``connectors.py``,
    and the same decision with the same checks: an admin, of an account that
    may grow. The password is used for this one request. Nothing on the PC
    keeps it and nothing here turns it into a session -- the machine ends up
    with its own connector secret, collected over TLS exactly as after a scan,
    so the admin changing their password later does not take the shop offline.
    """
    service = PairingService(session, request.app.state.secret_box)
    # The machine before the person: the code is on a screen anybody can see,
    # and only the PC that drew it holds the token.
    claim = await service.claim_for_machine(code=payload.code, token=payload.token)

    user = await auth.authenticate(email=payload.email, password=payload.password)
    membership = await auth.primary_membership(user)
    if not membership.role.allows(Role.ADMIN):
        raise PermissionDenied(
            f"role {membership.role} cannot adopt a connector",
            user_message=(
                "Only an admin can connect this computer. Sign in as an admin, "
                "or scan the code from the app."
            ),
        )
    if user.must_change_password:
        # A temporary password was seen by whoever issued it. It is good enough
        # to reach the screen that replaces it, not to attach a PC to the books.
        raise PermissionDenied(
            "temporary password used to adopt a connector",
            user_message=(
                "Set your own password in the Prime Analyst app first, then sign "
                "in here with it."
            ),
        )
    org = membership.organisation
    require_changes(org)

    previous = await _awaiting_repair(session, payload.connector_id, org.id)
    if previous is not None:
        await service.readopt(claim, previous)
        connector, action = previous, "connector.sign_in_existing"
    else:
        connector = await service.adopt(
            claim, org_id=org.id, name=claim.hostname or "Tally PC"
        )
        action = "connector.sign_in"

    await record(
        session,
        action=action,
        org_id=org.id,
        user_id=user.id,
        detail={"connector_id": connector.id, "hostname": claim.hostname},
        request=request,
    )
    logger.info("connector %s adopted by sign-in at the PC", connector.id)
    return ClaimSignInResponse(connector_id=connector.id, name=connector.name)


async def _awaiting_repair(
    session: AsyncSession, connector_id: str, org_id: str
) -> Connector | None:
    """The row this PC held before, when the app has asked for it to be re-paired.

    Only then. Signing in again after "re-pair this computer" must keep the row,
    or the shop's companies fork into two half-synced copies. Any other old id
    -- another business's, or a PC that was removed -- gets a new row, which is
    what adding the PC again in the app would have done.
    """
    if not connector_id:
        return None
    connector = await session.get(Connector, connector_id)
    if (
        connector is None
        or connector.org_id != org_id
        or connector.status is ConnectorStatus.REVOKED
        or connector.repair_requested_at is None
    ):
        return None
    return connector


@router.post("/claims/collect", response_model=ClaimCollectResponse)
async def collect_claim(
    payload: ClaimCollectRequest, session: SessionDep, request: Request
) -> ClaimCollectResponse:
    """Collect the credentials an admin attached to this claim.

    A POST rather than a GET despite reading, because it is not idempotent:
    collection is single-use and consumes the claim. A GET would also put a
    pairing secret in every proxy log between the shop and here.
    """
    service = PairingService(session, request.app.state.secret_box)
    pairing = await service.collect(code=payload.code, token=payload.token)

    if pairing is None:
        # The normal answer while the owner is still walking to the PC with
        # their phone. The connector polls on it, so it must not be an error.
        return ClaimCollectResponse(status="pending")

    connector = await session.get(Connector, pairing.connector_id)
    if connector is None:
        # Claimed, then the connector was deleted before the PC collected.
        # Refusing beats handing over a credential for a row that is gone.
        raise NotFound(
            f"connector {pairing.connector_id} no longer exists",
            user_message="That Tally PC was removed before it finished pairing.",
        )

    logger.info("connector %s collected its pairing", connector.id)
    return ClaimCollectResponse(
        status="ready",
        connector_id=pairing.connector_id,
        secret=pairing.secret,
        name=connector.name,
    )
