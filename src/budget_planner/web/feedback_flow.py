"""Form model and JSON answers for ``POST /feedback`` (T-FB19, ADR-0182, requirements 17).

The router stays a single call; the form parsing and the status mapping live here. Snapshot
size and gzip checks reuse :func:`budget_planner.domain.snapshot.decode`.
"""

from __future__ import annotations

import base64
import binascii
import sqlite3
from datetime import datetime
from http import HTTPStatus
from typing import Final

from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain import snapshot
from budget_planner.domain.feedback_issue import ReportInput, ReportMeta
from budget_planner.domain.ports import FeedbackSink, TokenSource
from budget_planner.services import feedback as feedback_service
from budget_planner.web.auth_deps import RETRY_AFTER

_REPORT_ID_BYTES: Final = 12  # 16 url-safe characters
_META_MAX: Final = 200  # browser-supplied context is clipped, never trusted for size
SNAPSHOT_TOO_LARGE: Final = (
    "The page snapshot is too large. Untick “attach this page” and send again."
)
SNAPSHOT_UNREADABLE: Final = "The page snapshot could not be read. Send again without it."
RATE_LIMITED_COPY: Final = "Too many reports at once. Try again in a minute."
UNAVAILABLE_COPY: Final = "Could not send the report right now. Try again later."


class FeedbackForm(BaseModel):
    """What the dialog posts. Unknown fields (such as a client-sent app version) are ignored."""

    model_config = ConfigDict(populate_by_name=True)

    title: str = ""
    details: str = ""
    type_: str = Field(default="bug", alias="type")
    location: str = ""
    snapshot_b64: str = Field(default="", alias="snapshot")
    view: str = ""
    path: str = ""
    theme: str = ""
    viewport: str = ""
    browser: str = ""
    locale: str = ""
    time_zone: str = ""


def _errors(status: HTTPStatus, errors: dict[str, str]) -> JSONResponse:
    return JSONResponse({"errors": errors}, status_code=status)


def _snapshot_gz(encoded: str) -> tuple[bytes | None, JSONResponse | None]:
    """Base64 text to gzip bytes, or the 413 / 422 answer when it cannot be used."""
    if not encoded:
        return None, None
    try:
        gz = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return None, _errors(HTTPStatus.UNPROCESSABLE_ENTITY, {"snapshot": SNAPSHOT_UNREADABLE})
    status = snapshot.decode(gz).status
    if status == "too_large":
        return None, _errors(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"snapshot": SNAPSHOT_TOO_LARGE})
    if status != "ok":
        return None, _errors(HTTPStatus.UNPROCESSABLE_ENTITY, {"snapshot": SNAPSHOT_UNREADABLE})
    return gz, None


def _meta(form: FeedbackForm, report_id: str, app_version: str) -> ReportMeta:
    return ReportMeta(
        report_id=report_id,
        submitted_at_utc=clock.iso_utc(clock.utc_now()),
        view=form.view[:_META_MAX],
        path=form.path[:_META_MAX],
        app_version=app_version,
        theme=form.theme[:_META_MAX],
        viewport=form.viewport[:_META_MAX],
        browser=form.browser[:_META_MAX],
        locale=form.locale[:_META_MAX],
        time_zone=form.time_zone[:_META_MAX],
    )


def file_report_response(  # the request's form, its principal and the ports
    conn: sqlite3.Connection,
    sink: FeedbackSink,
    cache: feedback_service.FeedbackCache,
    *,
    tokens: TokenSource,
    settings: Settings,
    form: FeedbackForm,
    user_id: int,
    now: datetime,
) -> JSONResponse:
    """File the report and answer 201, 413, 422, 429 or 503 as JSON."""
    gz, rejected = _snapshot_gz(form.snapshot_b64)
    if rejected is not None:
        return rejected
    report_id = tokens.new_token(_REPORT_ID_BYTES)
    result = feedback_service.submit(
        conn,
        sink,
        cache,
        user_id=user_id,
        marker_key=settings.feedback_marker_key.get_secret_value(),
        type_=form.type_,
        report=ReportInput(title=form.title, location=form.location, details=form.details),
        meta=_meta(form, report_id, settings.app_version),
        snapshot_gz=gz,
        now=now,
    )
    if result.status == "invalid":
        return _errors(HTTPStatus.UNPROCESSABLE_ENTITY, result.errors)
    if result.status == "rate_limited":
        return JSONResponse(
            {"errors": {"form": RATE_LIMITED_COPY}},
            status_code=HTTPStatus.TOO_MANY_REQUESTS,
            headers={RETRY_AFTER: str(result.retry_after_seconds)},
        )
    if result.ref is None:
        return _errors(HTTPStatus.SERVICE_UNAVAILABLE, {"form": UNAVAILABLE_COPY})
    return JSONResponse(
        {"report_id": report_id, "issue": result.ref.number, "type": form.type_},
        status_code=HTTPStatus.CREATED,
    )
