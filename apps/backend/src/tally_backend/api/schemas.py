"""Request and response models for the public API.

Kept separate from the ORM so the wire shape is a deliberate choice rather than
whatever the database happens to look like -- and so a column rename cannot
silently become a breaking API change.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field

from ..db.models import (
    Company,
    Connector,
    ConnectorStatus,
    OrgStatus,
    Role,
    as_utc,
)
from ..services.entitlements import Entitlement
from ..services.plans import CATALOGUE, PlanCode


def _as_utc(value: Any) -> Any:
    """``as_utc`` for a nullable field, leaving anything else to pydantic."""
    return as_utc(value) if isinstance(value, datetime) else value


#: A timestamp guaranteed to reach the app with an explicit UTC offset.
#:
#: SQLite hands back naive datetimes even from a ``DateTime(timezone=True)``
#: column, and a naive ISO string is not a neutral one: Dart's
#: ``DateTime.parse`` reads an offset-less string as **local** time, so
#: ``.toLocal()`` becomes a no-op and the value lands wrong by exactly the
#: device's UTC offset. In India that rendered a connector seen one second ago
#: as "seen 5 hours ago". Everything is stored as UTC, so stamping UTC on the
#: way out states what is already true.
UtcDatetime = Annotated[datetime, BeforeValidator(_as_utc)]

# --------------------------------------------------------------------------
# Auth
# --------------------------------------------------------------------------


class RegisterRequest(BaseModel):
    email: EmailStr
    #: 10 rather than 8: this guards a company's complete financial history, and
    #: the app offers a password manager anyway.
    password: str = Field(min_length=10, max_length=200)
    full_name: str | None = Field(default=None, max_length=200)
    org_name: str = Field(min_length=1, max_length=200)
    device_name: str | None = Field(default=None, max_length=200)
    #: Required by the app, optional here. Builds from before the field existed
    #: still sign up -- into a business that waits for approval, as every
    #: signup used to -- and their admin is asked for a number at the next
    #: sign-in on a newer build, which is when the trial starts.
    phone: str | None = Field(default=None, max_length=30)
    #: The Firebase ID token the app received when the SMS code was typed --
    #: proof that the person holds ``phone``. Absent from builds before it, and
    #: whether it is required is the deployment's choice
    #: (``TALLYFLOW_REQUIRE_VERIFIED_PHONE``).
    phone_token: str | None = Field(default=None, max_length=4096)
    #: Which partner brought this business in. Optional; an unknown code is
    #: refused rather than dropped (``services.trial.resolve_partner_code``).
    partner_code: str | None = Field(default=None, max_length=40)


class AddPhoneRequest(BaseModel):
    """Supplying the phone number an older account was never asked for."""

    phone: str = Field(min_length=1, max_length=30)
    #: As on :class:`RegisterRequest`.
    phone_token: str | None = Field(default=None, max_length=4096)
    #: Offered on the same screen, because the account it would attach a
    #: partner to is exactly one that signed up before codes existed. Only an
    #: admin's code counts, and only on a business with no partner yet.
    partner_code: str | None = Field(default=None, max_length=40)


class PartnerCodeCheckRequest(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class PartnerCodeCheckResponse(BaseModel):
    """The answer to the live check under the partner-code box.

    The partner's name rides along so the person typing can see they reached
    the partner they meant -- "Ravi Computers" under the box is what tells
    them a mistyped digit did not land on somebody else's code.
    """

    valid: bool
    partner_name: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    device_name: str | None = Field(default=None, max_length=200)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=12)
    #: The same rule as signup.
    new_password: str = Field(min_length=10, max_length=200)


class PushDeviceRequest(BaseModel):
    #: The FCM registration token for this installation.
    token: str = Field(min_length=20, max_length=512)
    platform: str = Field(pattern=r"^(android|ios|web)$")


class PushDeviceRemoval(BaseModel):
    token: str = Field(min_length=1, max_length=512)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class SubscriptionResponse(BaseModel):
    """What this business is entitled to, as the app needs to render it.

    Sent on every ``/auth/me`` rather than on its own endpoint, because the app
    needs it at exactly the moment it already asks who the user is — on cold
    start, before it decides which controls to draw. A separate call would be a
    second thing to keep in sync and a window in which the two disagree.

    ``allows_changes`` is sent as a resolved boolean instead of leaving the app
    to work it out from status and expiry. The rule is the backend's, it is what
    the API actually enforces, and a client re-deriving it is a client that will
    eventually derive it differently.

    The usage counts are here so the app can say "2 of 3 companies" before the
    third one is refused. Being told a limit exists only at the moment you hit
    it is the worst possible time to learn about it.
    """

    status: OrgStatus
    is_expired: bool
    allows_changes: bool
    allows_data: bool
    max_users: int
    max_companies: int
    users_used: int
    companies_used: int
    expires_at: UtcDatetime | None = None
    #: Empty when the account is live. Written for a shop owner, and always
    #: names the way out -- there is no self-service path here by design.
    message: str = ""
    #: The shared demo. The app reads it to say so out loud on every screen that
    #: would otherwise offer to change something -- a disabled button with no
    #: explanation is how a demo gets mistaken for a broken product.
    is_demo: bool = False
    #: On the free trial rather than an approved plan. While the clock has not
    #: started ``expires_at`` is empty and ``trial_days`` says how long it will
    #: run once the first company is linked; after that ``expires_at`` is when
    #: it ends.
    is_trial: bool = False
    trial_started_at: UtcDatetime | None = None
    trial_days: int | None = None
    #: The plan's name ("Standard", "Premium") for the account screen, or
    #: ``None`` on a trial or an account approved before plans existed.
    plan_name: str | None = None

    @classmethod
    def build(
        cls,
        entitlement: Entitlement,
        *,
        users_used: int,
        companies_used: int,
        trial_days: int | None = None,
    ) -> SubscriptionResponse:
        return cls(
            status=entitlement.status,
            is_expired=entitlement.is_expired,
            allows_changes=entitlement.allows_changes,
            allows_data=entitlement.allows_data,
            max_users=entitlement.max_users,
            max_companies=entitlement.max_companies,
            users_used=users_used,
            companies_used=companies_used,
            expires_at=entitlement.expires_at,
            message=entitlement.blocked_reason,
            is_demo=entitlement.is_demo,
            is_trial=entitlement.is_trial,
            trial_started_at=entitlement.trial_started_at,
            trial_days=trial_days if entitlement.is_trial else None,
            plan_name=CATALOGUE[PlanCode(entitlement.plan)].name
            if entitlement.plan in CATALOGUE and not entitlement.is_trial
            else None,
        )


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str | None
    org_id: str
    org_name: str
    role: Role
    #: The app routes straight to "set a new password" while this is true, so a
    #: temporary password handed over in person cannot stay in use.
    must_change_password: bool = False
    #: The account's mobile number, normalised, or ``None`` for an account made
    #: before one was asked for.
    phone: str | None = None
    #: The app routes to "add your mobile number" while this is true, the same
    #: way it routes to a password change -- see ``router.dart``.
    needs_phone: bool = False
    #: Whether the number on file was proven with an SMS code.
    phone_verified: bool = False
    subscription: SubscriptionResponse


# --------------------------------------------------------------------------
# Team
# --------------------------------------------------------------------------


class CreateMemberRequest(BaseModel):
    email: EmailStr
    full_name: str | None = Field(default=None, max_length=200)
    role: Role = Role.STAFF
    #: Which companies a staff member may see. Ignored for admins, who see all.
    #: Empty is allowed and means "granted nothing yet" -- a deliberate state, so
    #: an admin can create the account now and decide access with the person.
    company_ids: list[str] = Field(default_factory=list)


class MemberResponse(BaseModel):
    """One person in the organisation, as the team screen shows them."""

    id: str
    email: str
    full_name: str | None
    role: Role
    is_active: bool
    must_change_password: bool
    last_login_at: UtcDatetime | None
    #: For an admin this is every company in the org, because that is what they
    #: can actually see -- returning an empty list and letting the app infer
    #: "admin means all" would put the same rule in two places.
    company_ids: list[str]
    #: Granted companies where something inside -- a report, a ledger group, a
    #: stock group -- is switched off for this person. Always empty for admins.
    restricted_company_ids: list[str] = Field(default_factory=list)


class MemberCreatedResponse(BaseModel):
    """The one and only time the temporary password is visible."""

    member: MemberResponse
    temporary_password: str


class UpdateMemberRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    role: Role | None = None
    is_active: bool | None = None
    #: Replaces the grant list wholesale rather than merging. The screen sends
    #: the full set of ticked boxes, and a merge would make un-ticking impossible.
    company_ids: list[str] | None = None


class ResetMemberPasswordResponse(BaseModel):
    temporary_password: str


class ChangePasswordRequest(BaseModel):
    #: Not required when the account is still on a temporary password: the person
    #: was handed it by someone else, and asking them to retype it adds a step
    #: without adding proof of anything.
    current_password: str | None = Field(default=None, max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


# --------------------------------------------------------------------------
# Connectors
# --------------------------------------------------------------------------


class CreateConnectorRequest(BaseModel):
    name: str = Field(default="Tally PC", max_length=200)


class ConnectorPairingResponse(BaseModel):
    """Returned exactly once, at creation.

    ``secret`` is never retrievable again -- only its hash is stored. Losing it
    means re-pairing, which is the correct trade: a secret the server can read
    back is a secret a database leak hands to an attacker.
    """

    connector_id: str
    secret: str
    name: str
    pairing_code: str


class OpenClaimRequest(BaseModel):
    """What an unpaired connector says about itself when it asks for a code.

    Every field is decoration for the confirmation screen in the app -- "SHOP-PC,
    Windows 11, connector 0.2.6" reads very differently from a hex string when
    somebody is about to hand a machine access to their books. None of it is
    trusted for anything: it is unauthenticated input, so it is displayed and
    never matched against.
    """

    hostname: str = Field(default="", max_length=200)
    os: str = Field(default="", max_length=100)
    connector_version: str = Field(default="", max_length=50)


class OpenClaimResponse(BaseModel):
    """The pair a connector needs: one to show, one to keep.

    ``code`` goes into the QR on the connector's own screen. ``token`` never
    leaves the process, and is what makes photographing that screen insufficient
    to collect somebody else's pairing.
    """

    code: str
    token: str
    expires_in_seconds: int


class ClaimCollectRequest(BaseModel):
    code: str = Field(max_length=200)
    token: str = Field(max_length=200)


class ClaimCollectResponse(BaseModel):
    """``pending`` until an admin has scanned; ``ready`` exactly once after.

    A status rather than a 404 for the waiting case, because the connector polls
    this every few seconds and an error-shaped answer to the normal state is how
    a retry loop ends up logging an outage that is not happening.
    """

    status: Literal["pending", "ready"]
    connector_id: str = ""
    secret: str = ""
    name: str = ""


class ClaimSignInRequest(BaseModel):
    """An admin signing in at the shop PC, instead of scanning its code.

    ``code`` and ``token`` are the PC's own open claim; ``connector_id`` is the
    pairing it held before, if any, so that a PC the app asked to re-pair keeps
    its row rather than forking its companies into a second one.
    """

    code: str = Field(max_length=200)
    token: str = Field(max_length=200)
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    connector_id: str = Field(default="", max_length=64)


class ClaimSignInResponse(BaseModel):
    """No secret here: the PC collects it on the poll it is already running."""

    connector_id: str
    name: str


class ClaimConnectorRequest(BaseModel):
    """An admin adopting the PC behind a scanned code."""

    code: str = Field(max_length=200)
    name: str = Field(default="Tally PC", max_length=200)


class ConnectorClaimPreview(BaseModel):
    """What the app shows before somebody confirms a scan.

    The point of the screen this feeds is that adopting a PC is a decision, not
    a side effect of pointing a camera at something. Whoever is about to grant
    access should see which machine they are granting it to.
    """

    hostname: str = ""
    os: str = ""
    connector_version: str = ""
    expires_in_seconds: int = 0


class ConnectorResponse(BaseModel):
    id: str
    name: str
    status: ConnectorStatus
    online: bool
    tally_online: bool
    last_seen_at: UtcDatetime | None
    hostname: str | None
    os: str | None
    connector_version: str | None
    companies_open: list[str] = Field(default_factory=list)
    company_count: int = 0

    @classmethod
    def build(
        cls,
        connector: Connector,
        *,
        online: bool,
        companies_open: list[str] | None = None,
        company_count: int = 0,
        seen_at: datetime | None = None,
    ) -> ConnectorResponse:
        """``seen_at`` is the live link's last frame, when there is a link.

        The stored ``last_seen_at`` only advances on connect, disconnect and
        Tally status *transitions* -- deliberately, since writing a row per
        heartbeat per connector would be the busiest query in the system. But
        that means a perfectly healthy connector's stored timestamp freezes at
        connect time, and the app counts up from it: "seen 20 minutes ago" over
        a connector that answered a heartbeat two seconds earlier.
        """
        return cls(
            id=connector.id,
            name=connector.name,
            status=connector.status,
            online=online,
            # A connector can be connected to us while Tally itself is closed;
            # the two states drive very different messages in the app.
            tally_online=online and connector.last_tally_online,
            last_seen_at=seen_at or connector.last_seen_at,
            hostname=connector.hostname,
            os=connector.os,
            connector_version=connector.connector_version,
            companies_open=companies_open or [],
            company_count=company_count,
        )


# --------------------------------------------------------------------------
# Companies
# --------------------------------------------------------------------------


class LinkCompanyRequest(BaseModel):
    """Adopt a company that the connector reports as open in Tally."""

    tally_name: str = Field(min_length=1, max_length=300)
    display_name: str | None = Field(default=None, max_length=300)


class CompanyResponse(BaseModel):
    id: str
    name: str
    tally_name: str
    connector_id: str
    base_currency: str
    is_active: bool
    #: Start of the financial year TallyPrime currently has open.
    financial_year_from: date | None = None
    #: Earliest date the books hold anything (Tally's ``BOOKSFROM``). This is
    #: what the app builds its financial-year list from: an owner picking "which
    #: year am I looking at?" must be offered the years their own business has
    #: existed for, not an invented range of them. Null until the first sync has
    #: asked Tally, and the app falls back to the open year alone.
    books_from: date | None = None
    #: Invented books, lent while this account has no company of its own. The
    #: app labels every screen showing it and offers no changes to it -- the
    #: server refuses them anyway, but a button that can only fail is a bug.
    is_demo: bool = False

    @classmethod
    def build(
        cls, company: Company, books_from: date | None = None, *, is_demo: bool = False
    ) -> CompanyResponse:
        return cls(
            id=company.id,
            name=company.label,
            tally_name=company.tally_name,
            connector_id=company.connector_id,
            base_currency=company.base_currency,
            is_active=company.is_active,
            financial_year_from=(
                company.financial_year_from.date() if company.financial_year_from else None
            ),
            books_from=books_from,
            is_demo=is_demo,
        )


class DiscoveredCompany(BaseModel):
    tally_name: str
    guid: str | None = None
    linked: bool = False
    company_id: str | None = None


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------

FetchModeParam = Literal["auto", "cached", "live"]


class DataEnvelope(BaseModel):
    """Every data response carries its own freshness.

    Non-negotiable in an accounting product: a number with no "as of" is a
    number the owner cannot safely act on.
    """

    data: Any
    meta: dict[str, Any]


class ReportRequest(BaseModel):
    from_date: date
    to_date: date
    mode: FetchModeParam = "auto"
