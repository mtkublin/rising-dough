"""Guide routes: the card actions and the card fragment (ADR-0143, ADR-0192).

Every action is one service call; the answer is the card fragment with ``HX-Trigger:
guide-changed`` for HTMX and a 303 to the step's page otherwise. ``GET /guide/card`` answers
204 while no card shows.
"""

from __future__ import annotations

import sqlite3
from http import HTTPStatus
from typing import Final, Literal

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.services import (
    guide as guide_svc,
    guide_tours,
    preferences as preferences_svc,
    starter as starter_svc,
)
from budget_planner.web import (
    guide_copy,
    guide_copy_overlay as overlay_copy,
    guide_entry,
    guide_view,
)
from budget_planner.web.auth_cookies import DEFAULT_LANDING
from budget_planner.web.deps import current_user_id, get_db, get_settings_dep
from budget_planner.web.dialogs import dialog_response, invalid_dialog_response
from budget_planner.web.guide_flow import (
    CARD_TEMPLATE,
    action_response,
    card_response,
    finish_response,
    prefs_back,
    step_url,
)
from budget_planner.web.guide_page import build_overlay_tour_card, build_tour_card
from budget_planner.web.htmx import toast_payload, trigger
from budget_planner.web.http_headers import HX_REDIRECT, HX_REFRESH
from budget_planner.web.params import parse_int, query_int
from budget_planner.web.rendering import is_hx_request, render

router = APIRouter(tags=["guide"])

_WELCOME = "fragments/guide/welcome.html"
_STOP_CONFIRM = "fragments/guide/stop-confirm.html"
_TOURS_ROW = "fragments/guide/tours-seen-row.html"
_PREFS = "/settings?tab=prefs"

_CHAPTERS: Final = (1, 2, 3, 4, 5, 6)


