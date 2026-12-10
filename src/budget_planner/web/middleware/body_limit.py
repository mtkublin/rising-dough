"""Reject oversized request bodies with 413 (T-Q235, Q-035).

Pure ASGI: checks ``Content-Length`` up front and counts streamed bytes for
chunked uploads, so nothing past the cap reaches a handler: ``MAX_BODY_BYTES``, or
``FEEDBACK_MAX_BODY_BYTES`` for ``POST /feedback`` only (T-FB18).
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from starlette.responses import JSONResponse

from budget_planner.domain.limits import FEEDBACK_MAX_BODY_BYTES, MAX_BODY_BYTES
from budget_planner.web.middleware.asgi import RESPONSE_START

if TYPE_CHECKING:
    from starlette.types import ASGIApp, Message, Receive, Scope, Send


class _BodyTooLargeError(Exception):
    """Raised from the wrapped ``receive`` once the streamed body passes the limit."""


#: The one route that takes a snapshot-sized body (T-FB18); every other path keeps the default.
_FEEDBACK_PATH = "/feedback"


def _body_cap(scope: Scope) -> int:
    """Body cap for this request: larger only for ``POST /feedback``."""
    if scope["method"] == "POST" and scope["path"] == _FEEDBACK_PATH:
        return FEEDBACK_MAX_BODY_BYTES
    return MAX_BODY_BYTES


async def _send_too_large(scope: Scope, receive: Receive, send: Send, limit: int) -> None:
    response = JSONResponse(
        status_code=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
        content={"detail": f"request body exceeds {limit} bytes"},
    )
    await response(scope, receive, send)


def body_limit_middleware(app: ASGIApp) -> ASGIApp:
    """Wrap ``app`` so oversized request bodies are answered with 413."""

    async def middleware(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await app(scope, receive, send)
            return
        limit = _body_cap(scope)
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            await _send_too_large(scope, receive, send, limit)
            return

        seen = 0
        started = False

        async def counting_receive() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise _BodyTooLargeError
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if message["type"] == RESPONSE_START:
                started = True
            await send(message)

        try:
            await app(scope, counting_receive, tracking_send)
        except _BodyTooLargeError:
            if started:
                raise
            await _send_too_large(scope, receive, send, limit)

    return middleware
