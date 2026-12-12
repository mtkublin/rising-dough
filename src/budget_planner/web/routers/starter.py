"""Starter check-in routes (requirements S1.3, T-GS15).

``POST /starter/checkins`` records "nothing to log" for a day on or before today (a repeat is an
idempotent 200); ``POST /starter/checkins/{day}/delete`` undoes it (soft delete, audited; 404
when the day has no live manual check-in). Both answer with the check-in control fragment and
``HX-Trigger: starter-changed``; neither toasts (S1.8).
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response

from budget_planner.domain.errors import NotFoundError
from budget_planner.services import starter as starter_svc
from budget_planner.web.deps import current_user_id, get_db, get_today
from budget_planner.web.errors import not_found_response
from budget_planner.web.htmx import Event, trigger
from budget_planner.web.params import parse_date
from budget_planner.web.starter_view import control_response, parse_checkin_day

router = APIRouter(tags=["starter"])


@router.post("/starter/checkins")
def create_checkin(
    request: Request,
    day: str = Form(""),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    control = starter_svc.check_in(conn, user_id, parse_checkin_day(day), today)
    return control_response(request, control, mutated=True, focus="undo")


@router.post("/starter/checkins/{day}/delete")
def undo_checkin(
    day: str,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    parsed = parse_checkin_day(day)
    try:
        control = starter_svc.undo_check_in(conn, user_id, parsed, today)
    except NotFoundError:
        gone = not_found_response(request, "check-in", parsed.isoformat())
        trigger(gone, Event.STARTER_CHANGED)  # the control refetches and drops the stale undo
        return gone
    return control_response(request, control, mutated=True, focus="open")


@router.get("/starter/checkins/control", response_class=HTMLResponse)
def checkin_control(
    request: Request,
    acted: str = "",
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> HTMLResponse:
    """The control as stored now: the refetch when another mutation fed the starter."""
    control = starter_svc.checkin_control(conn, user_id, today, parse_date(acted))
    return control_response(request, control, mutated=False)
