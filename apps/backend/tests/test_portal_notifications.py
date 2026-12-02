"""Notifications an owner sends from the portal, and the templates behind them.

What matters most here is quiet when it breaks:

* **Who it reaches.** "On free trial" and "plan ending soon" must pick the same
  accounts the Sales page counts, and "only admins" must not leak to staff. A
  wrong audience looks like a successful send.
* **What each phone reads.** Placeholders are filled in per person; a template
  that went out with "{name}" in it, or with somebody else's business name, is
  the kind of mistake every customer sees at once.
* **What the record says.** A send is written down before it starts and counted
  as it goes, and a restart leaves it marked interrupted rather than "sending"
  for ever.

FCM itself is replaced at the push service's transport, as in the queued-entry
tests; everything on our side of it runs for real.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from test_portal import make_partner

from tally_backend.core.security import hash_password
from tally_backend.db.models import (
    AuditLog,
    Membership,
    NotificationSend,
    NotificationTemplate,
    Organisation,
    OrgStatus,
    PushDevice,
    Role,
    User,
    utc_now,
)
from tally_backend.services.announcements import (
    DEFAULT_TEMPLATES,
    ensure_templates,
    first_name,
    render,
)
from tally_backend.services.push import SendResult

pytestmark = pytest.mark.asyncio

BASE = "/v1/portal/notifications"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


@pytest.fixture
def pushed(app) -> list[tuple[str, dict[str, Any]]]:
    """Every message handed to FCM, with push switched on."""
    sent: list[tuple[str, dict[str, Any]]] = []

    async def capture(token: str, message: dict[str, Any]) -> SendResult:
        sent.append((token, message))
        return SendResult(ok=True)

    push = app.state.push
    push._account = {"project_id": "test", "client_email": "x", "private_key": "x"}
    push.transport = capture
    return sent


async def add_org(app, name: str, **fields: Any) -> str:
    async with app.state.session_factory() as session:
        org = Organisation(name=name, status=fields.pop("status", OrgStatus.ACTIVE), **fields)
        session.add(org)
        await session.commit()
        return org.id


async def add_person(
    app,
    org_id: str,
    full_name: str | None,
    *,
    role: Role = Role.STAFF,
    phones: int = 1,
    active: bool = True,
) -> str:
    async with app.state.session_factory() as session:
        user = User(
            email=f"{(full_name or 'nameless').lower().replace(' ', '.')}.{org_id[:6]}@shop.in",
            password_hash=hash_password("a-sufficiently-long-password"),
            full_name=full_name,
            is_active=active,
        )
        session.add(user)
        await session.flush()
        session.add(Membership(user_id=user.id, org_id=org_id, role=role))
        for index in range(phones):
            session.add(
                PushDevice(user_id=user.id, token=f"tok-{user.id}-{index}", platform="android")
            )
        await session.commit()
        return user.id


async def reach(client: AsyncClient, owner: dict, **body: Any) -> dict:
    response = await client.post(f"{BASE}/reach", json=body, headers=owner["headers"])
    assert response.status_code == 200, response.text
    return response.json()


async def send(client: AsyncClient, owner: dict, **body: Any):
    body.setdefault("title", "Hello")
    body.setdefault("body", "News for you.")
    return await client.post(f"{BASE}/send", json=body, headers=owner["headers"])


async def sends(app) -> list[NotificationSend]:
    async with app.state.session_factory() as session:
        return list(
            (
                await session.scalars(
                    select(NotificationSend).order_by(NotificationSend.created_at)
                )
            ).all()
        )


async def shop(app) -> dict[str, str]:
    """One account: an admin and a member of staff, a phone each."""
    org_id = await add_org(app, "Sharma Electricals")
    return {
        "org_id": org_id,
        "admin": await add_person(app, org_id, "Ravi Sharma", role=Role.ADMIN),
        "staff": await add_person(app, org_id, "Meena Joshi"),
    }


# --------------------------------------------------------------------------
# Who may use it
# --------------------------------------------------------------------------


async def test_only_an_owner_can_send_or_see_them(app, client, platform_owner) -> None:
    partner = await make_partner(app, client, "partner@resell.in")

    for method, path, body in (
        ("GET", BASE, None),
        ("GET", f"{BASE}/sends", None),
        ("POST", f"{BASE}/reach", {"audience": "everyone"}),
        ("POST", f"{BASE}/send", {"audience": "everyone", "title": "t", "body": "b"}),
        ("POST", f"{BASE}/templates", {"name": "n", "title": "t", "body": "b"}),
    ):
        response = await client.request(method, path, json=body, headers=partner["headers"])
        assert response.status_code == 403, (path, response.text)


async def test_a_customer_token_is_refused_outright(app, client, registered) -> None:
    response = await client.get(BASE, headers=registered["headers"])
    assert response.status_code == 401


# --------------------------------------------------------------------------
# Templates
# --------------------------------------------------------------------------


async def test_the_built_in_templates_are_there_once(app, client, platform_owner) -> None:
    body = (await client.get(BASE, headers=platform_owner["headers"])).json()

    assert [t["name"] for t in body["templates"]] == [t.name for t in DEFAULT_TEMPLATES]
    assert all(t["built_in"] for t in body["templates"])
    assert body["placeholders"] == ["name", "business"]
    # A restart adds nothing that is already there.
    assert await ensure_templates(app.state.session_factory) == 0


async def test_a_deleted_built_in_template_stays_deleted(app, client, platform_owner) -> None:
    templates = (await client.get(BASE, headers=platform_owner["headers"])).json()["templates"]
    doomed = templates[0]

    response = await client.delete(
        f"{BASE}/templates/{doomed['id']}", headers=platform_owner["headers"]
    )
    assert response.status_code == 204

    # The next start must not quietly put it back.
    assert await ensure_templates(app.state.session_factory) == 0
    after = (await client.get(BASE, headers=platform_owner["headers"])).json()["templates"]
    assert doomed["id"] not in {t["id"] for t in after}


async def test_an_edited_built_in_template_is_not_added_again(
    app, client, platform_owner
) -> None:
    template = (await client.get(BASE, headers=platform_owner["headers"])).json()["templates"][0]

    response = await client.put(
        f"{BASE}/templates/{template['id']}",
        json={
            "name": "Our new version",
            "title": "Version 2 is here, {name}",
            "body": "Update from Google Play.",
            "audience": "everyone",
        },
        headers=platform_owner["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["built_in"] is True

    assert await ensure_templates(app.state.session_factory) == 0
    names = [
        t["name"]
        for t in (await client.get(BASE, headers=platform_owner["headers"])).json()["templates"]
    ]
    assert "Our new version" in names
    assert DEFAULT_TEMPLATES[0].name not in names


async def test_an_owner_can_write_their_own_template(app, client, platform_owner) -> None:
    response = await client.post(
        f"{BASE}/templates",
        json={
            "name": "  Diwali  ",
            "title": "Happy Diwali,\n{name}",
            "body": "From all of us at Bizector.",
            "audience": None,
            "admins_only": False,
        },
        headers=platform_owner["headers"],
    )

    assert response.status_code == 201, response.text
    created = response.json()
    assert created["name"] == "Diwali"
    # A title is one line on a phone, so a line break in it becomes a space.
    assert created["title"] == "Happy Diwali, {name}"
    assert created["built_in"] is False
    templates = (await client.get(BASE, headers=platform_owner["headers"])).json()["templates"]
    assert templates[-1]["id"] == created["id"], "the owner's own come after the built-in ones"


@pytest.mark.parametrize(
    ("field", "value", "says"),
    [
        ("title", "Your dues are {amount}", "{amount} cannot be filled in"),
        ("body", "Hello {name", "is not closed"),
        ("title", "x" * 66, "65 characters"),
        ("body", "   ", "Write the message"),
    ],
)
async def test_template_words_are_checked(
    app, client, platform_owner, field: str, value: str, says: str
) -> None:
    body = {"name": "Check", "title": "A title", "body": "A message."}
    body[field] = value

    response = await client.post(f"{BASE}/templates", json=body, headers=platform_owner["headers"])

    assert response.status_code == 400, response.text
    assert says in response.json()["error"]["message"]


# --------------------------------------------------------------------------
# Who it reaches
# --------------------------------------------------------------------------


async def test_reach_counts_people_and_phones(app, client, platform_owner) -> None:
    people = await shop(app)
    await add_person(app, people["org_id"], "Second Phone", phones=2)
    await add_person(app, people["org_id"], "No Phone", phones=0)
    await add_person(app, people["org_id"], "Switched Off", active=False)

    everyone = await reach(client, platform_owner, audience="everyone")
    assert (everyone["people"], everyone["everyone"], everyone["devices"]) == (3, 4, 4)

    admins = await reach(
        client, platform_owner, audience="account", target_id=people["org_id"], admins_only=True
    )
    assert (admins["people"], admins["devices"]) == (1, 1)
    assert admins["label"] == "Sharma Electricals"

    one = await reach(client, platform_owner, audience="person", target_id=people["staff"])
    assert (one["people"], one["devices"]) == (1, 1)
    assert one["label"] == "Meena Joshi, Sharma Electricals"


async def test_only_admins_is_ignored_for_one_person(app, client, platform_owner) -> None:
    people = await shop(app)

    one = await reach(
        client, platform_owner, audience="person", target_id=people["staff"], admins_only=True
    )

    assert one["people"] == 1, "choosing a person is choosing them, whatever their role"


async def test_trial_and_ending_pick_the_sales_pages_accounts(
    app, client, platform_owner
) -> None:
    now = utc_now()
    trial = await add_org(
        app, "On Trial", trial_granted_at=now, expires_at=now + timedelta(days=5)
    )
    trial_over = await add_org(
        app, "Trial Over", trial_granted_at=now, expires_at=now - timedelta(days=1)
    )
    ending = await add_org(
        app, "Ending Soon", approved_at=now, expires_at=now + timedelta(days=10)
    )
    later = await add_org(app, "Ends Later", approved_at=now, expires_at=now + timedelta(days=90))
    ended = await add_org(app, "Ended", approved_at=now, expires_at=now - timedelta(days=2))
    suspended = await add_org(
        app,
        "Suspended",
        status=OrgStatus.SUSPENDED,
        approved_at=now,
        expires_at=now + timedelta(days=10),
    )
    for org_id in (trial, trial_over, ending, later, ended, suspended):
        await add_person(app, org_id, "Owner", role=Role.ADMIN)

    on_trial = await reach(client, platform_owner, audience="trial")
    ending_soon = await reach(client, platform_owner, audience="ending")

    assert on_trial["people"] == 1
    assert ending_soon["people"] == 1
    sales = (
        await client.get(
            "/v1/portal/reports/sales?from=2026-04-01&to=2027-03-31",
            headers=platform_owner["headers"],
        )
    ).json()["totals"]
    assert (sales["on_trial"], sales["expiring_soon"]) == (1, 1)


# --------------------------------------------------------------------------
# Sending
# --------------------------------------------------------------------------


async def test_each_person_reads_their_own_name_and_business(
    app, client, platform_owner, pushed
) -> None:
    people = await shop(app)

    response = await send(
        client,
        platform_owner,
        audience="account",
        target_id=people["org_id"],
        title="Hello {name}",
        body="News for {business}.",
    )
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "sending"
    await app.state.announcer.drain()

    read = sorted((message["notification"]["title"], token) for token, message in pushed)
    assert [title for title, _ in read] == ["Hello Meena", "Hello Ravi"]
    assert all(
        message["notification"]["body"] == "News for Sharma Electricals." for _, message in pushed
    )
    assert all(message["data"] == {"kind": "announcement"} for _, message in pushed)

    [record] = await sends(app)
    assert (record.status, record.people, record.devices, record.delivered) == ("sent", 2, 2, 2)
    assert record.title == "Hello {name}", "what was typed is kept, not one person's copy"
    assert record.target_label == "Sharma Electricals"
    assert record.sent_by_name == "Platform Owner"


async def test_only_admins_reaches_only_admins(app, client, platform_owner, pushed) -> None:
    people = await shop(app)

    await send(client, platform_owner, audience="everyone", admins_only=True)
    await app.state.announcer.drain()

    assert [token for token, _ in pushed] == [f"tok-{people['admin']}-0"]


async def test_a_send_is_audited_and_listed(app, client, platform_owner, pushed) -> None:
    await shop(app)

    response = await send(client, platform_owner, audience="everyone")
    await app.state.announcer.drain()

    listed = (await client.get(f"{BASE}/sends", headers=platform_owner["headers"])).json()
    assert [row["id"] for row in listed] == [response.json()["id"]]
    assert listed[0]["status"] == "sent"
    async with app.state.session_factory() as session:
        actions = (
            await session.scalars(
                select(AuditLog.action).where(AuditLog.action == "portal.send_notification")
            )
        ).all()
    assert actions == ["portal.send_notification"]


async def test_a_phone_without_the_app_is_counted_and_forgotten(
    app, client, platform_owner, pushed
) -> None:
    people = await shop(app)

    async def staff_uninstalled(token: str, message: dict[str, Any]) -> SendResult:
        if people["staff"] in token:
            return SendResult(ok=False, gone=True)
        return SendResult(ok=True)

    app.state.push.transport = staff_uninstalled
    await send(client, platform_owner, audience="account", target_id=people["org_id"])
    await app.state.announcer.drain()

    [record] = await sends(app)
    assert (record.delivered, record.failed, record.gone) == (1, 0, 1)
    async with app.state.session_factory() as session:
        left = (await session.scalars(select(PushDevice.user_id))).all()
    assert left == [people["admin"]]


async def test_a_refusing_fcm_is_counted_not_raised(app, client, platform_owner, pushed) -> None:
    await shop(app)

    async def down(token: str, message: dict[str, Any]) -> SendResult:
        raise RuntimeError("FCM is down")

    app.state.push.transport = down
    await send(client, platform_owner, audience="everyone")
    await app.state.announcer.drain()

    [record] = await sends(app)
    assert (record.status, record.delivered, record.failed) == ("sent", 0, 2)


async def test_large_audiences_go_out_in_batches(app, client, platform_owner, pushed) -> None:
    org_id = await add_org(app, "Big Shop")
    for index in range(7):
        await add_person(app, org_id, f"Person {index}")
    app.state.announcer._batch = 3

    await send(client, platform_owner, audience="everyone")
    await app.state.announcer.drain()

    assert len({token for token, _ in pushed}) == 7, "every phone once, none twice"
    [record] = await sends(app)
    assert (record.delivered, record.devices) == (7, 7)


async def test_sending_without_firebase_is_refused(app, client, platform_owner) -> None:
    await shop(app)
    assert not app.state.push.enabled

    response = await send(client, platform_owner, audience="everyone")

    assert response.status_code == 503
    assert "BIZECTOR_FCM_SERVICE_ACCOUNT" in response.json()["error"]["message"]
    assert await sends(app) == []


async def test_an_audience_nobody_can_hear_is_refused(
    app, client, platform_owner, pushed
) -> None:
    org_id = await add_org(app, "No Phones")
    await add_person(app, org_id, "Old App", phones=0)

    response = await send(client, platform_owner, audience="account", target_id=org_id)

    assert response.status_code == 409
    assert "latest app" in response.json()["error"]["message"]
    assert await sends(app) == []


async def test_one_account_needs_an_account(app, client, platform_owner, pushed) -> None:
    response = await send(client, platform_owner, audience="account")
    assert response.status_code == 400
    assert response.json()["error"]["message"] == "Choose the account to send to."

    missing = await send(client, platform_owner, audience="account", target_id="nope")
    assert missing.status_code == 404


async def test_a_send_the_server_died_under_is_marked_interrupted(app) -> None:
    async with app.state.session_factory() as session:
        session.add(
            NotificationSend(
                title="t",
                body="b",
                audience="everyone",
                status="sending",
                people=4,
                devices=4,
                delivered=1,
                failed=0,
                gone=0,
                admins_only=False,
            )
        )
        await session.commit()

    assert await app.state.announcer.recover() == 1
    [record] = await sends(app)
    assert record.status == "interrupted"
    assert record.finished_at is not None
    assert record.delivered == 1, "how far it got is kept"


async def test_a_send_that_breaks_partway_says_so(app, client, platform_owner, pushed) -> None:
    await shop(app)

    async def broken(*args: Any, **kwargs: Any):
        raise RuntimeError("database went away")

    app.state.announcer._next = broken
    await send(client, platform_owner, audience="everyone")
    await app.state.announcer.drain()

    [record] = await sends(app)
    assert record.status == "failed"


async def test_people_in_an_account_show_who_can_be_reached(
    app, client, platform_owner
) -> None:
    people = await shop(app)
    await add_person(app, people["org_id"], "No Phone", phones=0)

    response = await client.get(
        f"{BASE}/accounts/{people['org_id']}/people", headers=platform_owner["headers"]
    )

    assert response.status_code == 200, response.text
    listed = {person["full_name"]: person for person in response.json()}
    assert listed["Ravi Sharma"]["role"] == "admin"
    assert listed["Ravi Sharma"]["devices"] == 1
    assert listed["No Phone"]["devices"] == 0


# --------------------------------------------------------------------------
# The words
# --------------------------------------------------------------------------


async def test_a_missing_name_still_reads_as_a_greeting() -> None:
    assert first_name("Ravi Kumar Sharma") == "Ravi"
    assert first_name(None) == "there"
    assert render("Hi {name}, {business}", name="", business="Sharma") == "Hi there, Sharma"


async def test_templates_never_hold_a_placeholder_we_cannot_fill(app) -> None:
    async with app.state.session_factory() as session:
        templates = (await session.scalars(select(NotificationTemplate))).all()
    for template in templates:
        rendered = render(template.title + template.body, name="Ravi", business="Sharma")
        assert "{" not in rendered and "}" not in rendered, template.name
