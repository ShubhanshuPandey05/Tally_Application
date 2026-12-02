"""Notifications an owner writes in the portal and sends to people's phones.

Every other notification in the product is the consequence of something the
person did -- an entry they made reached Tally. These are the business talking
to its customers: a new version, a maintenance window, a renewal that is due.

Three rules shape the module.

**Never a figure.** A notification crosses Google's servers and lands on a lock
screen, so it says that something happened and never what is in the books. The
portal cannot see a single figure, so the only words that can reach a phone
from here are the ones the owner typed -- plus each person's first name and
business name, the two placeholders on offer.

**Sent in the background, a batch at a time, and never resumed.** "Everyone" is
one message per phone. The request that asks for it writes a row and returns;
a task sends batch by batch and moves the counts on that row as it goes, so the
portal shows progress and a crash leaves a true record behind. A send the
server restarted under is marked interrupted and is not picked up again: some
phones already have it, nothing records which, and the same notice twice reads
as a fault in the app.

**The audiences are the portal's own words.** "On free trial" and "plan ending
soon" select exactly the accounts the Sales page counts under those names, so
the number on one screen is the number of accounts the other one reaches.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import Select, and_, distinct, func, not_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import InvalidInput, NotFound
from ..db.models import (
    Membership,
    NotificationSend,
    NotificationTemplate,
    Organisation,
    OrgStatus,
    PushDevice,
    Role,
    User,
    as_utc,
    utc_now,
)
from .plans import EXPIRING_WITHIN_DAYS
from .push import Delivery, PushService, build_message

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], Any]


class Audience(StrEnum):
    EVERYONE = "everyone"
    TRIAL = "trial"
    ENDING = "ending"
    ACCOUNT = "account"
    PERSON = "person"


#: The audiences a template may suggest. One account or one person is chosen at
#: the moment of sending; it is never part of the words.
SEGMENTS = (Audience.EVERYONE, Audience.TRIAL, Audience.ENDING)

SEGMENT_LABELS = {
    Audience.EVERYONE: "Everyone",
    Audience.TRIAL: "On free trial",
    Audience.ENDING: f"Plan ending within {EXPIRING_WITHIN_DAYS} days",
}


class SendStatus(StrEnum):
    SENDING = "sending"
    SENT = "sent"
    #: Stopped on an error. The counts say how far it got.
    FAILED = "failed"
    #: The server restarted under it.
    INTERRUPTED = "interrupted"


#: Roughly what a phone's notification shows before cutting the line. FCM takes
#: more, and the rest is wasted on a lock screen.
TITLE_LIMIT = 65
BODY_LIMIT = 240
NAME_LIMIT = 60

#: What a message may ask to have filled in, person by person.
PLACEHOLDERS = ("name", "business")
_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")

#: The data every one of these carries. The app opens where it was for a kind it
#: does not route, which is the right answer for an announcement.
DATA = {"kind": "announcement"}


# --------------------------------------------------------------------------
# The words
# --------------------------------------------------------------------------


def clean(value: str, *, field: str, limit: int, what: str, fills: bool = True) -> str:
    """The text as it will be stored, or an InvalidInput naming what is wrong.

    A title is one line on every phone, so its line breaks become spaces. The
    message keeps its own: Android shows them once the notification is opened.
    """
    text = " ".join(value.split()) if field != "body" else value.strip()
    if not text:
        raise InvalidInput(
            f"empty {field}", user_message=f"Write the {what}.", detail={"field": field}
        )
    if len(text) > limit:
        raise InvalidInput(
            f"{field} is {len(text)} characters",
            user_message=f"Keep the {what} to {limit} characters. Phones cut off the rest.",
            detail={"field": field},
        )
    if fills:
        for match in _PLACEHOLDER.finditer(text):
            if match.group(1) not in PLACEHOLDERS:
                raise InvalidInput(
                    f"unknown placeholder {match.group(0)}",
                    user_message=(
                        f"{match.group(0)} cannot be filled in. Use {{name}} or {{business}}."
                    ),
                    detail={"field": field},
                )
        leftover = _PLACEHOLDER.sub("", text)
        if "{" in leftover or "}" in leftover:
            raise InvalidInput(
                f"unbalanced brace in {field}",
                user_message="A { or } is not closed. A placeholder looks like {name}.",
                detail={"field": field},
            )
    return text


def first_name(full_name: str | None) -> str:
    """What ``{name}`` becomes: the first word of the name, or "there".

    "there" because the placeholder nearly always opens a greeting, and "Hi
    there" is a sentence where "Hi " is not.
    """
    words = (full_name or "").split()
    return words[0] if words else "there"


def render(text: str, *, name: str | None, business: str) -> str:
    values = {"name": first_name(name), "business": business}
    return _PLACEHOLDER.sub(lambda match: values.get(match.group(1), match.group(0)), text)


# --------------------------------------------------------------------------
# The templates everybody starts with
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class BuiltIn:
    key: str
    name: str
    title: str
    body: str
    audience: Audience | None = None
    admins_only: bool = False


#: Written to be sent as they are, and short enough for a lock screen. Each one
#: says something a person can act on, and none promises a time or a figure the
#: owner has not decided -- those are what editing is for.
DEFAULT_TEMPLATES: tuple[BuiltIn, ...] = (
    BuiltIn(
        key="new-version",
        name="New version",
        title="A new version of Bizector is ready",
        body="Update the app from Google Play to get the latest fixes.",
        audience=Audience.EVERYONE,
    ),
    BuiltIn(
        key="weekly",
        name="Weekly check-in",
        title="How did this week go?",
        body="See this week's sales, dues and stock for {business} in Bizector.",
        audience=Audience.EVERYONE,
    ),
    BuiltIn(
        key="connect-pc",
        name="Connect your Tally PC",
        title="Connect your Tally PC",
        body=(
            "Install the Bizector connector on the PC that runs TallyPrime "
            "to see your own figures here."
        ),
    ),
    BuiltIn(
        key="pc-offline",
        name="Tally PC offline",
        title="Your Tally PC is offline",
        body=(
            "Switch on the PC that runs TallyPrime and open your company "
            "to bring your figures up to date."
        ),
    ),
    BuiltIn(
        key="entries-waiting",
        name="Entries to approve",
        title="Entries are waiting in TallyPrime",
        body=(
            "Entries made from the app arrive as optional vouchers. "
            "Approve them in TallyPrime's Day Book."
        ),
    ),
    BuiltIn(
        key="trial-ending",
        name="Trial ending",
        title="Your free trial ends soon",
        body="Ask us or your Tally partner for a plan to keep {business} on your phone.",
        audience=Audience.TRIAL,
        admins_only=True,
    ),
    BuiltIn(
        key="renewal",
        name="Plan renewal",
        title="Your Bizector plan ends soon",
        body="Renew your plan to keep {business} on your phone without a break.",
        audience=Audience.ENDING,
        admins_only=True,
    ),
    BuiltIn(
        key="maintenance",
        name="Planned maintenance",
        title="Short break in service tonight",
        body=(
            "Bizector will be down for about 15 minutes tonight for maintenance. "
            "Figures already on your phone stay readable."
        ),
        audience=Audience.EVERYONE,
    ),
    BuiltIn(
        key="restored",
        name="Service restored",
        title="Bizector is working again",
        body="Sorry for the break. Pull down on the dashboard to refresh your figures.",
        audience=Audience.EVERYONE,
    ),
)


async def ensure_templates(session_factory: SessionFactory) -> int:
    """Add any built-in template this database has never had. Returns how many.

    By key, so a release can add one without a migration, and one an owner
    deleted (``deleted_at``) or rewrote stays the way they left it.
    """
    async with session_factory() as session:
        present = set(
            (
                await session.scalars(
                    select(NotificationTemplate.key).where(NotificationTemplate.key.is_not(None))
                )
            ).all()
        )
        missing = [template for template in DEFAULT_TEMPLATES if template.key not in present]
        # A microsecond apart, in the order they are written above: the page
        # lists them by when they were added, and a clock as coarse as
        # Windows' would otherwise hand the whole set one timestamp.
        added = utc_now()
        for index, template in enumerate(missing):
            session.add(
                NotificationTemplate(
                    created_at=added + timedelta(microseconds=index),
                    updated_at=added + timedelta(microseconds=index),
                    key=template.key,
                    name=template.name,
                    title=template.title,
                    body=template.body,
                    audience=template.audience.value if template.audience else None,
                    admins_only=template.admins_only,
                )
            )
        if missing:
            await session.commit()
            logger.info("added %d built-in notification templates", len(missing))
    return len(missing)


# --------------------------------------------------------------------------
# Who it reaches
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Target:
    audience: Audience
    #: The account or the person, for the two audiences that name one.
    target_id: str | None = None
    #: Only each account's admins. Meaningless for one person, and ignored there.
    admins_only: bool = False


@dataclass(frozen=True)
class Reach:
    #: People who will get it: in the audience, with at least one phone.
    people: int
    #: Everybody in the audience, phone or not.
    everyone: int
    devices: int


def members(target: Target, at: datetime) -> Select:
    """``(user_id, org_id)`` for every membership the audience covers.

    ``at`` is the instant "on trial" and "ending soon" are judged at. It is the
    send's own creation time, so batches sent a minute apart choose from the
    same accounts.
    """
    query = (
        select(Membership.user_id.label("user_id"), Membership.org_id.label("org_id"))
        .join(User, User.id == Membership.user_id)
        .join(Organisation, Organisation.id == Membership.org_id)
        # The demo company has no people of its own; a switched-off person
        # (the old shared demo login, somebody an admin removed) gets nothing.
        .where(User.is_active.is_(True), Organisation.is_demo.is_(False))
    )
    on_trial = and_(Organisation.trial_granted_at.is_not(None), Organisation.approved_at.is_(None))
    if target.audience is Audience.TRIAL:
        # The Sales page's "on free trial": live, unapproved, not run out.
        query = query.where(
            Organisation.status == OrgStatus.ACTIVE,
            on_trial,
            or_(Organisation.expires_at.is_(None), Organisation.expires_at > at),
        )
    elif target.audience is Audience.ENDING:
        # And its "ending soon": a plan somebody approved, ending inside the
        # window and not ended yet.
        query = query.where(
            Organisation.status == OrgStatus.ACTIVE,
            not_(on_trial),
            Organisation.expires_at > at,
            Organisation.expires_at <= at + timedelta(days=EXPIRING_WITHIN_DAYS),
        )
    elif target.audience is Audience.ACCOUNT:
        query = query.where(Membership.org_id == target.target_id)
    elif target.audience is Audience.PERSON:
        query = query.where(Membership.user_id == target.target_id)

    if target.admins_only and target.audience is not Audience.PERSON:
        query = query.where(Membership.role == Role.ADMIN)
    return query


async def reach(session: AsyncSession, target: Target, at: datetime) -> Reach:
    audience = members(target, at).subquery()
    everyone = await session.scalar(select(func.count(distinct(audience.c.user_id))))
    people, devices = (
        await session.execute(
            select(func.count(distinct(PushDevice.user_id)), func.count(PushDevice.id)).where(
                PushDevice.user_id.in_(select(audience.c.user_id))
            )
        )
    ).one()
    return Reach(people=people or 0, everyone=everyone or 0, devices=devices or 0)


async def describe(session: AsyncSession, target: Target) -> str:
    """The audience in words, for the confirmation and the history.

    Also where a named account or person is checked to exist, so a send to a
    deleted account is refused rather than recorded as reaching nobody.
    """
    if target.audience is Audience.ACCOUNT:
        org = await session.get(Organisation, target.target_id) if target.target_id else None
        if org is None or org.is_demo:
            raise NotFound(
                f"organisation {target.target_id}", user_message="That account was not found."
            )
        return org.name
    if target.audience is Audience.PERSON:
        user = await session.get(User, target.target_id) if target.target_id else None
        if user is None:
            raise NotFound(f"user {target.target_id}", user_message="That person was not found.")
        business = await session.scalar(
            select(Organisation.name)
            .join(Membership, Membership.org_id == Organisation.id)
            .where(Membership.user_id == user.id)
            .order_by(Membership.created_at)
            .limit(1)
        )
        who = user.full_name or user.email
        return f"{who}, {business}" if business else who
    return SEGMENT_LABELS[target.audience]


# --------------------------------------------------------------------------
# Sending
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class _Phone:
    id: str
    token: str
    name: str | None
    business: str


class Announcer:
    """Sends notifications written in the portal: one background task per send."""

    #: Phones per batch. A batch is one query for its tokens and one update of
    #: the counts, so this is also how often the portal's progress moves.
    BATCH = 500

    def __init__(
        self,
        session_factory: SessionFactory,
        push: PushService,
        *,
        batch: int = BATCH,
        concurrency: int = 16,
    ) -> None:
        self._session_factory = session_factory
        self._push = push
        self._batch = batch
        self._concurrency = concurrency
        self._tasks: set[asyncio.Task[None]] = set()

    @property
    def enabled(self) -> bool:
        return self._push.enabled

    async def recover(self) -> int:
        """Mark the sends a previous process died under. Call once, before serving."""
        async with self._session_factory() as session:
            result = await session.execute(
                update(NotificationSend)
                .where(NotificationSend.status == SendStatus.SENDING.value)
                .values(status=SendStatus.INTERRUPTED.value, finished_at=utc_now())
            )
            await session.commit()
        count = result.rowcount or 0
        if count:
            logger.warning("%d notification sends were interrupted by a restart", count)
        return count

    def start(self, send_id: str) -> None:
        """Send in the background. The row must already be committed."""
        task = asyncio.create_task(self._run(send_id), name=f"notification-{send_id}")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def drain(self) -> None:
        """Wait for every send in flight to finish."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def stop(self) -> None:
        """Abandon sends in flight. The next start marks them interrupted."""
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _run(self, send_id: str) -> None:
        try:
            async with self._session_factory() as session:
                send = await session.get(NotificationSend, send_id)
                if send is None:
                    return
                target = Target(Audience(send.audience), send.target_id, send.admins_only)
                at = as_utc(send.created_at)
                title, body = send.title, send.body

            after = ""
            while True:
                async with self._session_factory() as session:
                    phones = await self._next(session, target, at, after)
                if not phones:
                    break
                after = phones[-1].id
                delivery = await self._push.deliver(
                    [
                        (
                            phone.token,
                            build_message(
                                render(title, name=phone.name, business=phone.business),
                                render(body, name=phone.name, business=phone.business),
                                DATA,
                            ),
                        )
                        for phone in phones
                    ],
                    concurrency=self._concurrency,
                )
                await self._count(send_id, delivery)
            await self._finish(send_id, SendStatus.SENT)
        except asyncio.CancelledError:
            # Shutting down. Recorded by `recover` at the next start rather than
            # here, where it would race the database being closed.
            raise
        except Exception:
            logger.exception("notification send %s stopped", send_id)
            await self._finish(send_id, SendStatus.FAILED)

    async def _next(
        self, session: AsyncSession, target: Target, at: datetime, after: str
    ) -> Sequence[_Phone]:
        """The next batch of phones, by id, with what to fill in for each."""
        audience = members(target, at).subquery()
        rows = (
            await session.execute(
                select(PushDevice.id, PushDevice.token, PushDevice.user_id)
                .where(
                    PushDevice.user_id.in_(select(audience.c.user_id)),
                    PushDevice.id > after,
                )
                .order_by(PushDevice.id)
                .limit(self._batch)
            )
        ).all()
        if not rows:
            return []

        users = {row.user_id for row in rows}
        names = dict(
            (await session.execute(select(User.id, User.full_name).where(User.id.in_(users)))).all()
        )
        # The business the audience reached them through. For somebody in two
        # accounts, the older one -- the same answer every batch.
        businesses: dict[str, str] = {}
        for user_id, business in (
            await session.execute(
                select(audience.c.user_id, Organisation.name)
                .join(Organisation, Organisation.id == audience.c.org_id)
                .where(audience.c.user_id.in_(users))
                .order_by(Organisation.created_at)
            )
        ).all():
            businesses.setdefault(user_id, business)

        return [
            _Phone(
                id=row.id,
                token=row.token,
                name=names.get(row.user_id),
                business=businesses.get(row.user_id, "your business"),
            )
            for row in rows
        ]

    async def _count(self, send_id: str, delivery: Delivery) -> None:
        async with self._session_factory() as session:
            await session.execute(
                update(NotificationSend)
                .where(NotificationSend.id == send_id)
                .values(
                    delivered=NotificationSend.delivered + delivery.delivered,
                    failed=NotificationSend.failed + delivery.failed,
                    gone=NotificationSend.gone + delivery.gone,
                )
            )
            await session.commit()

    async def _finish(self, send_id: str, status: SendStatus) -> None:
        try:
            async with self._session_factory() as session:
                send = await session.get(NotificationSend, send_id)
                if send is None:
                    return
                send.status = status.value
                send.finished_at = utc_now()
                if status is SendStatus.SENT:
                    # What actually went out. A phone registering, or being
                    # forgotten, between the count and the send moves it.
                    send.devices = send.delivered + send.failed + send.gone
                await session.commit()
        except Exception:
            logger.exception("could not record the end of notification send %s", send_id)
