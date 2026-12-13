"""Starter routes: check-ins (S1.3, T-GS15), the header badge and the drawer (S1.8, T-GS15b).

``POST /starter/checkins`` records "nothing to log" for a day on or before today (a repeat is an
idempotent 200); ``POST /starter/checkins/{day}/delete`` undoes it (soft delete, audited; 404
when the day has no live manual check-in). Both answer with the check-in control fragment and
``HX-Trigger: starter-changed``; neither toasts (S1.8). ``GET /starter/badge`` syncs milestones
and answers the badge (``data-fed`` for an unseen feed) with one out-of-band toast per new
milestone; ``GET /starter`` is the drawer and records the look. A hidden starter (S1.9): the
badge is an empty 200, the drawer 404.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.errors import NotFoundError
from budget_planner.services import starter as starter_svc
from budget_planner.web.deps import current_user_id, get_db, get_settings_dep, get_today
from budget_planner.web.dialogs import dialog_response
from budget_planner.web.errors import not_found_response
from budget_planner.web.htmx import Event, trigger
from budget_planner.web.params import parse_date
from budget_planner.web.rendering import is_hx_request, render
from budget_planner.web.starter_view import (
    badge_response,
    control_response,
    drawer_page,
    fresh_card,
    parse_checkin_day,
)

router = APIRouter(tags=["starter"])


@router.post("/starter/checkins")
def create_checkin(
    request: Request,
    day: str = Form(""),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    settings: Settings = Depends(get_settings_dep),
    today: date = Depends(get_today),
) -> Response:
    control = starter_svc.check_in(conn, user_id, parse_checkin_day(day), today)
    card = fresh_card(conn, user_id, today, settings)
    return control_response(request, control, mutated=True, focus="undo", card=card)


@router.post("/starter/checkins/{day}/delete")
def undo_checkin(
    day: str,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    settings: Settings = Depends(get_settings_dep),
    today: date = Depends(get_today),
) -> Response:
    parsed = parse_checkin_day(day)
    try:
        control = starter_svc.undo_check_in(conn, user_id, parsed, today)
    except NotFoundError:
        gone = not_found_response(request, "check-in", parsed.isoformat())
        trigger(gone, Event.STARTER_CHANGED)  # the control refetches and drops the stale undo
        return gone
    card = fresh_card(conn, user_id, today, settings)
    return control_response(request, control, mutated=True, focus="open", card=card)


@router.get("/starter/checkins/control", response_class=HTMLResponse)
def checkin_control(
    request: Request,
    acted: str = "",
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    settings: Settings = Depends(get_settings_dep),
    today: date = Depends(get_today),
) -> HTMLResponse:
    """The control as stored now: the refetch when another mutation fed the starter."""
    control = starter_svc.checkin_control(conn, user_id, today, parse_date(acted))
    card = fresh_card(conn, user_id, today, settings)
    return control_response(request, control, mutated=False, card=card)


@router.get("/starter/badge")
def badge(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    settings: Settings = Depends(get_settings_dep),
) -> Response:
    """The header badge as stored now; new milestones toast once (S1.8)."""
    return badge_response(request, starter_svc.badge(conn, user_id, clock.utc_now(), settings))


@router.get("/starter", response_class=HTMLResponse)
def drawer(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    settings: Settings = Depends(get_settings_dep),
) -> Response:
    """The starter drawer: feeds, setup milestones, achievements; 404 while hidden (S1.9)."""
    shown = starter_svc.drawer(conn, user_id, clock.utc_now(), settings)
    if shown is None:
        return not_found_response(request, "starter", "drawer")
    if not is_hx_request(request):  # the badge's no-JS target: the same drawer as a full page
        return render(request, "pages/starter/index.html", page=drawer_page(shown), full_page=True)
    # the look cleared the unseen flag: the closing drawer refetches the badge (not now: that would
    # replace the badge the dialog returns focus to)
    return dialog_response(request, "fragments/starter/drawer.html", {"page": drawer_page(shown)})
