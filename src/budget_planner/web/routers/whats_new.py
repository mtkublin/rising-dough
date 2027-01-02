"""What's new routes (ADR-0191 §3, ADR-0106 §1): the notes dialog, dismiss and ``show me``.

``GET /whats-new`` lists the pending releases (tagged new) and the earlier ones and marks the
pending versions seen: an HTMX request gets the dialog for ``#modal-root``, a plain request the
same notes as a full page (the banner link without JS). ``POST /whats-new/seen`` is the banner's
close and the dialog's ``got it`` (HTMX 200 empty, else 303 back). ``POST /whats-new/tour`` marks
seen and hands over to the tour's page with ``tour=1``. A version that is not a release: 404.
"""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.services import whats_new as whats_new_service
from budget_planner.web import whats_new_view
from budget_planner.web.deps import current_user, get_db, get_settings_dep
from budget_planner.web.dialogs import dialog_response
from budget_planner.web.errors import not_found_response
from budget_planner.web.http_headers import HX_REDIRECT
from budget_planner.web.middleware.auth import CurrentUser
from budget_planner.web.rendering import is_hx_request, render

router = APIRouter(tags=["whats-new"])

_DIALOG = "fragments/dialogs/whats-new.html"
_PAGE = "pages/whats-new/index.html"


@router.get("/whats-new", response_class=HTMLResponse)
def whats_new(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user: CurrentUser = Depends(current_user),
    settings: Settings = Depends(get_settings_dep),
) -> Response:
    """The release notes: pending ones tagged new, then earlier ones; marks them seen."""
    if not whats_new_view.is_release_version(settings.app_version):
        return not_found_response(request, "page", "whats-new")
    now = clock.utc_now()
    result = whats_new_service.recent_for(
        conn,
        user.id,
        whats_new_view.release_notes(request),
        settings.app_version,
        whats_new_view.catalogue(),
        is_admin=user.is_admin,
        now=now,
    )
    whats_new_service.mark_seen(conn, user.id, settings.app_version, now)
    page = whats_new_view.dialog_page(settings.app_version, result)
    if is_hx_request(request):
        return dialog_response(request, _DIALOG, {"page": page})
    return render(request, _PAGE, page=page, full_page=True)


@router.post("/whats-new/seen")
def seen(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user: CurrentUser = Depends(current_user),
    settings: Settings = Depends(get_settings_dep),
) -> Response:
    """Dismiss: the running version is seen. A failed save is the app's error flash."""
    whats_new_service.mark_seen(conn, user.id, settings.app_version, clock.utc_now())
    if is_hx_request(request):
        return HTMLResponse("")
    return RedirectResponse(whats_new_view.back_path(request), status_code=303)


@router.post("/whats-new/tour")
def tour(
    request: Request,
    tour: str = Form(""),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user: CurrentUser = Depends(current_user),
    settings: Settings = Depends(get_settings_dep),
) -> Response:
    """``show me``: seen first, then the tour's page with ``tour=1``; 404 for a tour not offered."""
    try:
        url = whats_new_service.start_tour(
            conn,
            user.id,
            tour,
            settings.app_version,
            whats_new_view.catalogue(),
            now=clock.utc_now(),
            is_admin=user.is_admin,
        )
    except whats_new_service.TourNotOfferedError:
        return not_found_response(request, "tour", tour)
    target = whats_new_view.tour_url(url)
    if is_hx_request(request):
        response = HTMLResponse("")
        response.headers[HX_REDIRECT] = target
        return response
    return RedirectResponse(target, status_code=303)