@router.get("/guide/card")
def card(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    return card_response(request, conn, user_id)


@router.get("/guide/tour")
def page_tour(
    request: Request,
    page: str = "",
    overlay: str = "",
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """The tour card of one page (#342) or, with `overlay`, of an overlay open on `page` (#599).

    Reads only, `guide_state` is never written.
    """
    user = getattr(request.state, "user", None)
    if overlay:
        card = build_overlay_tour_card(conn, user_id, overlay)
    else:
        admin = bool(getattr(user, "is_admin", False))
        card = build_tour_card(request, conn, user_id, page, is_admin=admin)
    if card is None:
        return Response(status_code=HTTPStatus.NOT_FOUND)
    return render(request, CARD_TEMPLATE, card=card, oob_live=True)


@router.post("/guide/tour/seen")
def tour_seen(
    request: Request,
    overlay: str = "",
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """`got it` on an overlay tour: remember it for this user (#599); the card closes."""
    if overlay not in overlay_copy.OVERLAY_TOURS:
        return Response(status_code=HTTPStatus.NOT_FOUND)
    guide_svc.mark_tour_seen(conn, user_id, overlay)
    return action_response(request, conn, user_id)


@router.post("/guide/tours/auto")
def tours_auto(
    request: Request,
    tours: Literal["on", "off"] = Form(...),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """The Settings switch `page tours on first visit` (#784)."""
    preferences_svc.set_tours_auto(conn, user_id, on=tours == "on")
    return prefs_back(request)


@router.post("/guide/tours/seen")
def tours_seen(
    page: str = "",
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """A first-visit tour (or a step showing a page's pins) loaded: that page's tour is seen.

    The page render is a read; this post is the write (one seen row and its audit row). Without
    JS the post never comes, so the tour may open again on the next visit.
    """
    if page not in guide_copy.PAGE_TOURS:
        return Response(status_code=HTTPStatus.NOT_FOUND)
    guide_tours.mark_seen(conn, user_id, page)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.post("/guide/tours/off")
def tours_off(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """`don't open tours by themselves` on a first-visit tour card: the switch goes off and the
    card closes (an empty answer to its `outerHTML` swap)."""
    preferences_svc.set_tours_auto(conn, user_id, on=False)
    if is_hx_request(request):
        response = Response(status_code=HTTPStatus.OK)
        trigger(response, toast=toast_payload("info", guide_copy.TOURS_OFF_FLASH))
        return response
    return Response(status_code=HTTPStatus.SEE_OTHER, headers={"Location": _PREFS})


@router.post("/guide/tours/reset")
def tours_reset(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """`reset tours`: forget the caller's seen tours; HTMX gets the counter row and done line."""
    guide_tours.reset(conn, user_id)
    if not is_hx_request(request):
        return Response(status_code=HTTPStatus.SEE_OTHER, headers={"Location": _PREFS})
    progress = guide_svc.progress(conn, user_id)
    return render(
        request,
        _TOURS_ROW,
        guide=guide_view.preferences_view(progress),
        reset_done=True,
    )


@router.post("/guide/start")
def start(
    request: Request,
    scope: str = Form("all"),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    now = clock.utc_now()
    chapter = None if scope == "all" else query_int("scope", scope, choices=_CHAPTERS)
    if chapter is None:  # the whole guide again is "start over" (UG, settings preferences)
        state = guide_svc.start_over(conn, user_id, now)
        return action_response(request, conn, user_id, state, navigate=True)
    state = guide_svc.start(conn, user_id, now, scope=chapter)
    return action_response(request, conn, user_id, state, navigate=True)


@router.post("/guide/next")
def next_step(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    state = guide_svc.next_step(conn, user_id, clock.utc_now())
    return action_response(request, conn, user_id, state, navigate=True)


@router.post("/guide/back")
def back(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    state = guide_svc.back(conn, user_id, clock.utc_now())
    return action_response(request, conn, user_id, state, navigate=True)


@router.post("/guide/skip")
def skip(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    state = guide_svc.skip(conn, user_id, clock.utc_now())
    return action_response(request, conn, user_id, state, navigate=True)


@router.post("/guide/pause")
def pause(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    state = guide_svc.pause(conn, user_id, clock.utc_now())
    return action_response(request, conn, user_id, state)


@router.post("/guide/resume")
def resume(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    state = guide_svc.resume(conn, user_id, clock.utc_now())
    return action_response(request, conn, user_id, state, resumed=True, navigate=True)


@router.post("/guide/stop")
def stop(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    state = guide_svc.stop(conn, user_id, clock.utc_now())
    if is_hx_request(request):  # the stop confirm's htmx post: leave the dialog for Today
        response = Response(status_code=HTTPStatus.OK)
        response.headers[HX_REDIRECT] = DEFAULT_LANDING
        return response
    return action_response(request, conn, user_id, state)


@router.post("/guide/finish")
def finish(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    state = guide_svc.finish(conn, user_id, clock.utc_now())
    return finish_response(request, conn, user_id, state)


@router.get("/guide/welcome")
def welcome_dialog(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """The one welcome dialog; 204 once the guide welcome or the starter marker is set."""
    if not guide_entry.welcome_due(conn, user_id):
        return Response(status_code=HTTPStatus.NO_CONTENT)
    return dialog_response(request, _WELCOME, guide_entry.welcome_context(conn, user_id))


@router.post("/guide/welcome")
def welcome(
    request: Request,
    choice: Literal["start", "later", "hide"] = Form(...),
    starter_name: str = Form(""),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    settings: Settings = Depends(get_settings_dep),
) -> Response:
    """The one welcome's answer (#781).

    ``start`` and ``later`` each store `welcome_seen_at` and `starter_welcomed` in one transaction
    (the dialog's close is posted as ``later``); ``start`` also begins the whole guide. An optional
    starter name is saved first. ``hide`` hides the starter and shows the dialog again without it.
    """
    now = clock.utc_now()
    typed = starter_name.strip()
    if choice != "hide" and typed and preferences_svc.get_show_starter(conn, user_id):
        try:
            preferences_svc.set_starter_preferences(conn, user_id, show=True, name=typed)
        except preferences_svc.InvalidStarterNameError:
            if not is_hx_request(request):  # no JS: never a bare fragment, back to Today
                return Response(
                    status_code=HTTPStatus.SEE_OTHER, headers={"Location": DEFAULT_LANDING}
                )
            return invalid_dialog_response(
                request,
                _WELCOME,
                {**guide_entry.welcome_context(conn, user_id), "typed_name": typed},
                {"starter_name": guide_entry.NAME_ERROR},
            )
    if choice != "hide":  # answering the welcome launches the starter, as Meet Levi's say hi did
        starter_svc.badge(conn, user_id, now, settings)
    if choice == "start":
        guide_svc.mark_welcome_seen(conn, user_id, now)
        state = guide_svc.start(conn, user_id, now)
        return action_response(request, conn, user_id, state, navigate=True)
    if choice == "hide":
        current = preferences_svc.get_starter_name(conn, user_id)
        preferences_svc.set_starter_preferences(conn, user_id, show=False, name=current)
    else:
        guide_svc.defer_welcome(conn, user_id, now)
    if is_hx_request(request):  # Today refreshes: the `later` notice, or the plain welcome again
        response = Response(status_code=HTTPStatus.OK)
        response.headers[HX_REFRESH] = "true"
        return response
    return Response(status_code=HTTPStatus.SEE_OTHER, headers={"Location": DEFAULT_LANDING})


@router.post("/guide/dismiss")
def dismiss(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """`not now` on the `later` notice: the offer is dismissed."""
    state = guide_svc.dismiss_offer(conn, user_id)
    return action_response(request, conn, user_id, state)


@router.get("/guide/stop-confirm", dependencies=[Depends(current_user_id)])
def stop_confirm(request: Request) -> Response:
    """The stop confirmation dialog (`stop` on the paused notice); `/guide/stop` confirms."""
    return dialog_response(request, _STOP_CONFIRM, guide_entry.stop_confirm_context())


@router.post("/guide/task")
def task(
    request: Request,
    step: str = Form(...),
    task: str = Form(...),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Record a sub-task tick (record-only; the theme tick of step 1)."""
    guide_svc.record_task(conn, user_id, step, task)
    return action_response(request, conn, user_id)


@router.post("/guide/reoffer")
def reoffer(
    request: Request,
    choice: Literal["take", "not_now"] = Form(...),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """UG7: ``take`` runs the steps changed since the user's version, ``not_now`` stops offering."""
    if choice == "take":
        state = guide_svc.start_changed(conn, user_id, clock.utc_now())
        if is_hx_request(request):  # the notice's htmx post: go to the first changed step
            response = Response(status_code=HTTPStatus.OK)
            response.headers[HX_REDIRECT] = step_url(state)
            return response
        return action_response(request, conn, user_id, state)
    guide_svc.dismiss_reoffer(conn, user_id)
    return action_response(request, conn, user_id)


@router.post("/guide/anchor")
def anchor(
    request: Request,
    category_id: str = Form(""),
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """UG3: pin the salary category as the income anchor, then move on like `anchor-skip`."""
    preferences_svc.set_income_anchor_category_id(conn, user_id, parse_int(category_id))
    state = guide_svc.next_step(conn, user_id, clock.utc_now())
    return action_response(request, conn, user_id, state, navigate=True)


@router.post("/guide/anchor-skip")
def anchor_skip(
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """UG3 "not now": move past the offer to the next step."""
    state = guide_svc.next_step(conn, user_id, clock.utc_now())
    return action_response(request, conn, user_id, state, navigate=True)
