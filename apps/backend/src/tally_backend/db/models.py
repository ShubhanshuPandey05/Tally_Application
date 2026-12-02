"""Persistent model.

Tenancy shape: an **Organisation** is the unit of billing and isolation. It owns
Connectors (installed on shop PCs) and Companies (books inside those Tallys).
Users belong to an organisation through a Membership carrying a Role.

Every authorisation decision reduces to "is this company's ``org_id`` the same as
the caller's?", which is a single indexed comparison rather than a join through
connectors -- deliberately, because an authorisation check that is expensive
eventually gets skipped on a hot path.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from ..core.sealing import SealedJSON, SealedText


def utc_now() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """Force a timestamp read back from the database to be timezone-aware.

    SQLite has no timezone type and hands back naive datetimes even from a
    ``DateTime(timezone=True)`` column, so any comparison against an aware
    ``utc_now()`` raises ``TypeError``. Everything is stored as UTC, so
    attaching UTC to a naive value is a restatement of what is already true --
    not a conversion.
    """
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def new_id() -> str:
    return uuid.uuid4().hex


def _enum_values(enum_cls: type[StrEnum]) -> list[str]:
    """Persist an enum by its value, not its Python member name.

    Without this SQLAlchemy stores ``VIEWER``; the API and every client speak
    ``viewer``, so the two would diverge at the database boundary.
    """
    return [member.value for member in enum_cls]


class Base(DeclarativeBase):
    # JSON rather than JSONB keeps SQLite (tests, local dev) and Postgres on the
    # same mapping. Nothing queries inside these columns.
    type_annotation_map = {dict: JSON, list: JSON}


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


# --------------------------------------------------------------------------
# Tenancy and identity
# --------------------------------------------------------------------------


class Role(StrEnum):
    """What a member may do inside one organisation.

    Two roles, and the line between them is "may this person change the shape of
    the account?" -- add a PC, link a company, create a colleague. Everything an
    admin can do is administrative; everything a staff member can do is read.

    Ordered least to most privileged; :meth:`allows` does the comparison so call
    sites never hardcode a set of roles that has to be updated when a role is
    added. Keeping the ordering (rather than an equality check) is what lets a
    third role slot in between later without revisiting every call site.

    Note this is the *intra-organisation* axis only. Reseller and platform
    authority is a separate concern and must not be added to this ladder: a
    partner outranks an admin over the subscription and outranks nobody over the
    books, which is not a thing one ordered enum can express.
    """

    STAFF = "staff"
    ADMIN = "admin"

    def allows(self, required: Role) -> bool:
        order = [Role.STAFF, Role.ADMIN]
        return order.index(self) >= order.index(required)


class PlatformRole(StrEnum):
    """Authority over the *business* of Bizector, not over anybody's books.

    Deliberately a second ladder rather than two more rungs on :class:`Role`.
    A channel partner outranks a shop's admin over that shop's subscription and
    outranks nobody at all over its ledgers, and no single ordered enum can say
    that. Keeping them apart is also what makes the dangerous mistake
    impossible: there is no value of :class:`Role` that a tenant could ever hold
    which grants portal access, because portal access is not on that scale.

        PARTNER  sees and manages only the accounts assigned to them
        OWNER    sees every account, and is the only one who can add a partner
    """

    PARTNER = "partner"
    OWNER = "owner"

    def allows(self, required: PlatformRole) -> bool:
        order = [PlatformRole.PARTNER, PlatformRole.OWNER]
        return order.index(self) >= order.index(required)


class PlatformUser(Base, TimestampMixin):
    """Somebody who signs in to the management portal.

    A separate table from :class:`User`, and separate on purpose. These are not
    customers: they approve customers. Sharing one table would mean the tenant
    login path and the portal login path both read the same rows, and a single
    mistake in the first -- a missing filter, a role trusted from a token --
    would be an escalation into every business on the platform rather than a bug
    in one account.

    The two are distinct namespaces, so the same email address may exist on both
    sides. That is correct: a partner who also runs a shop is two accounts.
    """

    __tablename__ = "platform_users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    role: Mapped[PlatformRole] = mapped_column(
        SAEnum(PlatformRole, native_enum=False, length=20, values_callable=_enum_values),
        # Least privilege, same reasoning as `Membership.role`: a row created
        # without an explicit role must not be the one that can mint more of
        # itself.
        default=PlatformRole.PARTNER,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    #: Set when the account was created with a generated password -- including
    #: the bootstrap owner, whose password comes from an environment variable and
    #: is therefore visible in a deployment manifest until it is changed.
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    #: What a shop owner types at signup to say which partner brought them in.
    #: Set by an owner when the partner is created and **never changed after**:
    #: it is printed on a partner's cards and leaflets, and a code that could be
    #: edited would quietly stop attributing every signup that still carries
    #: the old one. Stored normalised (upper case), unique, and nullable only
    #: for owners and for partners created before codes existed -- each of
    #: those may be given one, once.
    partner_code: Mapped[str | None] = mapped_column(
        String(20), unique=True, nullable=True
    )


class OrgStatus(StrEnum):
    """Where an organisation sits with the people who run Bizector.

    A signup does not provision itself. Anyone can install the app, create an
    account and sign in -- but until somebody in the management portal says how
    many people and how many companies this business is entitled to, there is
    nothing they can add. That is the whole shape of the product's commercial
    side, and it is one column.

    ``PENDING`` is therefore the *only* correct default. A new organisation that
    defaulted to ``ACTIVE`` would be a fully provisioned account handed to
    whoever filled in the sign-up form, and the approval step would be an
    optional formality that nobody would notice was being skipped.

    ``REJECTED`` is kept rather than deleted: an account that was turned down
    once must not become approvable again just by signing up a second time with
    the same details, and the audit trail has to keep resolving.
    """

    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REJECTED = "rejected"


class Organisation(Base, TimestampMixin):
    """One customer business: the unit of billing, isolation and entitlement.

    The row doubles as the onboarding request. There is deliberately no separate
    ``onboarding_requests`` table -- a request *is* an organisation that nobody
    has approved yet, and modelling it twice would mean two ids for one business
    and a reconciliation step between them that only ever goes wrong.
    """

    __tablename__ = "organisations"
    __table_args__ = (
        # How the portal's default screen reads: everything awaiting a decision,
        # oldest first. Without the index that becomes a full scan as soon as the
        # fleet is interesting.
        Index("ix_organisations_status_created", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[OrgStatus] = mapped_column(
        SAEnum(OrgStatus, native_enum=False, length=20, values_callable=_enum_values),
        default=OrgStatus.PENDING,
    )

    #: Ceilings agreed at approval. Zero, not "unlimited", is the right default:
    #: an organisation nobody has approved has been promised nothing, and a
    #: forgotten approval must fail closed rather than hand out a free fleet.
    max_users: Mapped[int] = mapped_column(Integer, default=0)
    max_companies: Mapped[int] = mapped_column(Integer, default=0)

    #: End of the agreed term, or ``None`` for open-ended. Enforced exactly like
    #: suspension, so setting a date is a real control and not a note. There is
    #: no payment gateway in this system -- this is how a term ends.
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    #: The platform user who decided. ``SET NULL`` rather than cascade: a partner
    #: leaving must not delete the record of the accounts they onboarded.
    approved_by: Mapped[str | None] = mapped_column(
        ForeignKey("platform_users.id", ondelete="SET NULL"), nullable=True
    )
    #: Which channel partner owns this account. Nullable because an account the
    #: platform owner signed up directly belongs to nobody in particular.
    partner_id: Mapped[str | None] = mapped_column(
        ForeignKey("platform_users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    #: Internal, portal-only. Never reaches the customer's phone -- it is where
    #: "spoke to Ravi, three shops, wants two more seats in April" lives.
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    #: The shared showroom account: real screens, invented books, no Tally PC
    #: anywhere behind it. It is a flag on the organisation rather than a
    #: separate kind of account because every other answer means a second code
    #: path through auth, entitlements and reads -- and a second code path is
    #: where a demo eventually gets served somebody's real figures.
    #:
    #: It is ``ACTIVE`` so that its books can be read, and
    #: :class:`~tally_backend.services.entitlements.Entitlement` refuses every
    #: *change* on the strength of this column: whoever is exploring must not be
    #: able to unlink the demo company, revoke its connector or invite
    #: themselves a colleague on an account thousands of other people also open.
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    #: When this business was given the free trial -- at signup, or at the
    #: first sign-in after its admin added a phone number. Set once and never
    #: cleared, so a business gets one trial however many times it signs in,
    #: and the portal can still tell a converted trial from a direct approval.
    trial_granted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    #: When the trial's clock started: the first time the business linked a
    #: company of its own. Not signup -- a new account sees only the lent demo
    #: company, and counting days spent looking at somebody else's invented
    #: books would spend the trial before the customer's own Tally arrived.
    trial_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    #: The plan bought most recently (``services.plans.PlanCode``), or ``None``
    #: for an account on the trial, waiting, or approved before plans existed.
    #: A plain string rather than an enum column so adding a plan is a
    #: catalogue change, not a migration.
    plan: Mapped[str | None] = mapped_column(String(20), nullable=True)

    memberships: Mapped[list[Membership]] = relationship(back_populates="organisation")
    connectors: Mapped[list[Connector]] = relationship(back_populates="organisation")
    companies: Mapped[list[Company]] = relationship(back_populates="organisation")


class PlanSale(Base):
    """One plan sold: an account activated or renewed on a plan, for a year.

    The sales report counts these rows and nothing else, so "how many Premium
    plans did Ravi sell in March" has one answer however the accounts have
    changed since. Written in the same transaction as the activation it
    records -- a sale that could commit without its activation, or the other
    way round, is a report that disagrees with the portal.

    The price, the GST and the partner are copied onto the row at the moment
    of sale. Prices change and accounts move between partners; neither may
    move a sale that was already made. No cascade from the organisation or the
    partner for the same reason: a removed partner's sales still happened.
    """

    __tablename__ = "plan_sales"
    __table_args__ = (
        # The report's two shapes: everything in a window, and one partner's
        # rows in a window.
        Index("ix_plan_sales_created", "created_at"),
        Index("ix_plan_sales_partner_created", "partner_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    org_id: Mapped[str | None] = mapped_column(
        ForeignKey("organisations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    #: Who the account belonged to when it was sold -- the partner credited.
    partner_id: Mapped[str | None] = mapped_column(
        ForeignKey("platform_users.id", ondelete="SET NULL"), nullable=True
    )
    #: Who pressed the button. Usually the partner; an owner when it was sold
    #: directly or on a partner's behalf.
    sold_by: Mapped[str | None] = mapped_column(
        ForeignKey("platform_users.id", ondelete="SET NULL"), nullable=True
    )
    plan: Mapped[str] = mapped_column(String(20))
    #: ``new`` for the first plan an account buys, ``renewal`` after that.
    kind: Mapped[str] = mapped_column(String(10))
    price_paise: Mapped[int] = mapped_column(BigInteger)
    gst_paise: Mapped[int] = mapped_column(BigInteger)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    #: Argon2id. The column is wide enough for a future parameter bump.
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    #: Mobile number, normalised to ``+<country><number>`` by
    #: ``services.trial.normalise_phone``. Unique, because a free trial is
    #: granted to a business whose admin has given one, and a number that
    #: could sit on any number of accounts would be a trial per email address.
    #: Nullable for accounts made before it was asked for; the app asks those
    #: people for it at their next sign-in.
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    #: When the number was proven by an SMS code (Firebase phone sign-in), or
    #: ``None`` for a number that was only typed. Kept beside the number rather
    #: than as a flag, and cleared whenever the number changes: a proof is of
    #: one number, and carrying it over to a new one would prove nothing.
    phone_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    #: Set when an admin created this account with a temporary password. Until it
    #: is cleared the only thing the session can do is set a new password.
    #:
    #: There is no email delivery in this system, so a new colleague's password
    #: is necessarily handed over in person or over the phone -- which means the
    #: admin knows it. This flag is what stops that being permanent.
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    memberships: Mapped[list[Membership]] = relationship(back_populates="user")


class Membership(Base, TimestampMixin):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "org_id", name="uq_membership_user_org"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), index=True
    )
    # A plain String column would hand back a bare ``str`` on load, and
    # ``role.allows(...)`` would fail at the authorisation check. ``native_enum``
    # is off so the stored values stay portable strings rather than a Postgres
    # ENUM type that needs a migration every time a role is added.
    role: Mapped[Role] = mapped_column(
        SAEnum(Role, native_enum=False, length=20, values_callable=_enum_values),
        # Least privilege by default: a membership created without an explicit
        # role must never be the one that hands out administrative access.
        default=Role.STAFF,
    )

    user: Mapped[User] = relationship(back_populates="memberships")
    organisation: Mapped[Organisation] = relationship(back_populates="memberships")


class PasswordResetCode(Base):
    """A six-digit code emailed to somebody who has forgotten their password.

    Stored as an HMAC keyed by the server's secret, never as the code. A plain
    hash of six digits is reversed by trying all million of them, so a leaked
    table would hand out every live code; keyed, it hands out nothing without
    the key, which never touches the database.

    One live code per person: asking again replaces the last one, so an old
    email sitting in an inbox stops working the moment a newer one is sent.
    """

    __tablename__ = "password_reset_codes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    code_hash: Mapped[str] = mapped_column(String(64))
    #: Wrong guesses so far. The code is burned at the configured ceiling,
    #: which is what makes six digits enough.
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    #: Set when the code is used, or replaced, or burned by too many guesses.
    #: Rows are kept until they expire rather than deleted, so "how often is
    #: this account being reset?" can be answered.
    spent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PushDevice(Base):
    """One installed app that can receive a notification, and whose it is.

    Keyed by the FCM registration token, which names an installation rather
    than a person: when somebody else signs in on the same phone the row moves
    to them, so a shared counter tablet never shows the last person's alerts.
    """

    __tablename__ = "push_devices"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    #: FCM tokens are documented as opaque with no fixed length; observed ones
    #: run to about 160 characters, and this leaves room for that to grow.
    token: Mapped[str] = mapped_column(String(512), unique=True)
    platform: Mapped[str] = mapped_column(String(20))
    app_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class NotificationTemplate(Base, TimestampMixin):
    """A notification an owner sends often enough not to want to type it again.

    The built-in ones are rows like any other, put there at startup by their
    ``key`` (``services.announcements.ensure_templates``). Removing one sets
    ``deleted_at`` rather than deleting the row: a missing key is what tells the
    next start to add it, so a deleted built-in would otherwise come back after
    every deploy.
    """

    __tablename__ = "notification_templates"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    #: Names a built-in template; ``None`` for one an owner wrote.
    key: Mapped[str | None] = mapped_column(String(40), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(100))
    body: Mapped[str] = mapped_column(String(400))
    #: Who it is usually for -- ``everyone``, ``trial`` or ``ending`` -- so that
    #: choosing it also chooses them. Empty for one meant for a single account.
    audience: Mapped[str | None] = mapped_column(String(20), nullable=True)
    admins_only: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class NotificationSend(Base):
    """One notification sent from the portal, and how far it got.

    Written before the first message leaves and updated as batches go out, so
    the record of a send exists even if the process dies halfway through it --
    see ``services.announcements``. The sender's name and the audience are
    copied in, and nothing points at another table: a send stays explainable
    after the person who made it, or the account it went to, is gone.
    """

    __tablename__ = "notification_sends"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    sent_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sent_by_name: Mapped[str | None] = mapped_column(String(320), nullable=True)
    template_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    #: As typed, placeholders and all. Each person got their own rendering.
    title: Mapped[str] = mapped_column(String(100))
    body: Mapped[str] = mapped_column(String(400))
    #: ``everyone``, ``trial``, ``ending``, ``account`` or ``person``.
    audience: Mapped[str] = mapped_column(String(20))
    #: The account or person, for the two audiences that name one.
    target_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_label: Mapped[str | None] = mapped_column(String(400), nullable=True)
    admins_only: Mapped[bool] = mapped_column(Boolean, default=False)
    #: ``sending``, then ``sent``; ``failed`` when it stopped on an error and
    #: ``interrupted`` when the server restarted under it. Never resumed: some
    #: phones already have it, and nothing records which.
    status: Mapped[str] = mapped_column(String(20), default="sending")
    people: Mapped[int] = mapped_column(Integer, default=0)
    devices: Mapped[int] = mapped_column(Integer, default=0)
    delivered: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    #: Phones FCM says no longer have the app. Counted apart from ``failed``,
    #: because an uninstall is not something anybody needs to fix.
    gone: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RefreshToken(Base):
    """One row per issued refresh token, per device.

    Stored as a hash: a database leak must not hand out live sessions. Rotation
    is single-use -- see ``services.auth.rotate_refresh_token`` for why replay
    detection revokes the whole family.
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    #: Groups every token descended from one login, so replay can revoke them all.
    family_id: Mapped[str] = mapped_column(String(32), index=True)
    device_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(400), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @property
    def is_usable(self) -> bool:
        return self.revoked_at is None and as_utc(self.expires_at) > utc_now()


