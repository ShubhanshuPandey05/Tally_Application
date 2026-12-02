"""Notifications sent from the management portal, and the templates behind them.

Owner-only, every route. A partner looks after their own accounts and could
reasonably write to them, but a message that reaches every phone on the
platform is the one action here with no way to take it back, so it belongs to
the people who answer for the platform. Partners can be given a scoped version
later through ``portal._scoped``; nothing below assumes they never will.

The words are the owner's own and the portal never sees a figure, so nothing
from anybody's books can reach a lock screen from here -- see
``services.announcements``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.errors import ConflictError, InvalidInput, NotConfigured, NotFound
from ...db.models import (
    Membership,
    NotificationSend,
    NotificationTemplate,
    Organisation,
    PlatformRole,
    PushDevice,
    User,
    utc_now,
)
from ...services import announcements
from ...services.announcements import (
    BODY_LIMIT,
    NAME_LIMIT,
    PLACEHOLDERS,
    TITLE_LIMIT,
    Audience,
    SendStatus,
    Target,
)
from ...services.audit import record
from ...services.plans import EXPIRING_WITHIN_DAYS
from ..deps import AnnouncerDep, PlatformPrincipal, PlatformPrincipalDep, SessionDep
from ..portal_schemas import (
    NotificationCentreResponse,
    NotificationPerson,
    NotificationReach,
    NotificationSendResponse,
    NotificationTargetRequest,
    NotificationTemplateRequest,
    NotificationTemplateResponse,
    SendNotificationRequest,
)

router = APIRouter(prefix="/portal/notifications", tags=["portal"])

#: How much history the page shows. Sends are rare -- a few a week -- so this
#: is months of them, and the table behind it grows by one row per send.
HISTORY = 30


@router.get("", response_model=NotificationCentreResponse)
async def notification_centre(
    principal: PlatformPrincipalDep, session: SessionDep, announcer: AnnouncerDep
) -> NotificationCentreResponse:
    """Everything the page needs on opening it, in one request."""
    principal.require(PlatformRole.OWNER)
    return NotificationCentreResponse(
        enabled=announcer.enabled,
        ending_within_days=EXPIRING_WITHIN_DAYS,
        placeholders=list(PLACEHOLDERS),
        templates=await _templates(session),
        sends=await _sends(session, HISTORY),
    )


@router.get("/sends", response_model=list[NotificationSendResponse])
async def list_sends(
    principal: PlatformPrincipalDep,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = HISTORY,
) -> list[NotificationSendResponse]:
    """Recent sends, newest first. Polled while one is still going out."""
    principal.require(PlatformRole.OWNER)
    return await _sends(session, limit)


# --------------------------------------------------------------------------
# Templates
# --------------------------------------------------------------------------


@router.post(
    "/templates",
    response_model=NotificationTemplateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_template(
    payload: NotificationTemplateRequest,
    principal: PlatformPrincipalDep,
    session: SessionDep,
    request: Request,
) -> NotificationTemplateResponse:
    principal.require(PlatformRole.OWNER)
    template = NotificationTemplate()
    _apply(template, payload)
    session.add(template)
    await session.flush()
    await _audit(session, request, principal, "create", template)
    return _template_response(template)


@router.put("/templates/{template_id}", response_model=NotificationTemplateResponse)
async def update_template(
    template_id: str,
    payload: NotificationTemplateRequest,
    principal: PlatformPrincipalDep,
    session: SessionDep,
    request: Request,
) -> NotificationTemplateResponse:
    """Replace a template's words. A built-in one becomes the owner's version.

    It keeps its key, so the next start does not add the original back beside
    it.
    """
    principal.require(PlatformRole.OWNER)
    template = await _template_or_404(session, template_id)
    _apply(template, payload)
    await session.flush()
    await _audit(session, request, principal, "update", template)
    return _template_response(template)


@router.delete("/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: str,
    principal: PlatformPrincipalDep,
    session: SessionDep,
    request: Request,
) -> None:
    principal.require(PlatformRole.OWNER)
    template = await _template_or_404(session, template_id)
    template.deleted_at = utc_now()
    await session.flush()
    await _audit(session, request, principal, "delete", template)


# --------------------------------------------------------------------------
# Choosing who, and sending
# --------------------------------------------------------------------------


@router.get("/accounts/{org_id}/people", response_model=list[NotificationPerson])
async def account_people(
    org_id: str, principal: PlatformPrincipalDep, session: SessionDep
) -> list[NotificationPerson]:
    """The people in one account, with how many phones can hear each of them.

    So the owner choosing one person can see, before choosing, that the person
    they had in mind has never turned notifications on.
    """
    principal.require(PlatformRole.OWNER)
    org = await session.get(Organisation, org_id)
    if org is None or org.is_demo:
        raise NotFound(f"organisation {org_id}", user_message="That account was not found.")

    phones = (
        select(PushDevice.user_id, func.count(PushDevice.id).label("devices"))
        .group_by(PushDevice.user_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(User, Membership.role, func.coalesce(phones.c.devices, 0))
            .join(Membership, Membership.user_id == User.id)
            .outerjoin(phones, phones.c.user_id == User.id)
            .where(Membership.org_id == org_id, User.is_active.is_(True))
            .order_by(Membership.created_at)
        )
    ).all()
    return [
        NotificationPerson(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=role.value,
            devices=int(devices),
        )
        for user, role, devices in rows
    ]


@router.post("/reach", response_model=NotificationReach)
async def reach(
    payload: NotificationTargetRequest, principal: PlatformPrincipalDep, session: SessionDep
) -> NotificationReach:
    """How many people and phones an audience covers, before sending to it."""
    principal.require(PlatformRole.OWNER)
    target = _target(payload)
    label = await announcements.describe(session, target)
    counted = await announcements.reach(session, target, utc_now())
    return NotificationReach(
        label=label, people=counted.people, everyone=counted.everyone, devices=counted.devices
    )


@router.post(
    "/send",
    response_model=NotificationSendResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_notification(
    payload: SendNotificationRequest,
    principal: PlatformPrincipalDep,
    session: SessionDep,
    announcer: AnnouncerDep,
    request: Request,
) -> NotificationSendResponse:
    """Record a send and start it. Answers before the phones are reached.

    Each call is a new send. Two identical requests are two notifications on
    every phone, which is why the page asks before it calls this, and why this
    never retries on anyone's behalf.
    """
    principal.require(PlatformRole.OWNER)
    if not announcer.enabled:
        raise NotConfigured(
            "push notifications are not configured",
            user_message=(
                "Notifications are not set up on the server yet. Add the Firebase key "
                "(BIZECTOR_FCM_SERVICE_ACCOUNT) to prod.env and restart."
            ),
        )

    target = _target(payload)
    title = announcements.clean(payload.title, field="title", limit=TITLE_LIMIT, what="title")
    body = announcements.clean(payload.body, field="body", limit=BODY_LIMIT, what="message")
    label = await announcements.describe(session, target)

    at = utc_now()
    counted = await announcements.reach(session, target, at)
    if counted.devices == 0:
        raise ConflictError(
            "audience has no phones",
            user_message=(
                "Nobody here can get notifications yet. They need the latest app, "
                "signed in, with notifications allowed."
                if counted.everyone
                else "Nobody is in this audience."
            ),
        )

    template_name = None
    if payload.template_id:
        template = await session.get(NotificationTemplate, payload.template_id)
        template_name = template.name if template is not None else None

    send = NotificationSend(
        sent_by=principal.user.id,
        sent_by_name=principal.user.full_name or principal.user.email,
        template_name=template_name,
        title=title,
        body=body,
        audience=target.audience.value,
        target_id=target.target_id,
        target_label=label,
        admins_only=target.admins_only,
        status=SendStatus.SENDING.value,
        people=counted.people,
        devices=counted.devices,
        delivered=0,
        failed=0,
        gone=0,
        created_at=at,
    )
    session.add(send)
    await session.flush()
    await record(
        session,
        action="portal.send_notification",
        user_id=principal.user.id,
        detail={
            "send_id": send.id,
            "audience": send.audience,
            "target_id": send.target_id,
            "admins_only": send.admins_only,
            "people": send.people,
            "devices": send.devices,
        },
        request=request,
    )
    # Committed here, not when the request ends: the task reads the row, and
    # started first it could look before the row exists.
    await session.commit()
    announcer.start(send.id)
    return _send_response(send)


# --------------------------------------------------------------------------
# Internals
# --------------------------------------------------------------------------


def _target(payload: NotificationTargetRequest) -> Target:
    audience = Audience(payload.audience)
    if audience in (Audience.ACCOUNT, Audience.PERSON):
        if not payload.target_id:
            raise InvalidInput(
                f"{audience.value} audience without a target",
                user_message=(
                    "Choose the account to send to."
                    if audience is Audience.ACCOUNT
                    else "Choose the person to send to."
                ),
                detail={"field": "target_id"},
            )
        target_id = payload.target_id
    else:
        target_id = None
    return Target(
        audience=audience,
        target_id=target_id,
        admins_only=payload.admins_only and audience is not Audience.PERSON,
    )


def _apply(template: NotificationTemplate, payload: NotificationTemplateRequest) -> None:
    template.name = announcements.clean(
        payload.name, field="name", limit=NAME_LIMIT, what="name", fills=False
    )
    template.title = announcements.clean(
        payload.title, field="title", limit=TITLE_LIMIT, what="title"
    )
    template.body = announcements.clean(
        payload.body, field="body", limit=BODY_LIMIT, what="message"
    )
    template.audience = payload.audience
    template.admins_only = payload.admins_only


async def _template_or_404(session: AsyncSession, template_id: str) -> NotificationTemplate:
    template = await session.get(NotificationTemplate, template_id)
    if template is None or template.deleted_at is not None:
        raise NotFound(f"template {template_id}", user_message="That template was not found.")
    return template


async def _templates(session: AsyncSession) -> list[NotificationTemplateResponse]:
    rows = (
        await session.scalars(
            select(NotificationTemplate)
            .where(NotificationTemplate.deleted_at.is_(None))
            # Built-in ones first, in the order they were written, then the
            # owner's own, oldest first: a list that reorders itself on every
            # edit is one nobody can find anything in twice.
            .order_by(
                NotificationTemplate.key.is_(None),
                NotificationTemplate.created_at,
                NotificationTemplate.id,
            )
        )
    ).all()
    return [_template_response(template) for template in rows]


async def _sends(session: AsyncSession, limit: int) -> list[NotificationSendResponse]:
    rows = (
        await session.scalars(
            select(NotificationSend).order_by(NotificationSend.created_at.desc()).limit(limit)
        )
    ).all()
    return [_send_response(send) for send in rows]


def _template_response(template: NotificationTemplate) -> NotificationTemplateResponse:
    return NotificationTemplateResponse(
        id=template.id,
        name=template.name,
        title=template.title,
        body=template.body,
        audience=template.audience,
        admins_only=template.admins_only,
        built_in=template.key is not None,
        updated_at=template.updated_at or template.created_at or utc_now(),
    )


def _send_response(send: NotificationSend) -> NotificationSendResponse:
    return NotificationSendResponse(
        id=send.id,
        title=send.title,
        body=send.body,
        audience=send.audience,
        target_id=send.target_id,
        target_label=send.target_label,
        admins_only=send.admins_only,
        template_name=send.template_name,
        sent_by_name=send.sent_by_name,
        status=send.status,
        people=send.people,
        devices=send.devices,
        delivered=send.delivered,
        failed=send.failed,
        gone=send.gone,
        created_at=send.created_at,
        finished_at=send.finished_at,
    )


async def _audit(
    session: AsyncSession,
    request: Request,
    principal: PlatformPrincipal,
    verb: str,
    template: NotificationTemplate,
) -> None:
    await record(
        session,
        action=f"portal.{verb}_notification_template",
        user_id=principal.user.id,
        detail={"template_id": template.id, "name": template.name},
        request=request,
    )
