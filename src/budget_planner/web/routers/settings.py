"""Settings router: the categories, currency and FX, and preferences pages (T-067, T-UR13).

One full page per ``?tab=`` value on the new shell (ADR-0107); an HTMX request for a page gets the
same page, whose regions select what they refresh. The category forms post to the ``/categories``
endpoints, so there is one copy of the business logic. ``GET /settings/close`` returns an empty
body. Tab contexts come from :mod:`budget_planner.services.settings_drawer` (T-Q267).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from types import MappingProxyType
from typing import get_args

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from budget_planner.config import Settings
from budget_planner.services import (
    guide as guide_svc,
    preferences as preferences_svc,
    settings_drawer,
)
from budget_planner.web import guide_view
from budget_planner.web.deps import current_user_id, get_db, get_settings_dep
from budget_planner.web.dialogs import dialog_response
from budget_planner.web.feedback_views import (
    find_report,
    mine_reports,
    report_detail_view,
    your_reports_view,
)
from budget_planner.web.htmx import Event, toast_payload, trigger
from budget_planner.web.params import query_choice
from budget_planner.web.paths import SETTINGS_PATH
from budget_planner.web.rendering import is_hx_request, render_context
from budget_planner.web.settings_view import settings_page_context, starter_prefs_view

_PAGES: Mapping[str, str] = MappingProxyType(
    {
        "categories": "pages/settings/categories.html",
        "fx": "pages/settings/currency-fx.html",
        "prefs": "pages/settings/preferences.html",
    }
)

STARTER_FORM_TEMPLATE = "fragments/forms/starter-form.html"
STARTER_NAME_ERROR = "Name must be 1\u201324 characters."

router = APIRouter(prefix=SETTINGS_PATH, tags=["settings"])


@router.get("", response_class=HTMLResponse)
def drawer(
    request: Request,
    tab: str | None = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> HTMLResponse:
    """Return the Settings page with the requested tab active."""
    picked = query_choice("tab", tab, get_args(settings_drawer.TabKind))
    raw = settings_drawer.drawer_context(conn, user_id, picked)
    if raw["active_tab"] == "prefs":
        raw["guide"] = guide_view.preferences_view(guide_svc.progress(conn, user_id))
    context = settings_page_context(raw)
    return render_context(request, _PAGES[settings_drawer.coerce_tab(picked)], context)


@router.post("/preferences/starter")
def save_starter_preferences(
    request: Request,
    show_starter: str = Form(""),
    starter_name: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Store "Show the starter" and the starter's name (S1.9).

    A bad name is a 422 with the Starter form re-rendered under its field error; a save answers
    with the clean form (error gone, name row added or removed) and a "Starter saved" toast.
    """
    show = show_starter.strip().lower() in {"on", "true", "1"}
    try:
        preferences_svc.set_starter_preferences(conn, user_id, show=show, name=starter_name)
    except preferences_svc.InvalidStarterNameError:
        stored = preferences_svc.get_starter_name(conn, user_id)
        if not is_hx_request(request):  # no JS (Enter without htmx): the full page, error in place
            context = settings_drawer.drawer_context(conn, user_id, "prefs")
            context.update(
                guide=guide_view.preferences_view(guide_svc.progress(conn, user_id)),
                show_starter=show,
                starter_error=STARTER_NAME_ERROR,
                starter_posted_name=starter_name,
            )
            return render_context(
                request, _PAGES["prefs"], settings_page_context(context), status_code=422
            )
        view = starter_prefs_view(
            {"show_starter": show, "starter_name": stored},
            STARTER_NAME_ERROR,
            posted_name=starter_name,
        )
        return render_context(request, STARTER_FORM_TEMPLATE, {"starter": view}, status_code=422)
    if not is_hx_request(request):
        return RedirectResponse(f"{SETTINGS_PATH}?tab=prefs", status_code=303)
    saved = starter_prefs_view(
        {
            "show_starter": preferences_svc.get_show_starter(conn, user_id),
            "starter_name": preferences_svc.get_starter_name(conn, user_id),
        }
    )
    response = render_context(request, STARTER_FORM_TEMPLATE, {"starter": saved})
    trigger(response, Event.STARTER_CHANGED, toast=toast_payload("success", "Starter saved"))
    return response


@router.get("/close", response_class=HTMLResponse)
def close() -> HTMLResponse:
    """Return an empty fragment so HTMX can swap away the drawer contents."""
    return HTMLResponse("")


@router.get("/feedback", response_class=HTMLResponse)
def feedback_page(
    request: Request,
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> HTMLResponse:
    """Settings, feedback tab: the signed-in user's own reports, newest first (T-FB24a)."""
    mine = mine_reports(request, settings, user_id)
    reports = your_reports_view(mine, settings.display_timezone)
    return render_context(
        request,
        "pages/settings/feedback.html",
        {"nav_current": "settings", "active_tab": "feedback", "reports": reports},
    )


@router.get("/feedback/{issue}", response_class=HTMLResponse)
def report_form(
    request: Request,
    issue: int,
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> HTMLResponse:
    """One of the user's own reports, read-only, in the dialog (T-FB24b); 404 otherwise."""
    row = find_report(mine_reports(request, settings, user_id), issue)
    if row is None:
        raise HTTPException(status_code=404)
    detail = report_detail_view(row, settings.display_timezone)
    return dialog_response(request, "fragments/dialogs/feedback-report.html", {"report": detail})