# --------------------------------------------------------------------------
# Connectors and companies
# --------------------------------------------------------------------------


class ConnectorStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    REVOKED = "revoked"


class Connector(Base, TimestampMixin):
    """A connector installation on a customer's Windows PC."""

    __tablename__ = "connectors"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200), default="Tally PC")
    #: Pairing secret, encrypted at rest (see ``core.crypto``). Not hashed: the
    #: connector authenticates by HMAC-ing with this secret, and verifying that
    #: signature requires the same key that produced it. The encryption key lives
    #: in the environment, so a database dump on its own yields nothing usable.
    secret_encrypted: Mapped[str] = mapped_column(Text)
    status: Mapped[ConnectorStatus] = mapped_column(
        SAEnum(ConnectorStatus, native_enum=False, length=20, values_callable=_enum_values),
        default=ConnectorStatus.PENDING,
    )

    connector_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    hostname: Mapped[str | None] = mapped_column(String(200), nullable=True)
    #: How hard this PC is willing to let us work its TallyPrime, chosen in the
    #: connector's own window and reported on every handshake. The planner turns
    #: it into slice sizes and pauses -- see ``services.sync.pace_for``. Stored
    #: rather than read live so a backfill can be planned for a PC that is not
    #: connected at that moment.
    sync_speed: Mapped[str] = mapped_column(
        String(10), default="normal", server_default="normal"
    )
    #: ``optional`` or ``regular``, from the connector's own window, reported on
    #: every handshake. Null for a connector too old to report it, which is
    #: treated as optional-only -- the cautious reading of not knowing.
    voucher_entry_mode: Mapped[str | None] = mapped_column(String(10), nullable=True)
    os: Mapped[str | None] = mapped_column(String(100), nullable=True)
    #: Query manifest from the last handshake, so the API can answer "your
    #: connector is too old for this report" instead of failing obscurely.
    capabilities: Mapped[list | None] = mapped_column(JSON, nullable=True)

    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_tally_online: Mapped[bool] = mapped_column(Boolean, default=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: Set when an admin asked for this PC to be paired again, and cleared the
    #: moment it authenticates with the credential that came out of that.
    #:
    #: It exists because of what the machine on the other end can and cannot
    #: work out for itself. Re-pairing replaces the secret, so the PC's next
    #: handshake fails its signature check -- which is indistinguishable, from
    #: the signature alone, from a genuine authentication failure. One of those
    #: means "show a code and wait to be scanned" and the other must never mean
    #: that, because a server-side fault that answered it would put an entire
    #: fleet on a pairing screen at once.
    #:
    #: This column is what tells them apart, and it can only be written by an
    #: admin deliberately asking for it.
    repair_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    organisation: Mapped[Organisation] = relationship(back_populates="connectors")
    companies: Mapped[list[Company]] = relationship(back_populates="connector")

    def supports(self, query: str) -> bool:
        # An unpaired-but-never-connected connector has no manifest yet; assume
        # capable rather than blocking the first read after install.
        if not self.capabilities:
            return True
        return any(entry.get("name") == query for entry in self.capabilities)

    def query_version(self, query: str) -> int | None:
        """The version of ``query`` this connector last reported, if any."""
        for entry in self.capabilities or ():
            if entry.get("name") == query:
                version = entry.get("version")
                return version if isinstance(version, int) else None
        return None


class ConnectorClaim(Base):
    """A shop PC waiting to be told which account it belongs to.

    This is what replaced typing a 43-character secret into a Windows PC while
    reading it off a phone. The connector shows a QR code; the owner scans it in
    the app; the credentials travel over TLS through this table instead of
    through a person.

    The direction is the point. The connector still dials *out* for this -- it
    registers a claim and then polls for the answer -- so nothing new listens on
    the customer's machine and the local page stays bound to loopback. A pairing
    flow where the phone connected directly to the PC would have been simpler
    and would have meant opening a port on a shop's network, which is the one
    thing this product does not do.

    Neither half of the credential pair is stored as it was issued:

    ``code``   is in the QR, so it is on a screen anybody in the shop can see.
    ``token``  never leaves the connector process, and is required to collect.

    Both are kept as SHA-256, so a database leak yields no pairing that can be
    completed. And because the token is what collects, photographing the QR is
    not enough to receive somebody's connector secret -- only the machine that
    drew the code can pick it up.
    """

    __tablename__ = "connector_claims"
    __table_args__ = (Index("ix_connector_claims_expiry", "expires_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    #: SHA-256 of the code shown in the QR. Unique so a repeat registration of
    #: the same code updates one row rather than growing a pile of them.
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    token_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    #: Short. A claim is completed by somebody standing at the PC with their
    #: phone out, so minutes is generous; anything longer is a code left on a
    #: screen overnight.
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    #: What the connector said about itself, so the app can show "SHOP-PC,
    #: Windows 11" rather than a hex string before the owner confirms.
    hostname: Mapped[str] = mapped_column(String(200), default="")
    os: Mapped[str] = mapped_column(String(100), default="")
    connector_version: Mapped[str] = mapped_column(String(50), default="")

    #: Filled in when somebody in the app claims this PC. Until then the claim
    #: belongs to nobody, which is why there is no foreign key on either.
    org_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    connector_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    #: The connector's new secret, encrypted with the same box that protects
    #: ``Connector.secret_encrypted`` -- it sits here for the minute or two
    #: between the owner scanning and the PC collecting, and in the clear it
    #: would be a working pairing credential at rest in a table.
    secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: Set the moment the connector collects. Collection is single-use: a second
    #: attempt gets nothing, so a captured response cannot be replayed into a
    #: second machine holding the same credentials.
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def is_expired(self) -> bool:
        return as_utc(self.expires_at) <= utc_now()


class Company(Base, TimestampMixin):
    """A set of books inside a connector's TallyPrime.

    ``tally_name`` is the exact string Tally knows it by and is what goes into
    every query envelope. It is not unique globally -- two customers both having
    a company called "Trading" is entirely normal -- so it is unique only within
    a connector.
    """

    __tablename__ = "companies"
    __table_args__ = (
        UniqueConstraint("connector_id", "tally_name", name="uq_company_connector_name"),
        Index("ix_companies_org_active", "org_id", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), index=True
    )
    connector_id: Mapped[str] = mapped_column(
        ForeignKey("connectors.id", ondelete="CASCADE"), index=True
    )
    tally_name: Mapped[str] = mapped_column(String(300))
    display_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    guid: Mapped[str | None] = mapped_column(String(100), nullable=True)
    financial_year_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    base_currency: Mapped[str] = mapped_column(String(10), default="INR")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    organisation: Mapped[Organisation] = relationship(back_populates="companies")
    connector: Mapped[Connector] = relationship(back_populates="companies")

    @property
    def label(self) -> str:
        return self.display_name or self.tally_name


class CompanyAccess(Base, TimestampMixin):
    """One staff member's permission to see one company's books.

    Admins are deliberately absent from this table. Their access follows from
    their role, so granting it per company would mean two sources of truth for
    the same question and a way for an admin to lock themselves out of the
    organisation they administer.

    So the rule is asymmetric and reads exactly as the product describes it:

        admin  ->  every company in the org
        staff  ->  only the companies listed here

    Deny-by-default matters more here than anywhere else in the schema. A staff
    member with no rows sees nothing, so forgetting to grant access shows up
    immediately as an empty list; the opposite default would show a new joiner
    every set of books in the business and nobody would notice.
    """

    __tablename__ = "company_access"
    __table_args__ = (
        UniqueConstraint("user_id", "company_id", name="uq_company_access_user_company"),
        Index("ix_company_access_user", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    #: Who granted it. "Why can this person see that?" is the first question
    #: asked when a staff member turns out to have seen more than intended.
    granted_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    #: What this person may see *inside* the company -- reports, ledger groups,
    #: stock groups -- as the exceptions an admin set (see
    #: ``services.access_policy``). ``NULL`` means none: once a company is
    #: granted, everything in it is visible until an admin switches part off.
    #:
    #: Sealed with the company's data key, because the list of what is hidden
    #: names ledgers and stock items, and those names are part of the books.
    restrictions: Mapped[Any] = mapped_column(SealedJSON, nullable=True)


# --------------------------------------------------------------------------
# Snapshots
# --------------------------------------------------------------------------


class Snapshot(Base):
    """Latest known value of one dataset for one company.

    This is what makes the product usable at all. A dashboard open must not cost
    a round trip to a desktop PC that is asleep, behind home broadband, and
    single-threaded -- so reads are served from here and refreshed out of band.

    ``payload`` holds the serialised domain objects exactly as the connector sent
    them. Deliberately opaque: a new dashboard tile is a backend deploy, not a
    migration.
    """

    __tablename__ = "snapshots"
    __table_args__ = (
        # params_key is part of the identity, not just a payload field: a
        # January day book and a February one are the same dataset for the same
        # company. Leaving it out of the constraint makes the second window
        # collide with the first and one report answers with the other's data.
        UniqueConstraint(
            "company_id", "dataset", "params_key", name="uq_snapshot_company_dataset_params"
        ),
        Index("ix_snapshots_refresh_scan", "is_stale", "refreshed_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    #: Registered query name, e.g. ``ledgers.list``.
    dataset: Mapped[str] = mapped_column(String(100))
    #: Sealed with the company's data key (see ``core.sealing``); open it
    #: through the company's cipher, never read it raw.
    payload: Mapped[Any] = mapped_column(SealedJSON)
    #: Params the payload was fetched with, so a request with different params
    #: (a different date range) is not served the wrong snapshot.
    params_key: Mapped[str] = mapped_column(String(64), default="")
    #: The params themselves, beside the hash of them. The hash answers "is this
    #: the same request?" and nothing else, which is not enough when the answer
    #: is no: a dashboard read carries today's date in its params, so at every
    #: date rollover the key moves and a connector that is switched off leaves
    #: sales and receivables with no snapshot to fall back on while cash and
    #: stock -- whose params hold no date -- keep theirs. Reported as "your
    #: Tally PC is offline" on two cards out of six. Keeping the params lets
    #: :meth:`services.reads.ReadService._stand_in` decide whether a snapshot
    #: taken for a neighbouring window may stand in.
    #:
    #: Null on rows written before this column existed; refilled by the next
    #: successful refresh, and treated as "unknown, not eligible" until then.
    #:
    #: Sealed too: a ledger report's params name the ledger.
    params: Mapped[Any] = mapped_column(SealedJSON, nullable=True)
    refreshed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    #: Set when a refresh fails, so the UI can say "showing data from 9:15am"
    #: rather than pretending it is current.
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)

    @property
    def age_seconds(self) -> float:
        return (utc_now() - as_utc(self.refreshed_at)).total_seconds()


class CompanyKey(Base):
    """One company's data key, stored only wrapped by the master key.

    The unwrapped key exists in the API process's memory and nowhere else. The
    master key that wraps it lives in AWS KMS, so this table on its own -- in a
    dump, a backup, a snapshot -- opens nothing.

    Deleting a company's rows here is **shredding**: every sealed row of that
    company, in this database and in every backup of it, becomes unreadable at
    once. The cascade from ``companies`` makes a hard-deleted company do exactly
    that.

    Versioned so a company's key can be replaced without rewriting history in
    one transaction: new rows take the highest version, and every sealed value
    names the version that opens it.
    """

    __tablename__ = "company_keys"

    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: Base64 of the wrapped key -- a KMS CiphertextBlob, or a local AES-GCM wrap.
    wrapped_key: Mapped[str] = mapped_column(Text)
    #: Which master key wrapped it: ``kms:<key id>`` or ``local:<fingerprint>``.
    #: What a master-key rotation searches on.
    master_ref: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# --------------------------------------------------------------------------
# The voucher store and its sync
# --------------------------------------------------------------------------


class VoucherRecord(Base):
    """One voucher, kept row-per-voucher rather than inside a snapshot blob.

    :class:`Snapshot` answers "what did this dataset look like at 9:15?", which
    is the right shape for a dashboard window and the wrong shape for history. A
    company with four years of books cannot be read in one export -- TallyPrime
    serves one request at a time and the attempt is what freezes the shop's till
    -- so the backfill arrives in date-ordered slices, and slices have to merge
    into something. This table is that something.

    Row-per-voucher is also what makes incremental sync expressible at all.
    Tally hands back "vouchers altered since change id N"; merging that into a
    blob would mean reading megabytes of JSON, splicing, and writing it back on
    every edit, whereas here it is an upsert on ``record_key``.

    ``payload`` is the serialised domain :class:`~tally_core.domain.transactions
    .Voucher`, so the analytics layer parses store rows and connector responses
    with the same code and cannot drift between them.
    """

    __tablename__ = "voucher_records"
    __table_args__ = (
        UniqueConstraint("company_id", "record_key", name="uq_voucher_company_key"),
        # The shape of every read: one company, one date window, newest first.
        Index("ix_voucher_records_window", "company_id", "voucher_date"),
        # How the delta cursor is recomputed after a sync.
        Index("ix_voucher_records_alter", "company_id", "alter_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    #: Tally's GUID where it gives one. Identity has to survive an edit -- a
    #: voucher whose number or date changed is the same voucher, and keying on
    #: either would leave the old copy behind as a duplicate in every total.
    record_key: Mapped[str] = mapped_column(String(128))
    voucher_date: Mapped[date] = mapped_column(Date)
    #: BigInteger because AlterID counts every edit ever made to the books and
    #: a busy company will outgrow 2^31 long before it outgrows this product.
    alter_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    #: Sealed with the company's data key. Everything a filter needs -- date,
    #: AlterID, type, effective -- sits in plain columns beside it, so no query
    #: ever has to open a payload to decide whether it wants the row.
    payload: Mapped[Any] = mapped_column(SealedJSON)
    #: Denormalised from the payload so the day book can page without parsing.
    voucher_type: Mapped[str | None] = mapped_column(String(200), nullable=True)
    #: Cancelled and optional vouchers are stored, never dropped: they belong in
    #: the day book for audit. Analytics filters on this instead.
    is_effective: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class SyncPhase(StrEnum):
    """Which half of the sync a run is doing.

    Distinct rather than a flag because they have different costs and the app
    says different things about them: a backfill is a one-off that takes minutes
    and earns a progress bar, a delta is seconds and should stay invisible.
    """

    BACKFILL = "backfill"
    DELTA = "delta"


class SyncState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    #: Ran out of chunks it could complete. Resumable -- the finished slices are
    #: kept, so a retry picks up where the connector dropped rather than
    #: re-reading everything the shop's Tally already gave us.
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_terminal(self) -> bool:
        return self in {SyncState.SUCCEEDED, SyncState.FAILED, SyncState.CANCELLED}


class CompanySyncState(Base):
    """Where a company's history sync has got to. One row per company.

    Separate from :class:`SyncRun` because a run is an attempt and this is the
    accumulated result of all of them: the cursors survive a failed run, and a
    resumed backfill reads them to know which years it can skip.
    """

    __tablename__ = "company_sync_states"

    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True
    )
    #: Earliest date Tally holds books for. The floor of the backfill, and the
    #: reason it is read from Tally rather than assumed: guessing five years
    #: back on a company that opened last year means five wasted exports.
    books_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    #: The contiguous window actually in :class:`VoucherRecord`. A read outside
    #: it must go to Tally; a read inside it is a database query.
    backfilled_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    backfilled_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    #: Highest voucher AlterID ingested. The next delta asks for what is above.
    voucher_alter_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    #: Highest master AlterID seen. Masters are small enough to re-read whole,
    #: so this is only used to decide *whether* to re-read them at all.
    master_alter_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_delta_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    #: An AlterID delta reports what changed but not what was *deleted*, so a
    #: recent window is periodically re-read in full and reconciled. Without it
    #: a voucher deleted in Tally would sit in the store forever.
    last_reconcile_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    #: Set when Tally does not report change ids at all. The sync then keeps
    #: working, by re-reading a recent date window instead.
    supports_incremental: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Which rules the stored history was read under; see
    #: ``services.sync.HISTORY_VERSION``. A store below the current version is
    #: read again in full, once, rather than trusted: before version 2 every
    #: year outside the one selected in TallyPrime came back empty, and the
    #: store recorded those years as covered -- a year of no trade, not a year
    #: not read.
    history_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    @property
    def has_history(self) -> bool:
        return self.backfilled_from is not None and self.backfilled_to is not None

    def covers(self, from_date: date, to_date: date) -> bool:
        """Whether the store can answer a window without touching Tally."""
        if not self.covers_start(from_date):
            return False
        assert self.backfilled_to is not None
        return to_date <= self.backfilled_to

    def covers_start(self, from_date: date) -> bool:
        """Whether the store holds everything from ``from_date`` onwards, up to
        :attr:`backfilled_to`.

        A window reaching back past :attr:`books_from` still counts when the
        backfill reached ``books_from``: Tally holds no vouchers before the
        books begin, so there is nothing there to be missing. Without this a
        financial-year register for a company whose books open mid-year could
        never be answered from history -- the backfill stops at the first day
        of the books, and 1 April is earlier.
        """
        if not self.has_history:
            return False
        assert self.backfilled_from is not None
        if self.backfilled_from <= from_date:
            return True
        return self.books_from is not None and self.backfilled_from <= self.books_from

    def answers_behind(self, from_date: date, to_date: date) -> bool:
        """Whether the store can answer a window that runs past its newest sync.

        Only ever as a *stale* answer, never as a current one. The part after
        :attr:`backfilled_to` is exactly the ordinary staleness a snapshot
        stand-in already has -- the figures stop at the last sync, and the
        response is dated by it -- whereas a gap at the *start* would make a
        window look quieter than it was, which no banner can explain.
        """
        if not self.covers_start(from_date):
            return False
        assert self.backfilled_to is not None
        return from_date <= self.backfilled_to < to_date


class SyncRun(Base):
    """One attempt at bringing a company's history up to date.

    Exists mostly so the phone has something honest to render. A first sync
    takes minutes, and a spinner for minutes is indistinguishable from a hang --
    so the run counts its chunks up front and reports them, which is what turns
    "please wait" into "reading Oct-Mar 2024, 3 of 8".
    """

    __tablename__ = "sync_runs"
    __table_args__ = (Index("ix_sync_runs_company_time", "company_id", "started_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    phase: Mapped[SyncPhase] = mapped_column(
        SAEnum(SyncPhase, native_enum=False, length=20, values_callable=_enum_values),
        default=SyncPhase.BACKFILL,
    )
    state: Mapped[SyncState] = mapped_column(
        SAEnum(SyncState, native_enum=False, length=20, values_callable=_enum_values),
        default=SyncState.PENDING,
        index=True,
    )
    #: Known before the first chunk runs, which is what makes the bar determinate.
    total_chunks: Mapped[int] = mapped_column(Integer, default=0)
    completed_chunks: Mapped[int] = mapped_column(Integer, default=0)
    #: Human-readable, written for a shop owner: "Apr - Sep 2024".
    current_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    vouchers_ingested: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    #: Refreshed as each chunk completes. A run whose owning backend instance was
    #: killed mid-sync stops updating this, which is how the next sweep tells a
    #: genuinely running sync from an abandoned row holding the company's lock.
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Phrased for the owner; `error` is for the support call.
    user_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Set by a cancel request. The runner checks it between chunks rather than
    #: aborting mid-export, because a half-read export still costs Tally the
    #: whole read.
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    #: The ``HISTORY_VERSION`` this run was planned under. Only a run that
    #: finishes under the current rules may raise the company's own version: a
    #: backfill planned before an upgrade and resumed after it covers only the
    #: span the old rules allowed.
    history_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    chunks: Mapped[list[SyncChunk]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="SyncChunk.seq"
    )

    @property
    def progress(self) -> float:
        """0.0 - 1.0. Chunk-counted, so it only ever moves forwards."""
        if self.total_chunks <= 0:
            return 1.0 if self.state is SyncState.SUCCEEDED else 0.0
        return min(self.completed_chunks / self.total_chunks, 1.0)

    @property
    def elapsed_seconds(self) -> float:
        end = as_utc(self.finished_at) if self.finished_at else utc_now()
        return (end - as_utc(self.started_at)).total_seconds()

    @property
    def eta_seconds(self) -> float | None:
        """Projected from chunks already done, or ``None`` before the first one.

        Deliberately not a guess: showing "about 4 minutes left" before a single
        chunk has finished would be a number invented from nothing, and the app
        renders the absence of an estimate rather than a fabricated one.
        """
        if self.state.is_terminal or self.completed_chunks == 0:
            return None
        remaining = self.total_chunks - self.completed_chunks
        if remaining <= 0:
            return 0.0
        return (self.elapsed_seconds / self.completed_chunks) * remaining


class SyncChunk(Base):
    """One date slice of a run: the unit of work, and the unit of resume.

    Slicing is the whole point of the design. A single ``vouchers.list`` over
    four years is one export that TallyPrime may never finish -- and a request
    it is still working on when the deadline passes leaves the gateway busy long
    after nobody is waiting. Eight bounded reads with a pause between them are
    the same data at a load a desktop can actually serve.
    """

    __tablename__ = "sync_chunks"
    __table_args__ = (
        UniqueConstraint("run_id", "seq", name="uq_sync_chunk_run_seq"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("sync_runs.id", ondelete="CASCADE"), index=True
    )
    #: Execution order. Newest slice first -- see ``sync.plan_backfill``.
    seq: Mapped[int] = mapped_column(Integer)
    from_date: Mapped[date] = mapped_column(Date)
    to_date: Mapped[date] = mapped_column(Date)
    label: Mapped[str] = mapped_column(String(200), default="")
    state: Mapped[SyncState] = mapped_column(
        SAEnum(SyncState, native_enum=False, length=20, values_callable=_enum_values),
        default=SyncState.PENDING,
    )
    vouchers: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    run: Mapped[SyncRun] = relationship(back_populates="chunks")


# --------------------------------------------------------------------------
# Audit
# --------------------------------------------------------------------------



class PendingVoucherState(StrEnum):
    """Where a queued entry is.

    Five states rather than a boolean, because "not yet in Tally" covers three
    situations a shopkeeper needs told apart: still waiting, being sent right
    now, and given up on.
    """

    #: Waiting for the PC to come back. The only state that is ever sent.
    WAITING = "waiting"
    #: Claimed by a drain and on its way. Set *before* the frame goes out, so a
    #: second drain cannot pick up the same row and post the voucher twice.
    SENDING = "sending"
    #: In TallyPrime. Kept rather than deleted so the app can say what happened
    #: to something somebody watched go into the queue.
    SENT = "sent"
    #: Tally refused it, or it ran out of time to try. Needs a person.
    FAILED = "failed"
    #: Withdrawn from the phone before it was sent.
    CANCELLED = "cancelled"


class PendingVoucher(Base):
    """An entry somebody created that could not reach TallyPrime yet.

    **This queue exists on the server and nowhere else** (decided 2026-09-17).
    The obvious alternative -- a queue on the shop's PC, which is what
    BizAnalyst does with a local SQLite outbox -- fails at exactly the moment it
    is needed: the PC being switched off is the case the queue is for, and a
    queue there cannot accept anything while it is off. The backend is the only
    place the phone can always reach, it already has durable storage and
    migrations, and the connector stays the thin translator CLAUDE.md requires.

    **Only provably-unsent entries are queued.** A write that timed out, or
    whose socket died mid-send, may already be in Tally and never lands here --
    see ``JobError.retryable`` on the write path. A queue that retried those
    would be a duplicate generator, and TallyPrime offers no way to tell
    afterwards which attempt landed.

    **Nothing here is invisible.** The app shows the count and the list, because
    the real danger of a queue is somebody recording a receipt, seeing it
    accepted, and walking away from a PC that never comes back.
    """

    __tablename__ = "pending_vouchers"
    __table_args__ = (
        # The drain's only query: everything waiting for one connector, oldest
        # first, so entries reach Tally in the order they were made.
        Index("ix_pending_vouchers_drain", "connector_id", "state", "created_at"),
        # What the phone asks for.
        Index("ix_pending_vouchers_company", "company_id", "state"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), index=True
    )
    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    #: Denormalised from the company so a drain can find every entry for a
    #: connector that just reconnected without joining, and so the row survives
    #: to explain itself if the company is relinked to a different PC.
    connector_id: Mapped[str] = mapped_column(String(32), index=True)
    #: Who made it. Shown in the list, because a shop with three people at the
    #: counter needs to know whose entry is stuck.
    created_by: Mapped[str | None] = mapped_column(String(32), nullable=True)

    #: The serialised domain draft, exactly as it would have been sent live.
    #: Stored whole rather than as columns so a new field on a draft does not
    #: need a migration here -- this table is a courier, not a second model of
    #: what a voucher is.
    #: Sealed with the company's data key, like every other copy of the books.
    payload: Mapped[Any] = mapped_column(SealedJSON)
    #: Denormalised for the list screen, so it can show "Receipt, Ram & Sons"
    #: without parsing every payload. The party is sealed; the kind is not,
    #: being one of six words.
    kind: Mapped[str] = mapped_column(String(32))
    party_name: Mapped[str | None] = mapped_column(SealedText, nullable=True)

    state: Mapped[PendingVoucherState] = mapped_column(
        String(16), default=PendingVoucherState.WAITING
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    #: Tally's own words from the last try. The most useful thing on the row.
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    #: Tally's id once it lands, so the app can point at the actual voucher.
    tally_voucher_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    #: When to stop trying. An entry that has waited a week must not post
    #: silently into a period nobody is looking at any more, and a queue with no
    #: expiry is one that eventually delivers a surprise.
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    #: When it reached Tally, or when we stopped trying.
    settled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @property
    def is_open(self) -> bool:
        """Still on its way -- what the phone counts as "pending"."""
        return self.state in (PendingVoucherState.WAITING, PendingVoucherState.SENDING)

class AuditLog(Base):
    """Who read what, when.

    Required by CLAUDE.md ("Audit every request"). Reads are audited, not just
    writes, because the sensitive act in a read-only accounting product *is* the
    read.
    """

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_org_time", "org_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    org_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    company_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(100), index=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    outcome: Mapped[str] = mapped_column(String(20), default="ok")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)


class UserActivityDay(Base):
    """How much one person used the product on one day. Counts, nothing else.

    The audit trail already names every screen somebody opens, but it is kept
    for two days because it grows with *traffic*. "Is this account actually
    using what it pays for?" is a question about weeks, so the trail is folded
    into this as it is written: one row per person per day they were active,
    which grows with *people* and is kept far longer.

    Deliberately holds no figure from anybody's books and no report parameter
    -- which ledger somebody opened is the customer's business, and the portal
    that reads this table must never be able to show it.

    ``day`` is an Indian calendar day, not a UTC one. A shop owner checking
    receivables at 7am is using the product *today*, and in UTC that is still
    yesterday.
    """

    __tablename__ = "user_activity_days"
    __table_args__ = (Index("ix_user_activity_org_day", "org_id", "day"),)

    user_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    #: No foreign key, like the other diagnostic tables: removing a person or an
    #: account must not rewrite what their usage was.
    org_id: Mapped[str] = mapped_column(String(32))
    first_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    #: Every audited action, including the three counted separately below.
    events: Mapped[int] = mapped_column(Integer, default=0)
    dashboard_views: Mapped[int] = mapped_column(Integer, default=0)
    report_views: Mapped[int] = mapped_column(Integer, default=0)
    entries_created: Mapped[int] = mapped_column(Integer, default=0)
    logins: Mapped[int] = mapped_column(Integer, default=0)
    #: The build they used last that day, from the headers the app already
    #: sends. Answers "who is still on the old app?" without asking anyone.
    app_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    platform: Mapped[str | None] = mapped_column(String(16), nullable=True)


class JobStat(Base):
    """One row per dispatched connector job.

    Kept separate from :class:`AuditLog` because it answers a different question
    -- "is the fleet healthy?" rather than "who saw this data?" -- and is safe to
    aggressively prune.
    """

    __tablename__ = "job_stats"
    __table_args__ = (Index("ix_jobstats_connector_time", "connector_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    connector_id: Mapped[str] = mapped_column(String(32), index=True)
    company_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    query: Mapped[str] = mapped_column(String(100))
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    from_cache: Mapped[bool] = mapped_column(Boolean, default=False)
    error_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0)


# --------------------------------------------------------------------------
# Diagnostics
# --------------------------------------------------------------------------


class LogLevel(StrEnum):
    """The subset of Python's levels that is worth storing.

    Stored as a string rather than Python's integer levels because every reader
    of this table is a human or a filter box, and ``30`` is not a level anybody
    types. ``NOTSET`` and ``CRITICAL`` collapse into ``DEBUG`` and ``ERROR`` on
    the way in -- see ``services.logs.normalise_level`` -- so the filter has
    four buckets and not nine.
    """

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class ServerLog(Base):
    """A backend log line worth keeping past a restart.

    Only WARNING and above reach this table. Everything the process logs lives
    in an in-memory ring (``services.logs.ServerLogStore``) that the portal
    tails live; this is the half that has to survive a redeploy, because the
    incident is usually reported after the container that produced it is gone.

    Deliberately not a foreign key to anything. A log row must be writable when
    the thing it describes is exactly what is broken -- including a request that
    could not resolve an organisation at all.
    """

    __tablename__ = "server_logs"
    __table_args__ = (Index("ix_server_logs_time", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    level: Mapped[str] = mapped_column(String(10), index=True)
    logger: Mapped[str] = mapped_column(String(120), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    #: Which backend process produced it. Meaningless on a single-instance
    #: deploy and essential the moment there are two: "it only happens on one
    #: instance" is otherwise an unanswerable question.
    instance_id: Mapped[str] = mapped_column(String(32), default="", index=True)
    #: Ties a log line back to the request id already on every API response, so
    #: a customer's screenshot of an error is enough to find the line.
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    #: The formatted traceback, when the record carried one. Separate from
    #: ``message`` so a list view can show one line per row without truncating
    #: the one thing worth reading.
    traceback: Mapped[str | None] = mapped_column(Text, nullable=True)


class ConnectorLog(Base):
    """A log line pushed from a customer's connector.

    This is the support view's reason to exist: when a shop rings up, the person
    who can help is not in the building, and asking an owner to find
    ``%PROGRAMDATA%\Bizector\logs`` and email it is a support call that ends in
    "never mind". So the connector ships its log over the socket it already
    holds open.

    ``org_id`` is denormalised off the connector rather than joined at read
    time. A connector row can be deleted; the logs explaining why it was deleted
    should not go with it, and the org scope is what a partner's visibility is
    checked against on every query.

    Two timestamps, and the distinction matters. ``created_at`` is when *we*
    received the line and is the only safe sort key -- a shop PC with a wrong
    system clock is common. ``logged_at`` is the connector's own clock, kept
    because "the customer's machine thinks it is six hours ago" is a real
    finding rather than noise.
    """

    __tablename__ = "connector_logs"
    __table_args__ = (
        Index("ix_connector_logs_org_time", "org_id", "created_at"),
        Index("ix_connector_logs_connector_time", "connector_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    org_id: Mapped[str] = mapped_column(String(32), index=True)
    connector_id: Mapped[str] = mapped_column(String(32), index=True)
    #: The session the line arrived on, so a support view can separate "this
    #: happened before the reconnect" from "after" without guessing at gaps.
    session_id: Mapped[str] = mapped_column(String(32), default="")
    level: Mapped[str] = mapped_column(String(10), index=True)
    logger: Mapped[str] = mapped_column(String(120), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    #: Lines the connector's bounded buffer discarded before this one. Recorded
    #: on the row rather than inferred, because a gap that reads as a quiet
    #: period is how a support session goes down the wrong path.
    dropped_before: Mapped[int] = mapped_column(Integer, default=0)
