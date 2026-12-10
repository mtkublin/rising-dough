"""``POST /feedback``: file a report as a GitHub issue (T-FB19, ADR-0182, requirements 17).

Thin layer over :mod:`budget_planner.services.feedback`; form parsing and the JSON answers are
in :mod:`budget_planner.web.feedback_flow`. The handler is a plain ``def`` so FastAPI runs it in
the threadpool: decoding, sanitizing and masking a 2 MB snapshot is seconds of CPU and must
never block the event loop. The app version comes from ``Settings.app_version`` only.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse

from budget_planner.config import Settings
from budget_planner.domain.ports import TokenSource
from budget_planner.web.auth_deps import rate_limit_now
from budget_planner.web.deps import current_user, get_db, get_settings_dep, get_token_source
from budget_planner.web.feedback_flow import FeedbackForm, file_report_response
from budget_planner.web.middleware.auth import CurrentUser

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("")
def submit_report(
    request: Request,
    *,
    form: Annotated[FeedbackForm, Form()],
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    user: Annotated[CurrentUser, Depends(current_user)],
    tokens: Annotated[TokenSource, Depends(get_token_source)],
    now: Annotated[datetime, Depends(rate_limit_now)],
) -> JSONResponse:
    """File one report; answers 201, 413, 422, 429 or 503, all JSON."""
    return file_report_response(
        conn,
        request.app.state.feedback_sink,
        request.app.state.feedback_cache,
        tokens=tokens,
        settings=settings,
        form=form,
        user_id=user.id,
        now=now,
    )
