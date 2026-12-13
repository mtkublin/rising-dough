"""Starter routes: check-ins (S1.3, T-GS15), the header badge and the drawer (S1.8, T-GS15b).

``POST /starter/checkins`` records "nothing to log" for a day on or before today (a repeat is an
idempotent 200); ``POST /starter/checkins/{day}/delete`` undoes it (soft delete, audited; 404
when the day has no live manual check-in). Both answer with the check-in control fragment and
``HX-Trigger: starter-changed``; neither toasts (S1.8). ``GET /starter/badge`` syncs milestones
and answers the badge (``data-fed`` for an unseen feed) with one out-of-band toast per new
milestone; ``GET /starter`` is the drawer and records the look. A hidden starter (S1.9): the
badge is 204, the drawer 404.

``GET /starter/welcome`` is the standalone "Meet Levi" dialog (S1.6, T-GS17b; 404 while hidden); it
writes nothing. ``POST /starter/welcome`` (``[ say hi ]``) sets the acknowledged marker and closes
it, ``POST /starter/welcome/hide`` (``hide it``) sets the marker and hides the starter and
refreshes the page. A failed save answers 422 with the dialog and a visible error.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.errors import NotFoundError
from budget_planner.services import preferences as preferences_svc, starter as starter_svc
from budget_planner.web.deps import current_user_id, get_db, get_settings_dep, get_today
from budget_planner.web.dialogs import MODAL_ROOT, dialog_response, invalid_dialog_response
from budget_planner.web.errors import not_found_response
from budget_planner.web.htmx import Event, trigger
from budget_planner.web.http_headers import HX_REFRESH, HX_RESWAP, HX_RETARGET
from budget_planner.web.params import parse_date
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
    response = dialog_response(
        request, "fragments/starter/drawer.html", {"page": drawer_page(shown)}
    )
    trigger(response, Event.STARTER_CHANGED)  # the look cleared the unseen flag: refetch the badge
    return response


_WELCOME = "fragments/starter/welcome.html"
_WELCOME_ERROR = "Couldn't save that. Try again."


def _welcome_context(conn: sqlite3.Connection, user_id: int) -> dict[str, object]:
    return {
        "name": preferences_svc.get_starter_name(conn, user_id),
        "ack_url": "/starter/welcome",
        "hide_url": "/starter/welcome/hide",
    }


def _welcome_close(*, refresh: bool) -> Response:
    """Empty ``#modal-root``; ``refresh`` reloads the page (the starter is gone from it)."""
    response = HTMLResponse("")
    response.headers[HX_RETARGET] = MODAL_ROOT
    response.headers[HX_RESWAP] = "innerHTML"
    if refresh:
        response.headers[HX_REFRESH] = "true"
    return response


@router.get("/starter/welcome", response_class=HTMLResponse)
def welcome(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """The Meet Levi dialog, standalone (the walkthrough opens it too); 404 while hidden."""
    if not preferences_svc.get_show_starter(conn, user_id):
        return not_found_response(request, "starter", "welcome")
    return dialog_response(request, _WELCOME, _welcome_context(conn, user_id))


@router.post("/starter/welcome")
def welcome_say_hi(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """``[ say hi ]``: store the acknowledged marker, close the dialog."""
    try:
        preferences_svc.acknowledge_welcome(conn, user_id)
    except preferences_svc.WelcomeSaveError:
        return invalid_dialog_response(
            request, _WELCOME, _welcome_context(conn, user_id), {"welcome": _WELCOME_ERROR}
        )
    return _welcome_close(refresh=False)


@router.post("/starter/welcome/hide")
def welcome_hide(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """``hide it``: store the marker and hide the starter in one transaction, refresh the page."""
    try:
        preferences_svc.hide_starter_from_welcome(conn, user_id)
    except preferences_svc.WelcomeSaveError:
        return invalid_dialog_response(
            request, _WELCOME, _welcome_context(conn, user_id), {"welcome": _WELCOME_ERROR}
        )
    return _welcome_close(refresh=True)
