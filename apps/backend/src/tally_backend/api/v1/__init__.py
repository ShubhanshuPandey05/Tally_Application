"""Version 1 of the public API.

Versioned from the first release. Phones update on their own schedule -- some
never -- so a breaking change has to be able to live alongside the old shape
rather than replace it.
"""

from fastapi import APIRouter

from . import (
    access,
    auth,
    companies,
    connector_ws,
    connectors,
    data,
    health,
    pairing,
    portal,
    portal_logs,
    portal_notifications,
    portal_sales,
    portal_usage,
    public,
    push,
    sync,
    team,
    vouchers,
)

api_router = APIRouter()
api_router.include_router(health.router)
#: Aggregate counts for the marketing site. The only route that reads customer
#: data without a token, which is why it lives in a module of its own -- what an
#: anonymous caller can see should be a file, not the result of a search.
api_router.include_router(public.router)
api_router.include_router(auth.router)
#: The connector's pairing claims. Unauthenticated because a connector that has
#: never been paired holds nothing to authenticate with -- which is exactly why
#: it sits beside `public` rather than among the token-guarded routers.
api_router.include_router(pairing.router)
api_router.include_router(team.router)
api_router.include_router(push.router)
#: The management portal. Same version prefix, entirely separate authority --
#: a customer's token is refused by `typ` before any handler in it runs.
api_router.include_router(portal.router)
#: The portal's support view. Same prefix and the same authority as above, kept
#: in its own module because deciding what an account is entitled to and finding
#: out why one customer's PC stopped talking are different jobs.
api_router.include_router(portal_logs.router)
#: Who is using the product and how much. Counts only, same authority again.
api_router.include_router(portal_usage.router)
#: Plans sold, by partner. Same authority and scoping as the rest of the portal.
api_router.include_router(portal_sales.router)
#: Notifications an owner sends to people's phones, and their templates.
api_router.include_router(portal_notifications.router)
api_router.include_router(connectors.router)
api_router.include_router(companies.router)
api_router.include_router(sync.router)
api_router.include_router(data.router)
api_router.include_router(vouchers.router)
#: Who may see which reports, ledgers and stock inside a company.
api_router.include_router(access.router)
#: The connector's outbound WebSocket. Not part of the phone-facing surface.
api_router.include_router(connector_ws.router)

__all__ = ["api_router"]
