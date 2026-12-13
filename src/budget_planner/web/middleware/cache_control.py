"""``Cache-Control: no-store`` on authenticated responses (T-D55, ADR-0078 §2).

Pure-ASGI middleware. When ``request.state.user`` is populated (by
:func:`~budget_planner.web.middleware.auth.auth_required_middleware`) and the
path is not under ``/static/``, the response gets ``Cache-Control: no-store``,
replacing any weaker value a route set. Anonymous responses (login page,
``/health``, ``/ready``) are left untouched. Static assets (T-MT95) get a long
immutable policy when the URL carries the release version (``?v=``, see
``templating.versioned_asset_url``) and a revalidating policy otherwise.

Position: inside ``AuthRequired`` (so the user is hydrated) and outside
``MustChangePassword`` / ``AdminRequired`` / CSRF so their redirects and 404s
are covered too.
"""

from __future__ import annotations

from starlette.datastructures import QueryParams
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from budget_planner.web.middleware.asgi import (
    CACHE_CONTROL_HEADER,
    NO_STORE,
    RESPONSE_START,
    http_only,
    set_header,
)

_STATIC_PREFIX = "/static/"
VERSIONED_STATIC = "public, max-age=31536000, immutable"
UNVERSIONED_STATIC = "public, max-age=0, must-revalidate"
_CACHEABLE = frozenset({200, 304})


def _is_authenticated(scope: Scope) -> bool:
    state = scope.get("state") or {}
    return state.get("user") is not None


def _is_versioned(scope: Scope) -> bool:
    return "v" in QueryParams(scope.get("query_string", b""))


async def _static_policy(app: ASGIApp, scope: Scope, receive: Receive, send: Send) -> None:
    value = VERSIONED_STATIC if _is_versioned(scope) else UNVERSIONED_STATIC

    async def send_wrapper(message: Message) -> None:
        if message["type"] == RESPONSE_START and message["status"] in _CACHEABLE:
            set_header(message, CACHE_CONTROL_HEADER, value)
        await send(message)

    await app(scope, receive, send_wrapper)


async def _mark_no_store(app: ASGIApp, scope: Scope, receive: Receive, send: Send) -> None:
    if scope["path"].startswith(_STATIC_PREFIX):
        await _static_policy(app, scope, receive, send)
        return

    async def send_wrapper(message: Message) -> None:
        if message["type"] == RESPONSE_START and _is_authenticated(scope):
            set_header(message, CACHE_CONTROL_HEADER, NO_STORE)
        await send(message)

    await app(scope, receive, send_wrapper)


def cache_control_middleware(app: ASGIApp) -> ASGIApp:
    """Mark every authenticated, non-static response ``no-store``."""
    return http_only(app, _mark_no_store)
