"""Guide route glue: the card fragment and the answer to a card action (ADR-0192).

A card action answers an HTMX request with the card as stored now plus ``HX-Trigger:
guide-changed`` and a plain form post with a 303 to the page of the step the run is on.
"""

from __future__ import annotations

import json
import sqlite3
from http import HTTPStatus
from typing import Final

from fastapi import Request
from fastapi.responses import RedirectResponse, Response

from budget_planner.domain import guide
from budget_planner.services import guide as guide_svc
from budget_planner.web.guide_card import GuideCard
from budget_planner.web.guide_page import (
    GUIDE_FOCUS_HEADER,
    build_card,
    build_finish_card,
    build_pill,
    on_step_page,
)
from budget_planner.web.htmx import Event, trigger
from budget_planner.web.http_headers import HX_LOCATION
from budget_planner.web.rendering import is_hx_request, render

CARD_TEMPLATE: Final = "fragments/guide/card.html"
PILL_TEMPLATE: Final = "fragments/guide/pill.html"
_FALLBACK_URL: Final = "/today"
PREFS_URL: Final = "/settings?tab=prefs"


def card_response(request: Request, conn: sqlite3.Connection, user_id: int) -> Response:
    """``GET /guide/card``: the card, or 204 when no card shows."""
    card = build_card(request, conn, user_id)
    if card is None:
        return Response(status_code=HTTPStatus.NO_CONTENT)
    return render(request, CARD_TEMPLATE, card=card, oob_live=True)


def step_url(state: guide.GuideState) -> str:
    """The page of the step the run is on; Today when there is none."""
    step = next((s for s in guide.STEPS if s.key == state.current_step), None)
    return step.route if step is not None else _FALLBACK_URL


def _card_after(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    state: guide.GuideState | None,
    *,
    resumed: bool,
    finished: bool,
) -> GuideCard | None:
    """The card an action answers with: the finish summary, or the card of the stored state
    (a chapter end is transient, so its state comes from the action)."""
    if finished:
        return build_finish_card(request, conn, user_id)
    transient = state if state is not None and state.chapter_end else None
    return build_card(request, conn, user_id, resumed=resumed, transient=transient)


def _location(route: str, *, resumed: bool) -> Response:
    """The empty answer that takes the card to `route` (``HX-Location``); after a resume the
    request for the page carries the focus header so the card title takes focus."""
    response = Response(status_code=HTTPStatus.OK)
    response.headers[HX_LOCATION] = (
        json.dumps({"path": route, "headers": {GUIDE_FOCUS_HEADER: "1"}}) if resumed else route
    )
    return response


def _card_or_pill(
    request: Request, conn: sqlite3.Connection, user_id: int, card: GuideCard | None
) -> Response:  # a pill answers a pause: it takes focus (never on a plain page load)
    """The card, else a paused run's resume pill, else an empty answer."""
    if card is not None:
        return render(request, CARD_TEMPLATE, card=card, oob_live=True)
    pill = build_pill(conn, user_id)
    if pill is not None:
        return render(request, PILL_TEMPLATE, pill=pill, focus=True)
    return Response(status_code=HTTPStatus.OK)


def action_response(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    state: guide.GuideState | None = None,
    *,
    resumed: bool = False,
    finished: bool = False,
    navigate: bool = False,
) -> Response:
    """The answer to a card action: card plus ``guide-changed`` (HTMX) or 303 to the step page.

    `finished` answers with the finish summary (a run that just ended has no card of its own).
    `navigate` is for an action that moves the run: when the step's page is not the one the
    request came from, the card follows the user there (``HX-Location``) instead of swapping in
    place. A paused run answers with its resume pill, never an empty body (#761).
    """
    if not is_hx_request(request):
        return RedirectResponse(
            step_url(state or guide_svc.state_for(conn, user_id)),
            status_code=HTTPStatus.SEE_OTHER,
        )
    card = _card_after(request, conn, user_id, state, resumed=resumed, finished=finished)
    if navigate and (card is None or card.variant != "chapter_done"):
        # a chapter-done card shows first on the page it ended on; its `continue` link navigates
        route = step_url(state or guide_svc.state_for(conn, user_id))
        if not on_step_page(request, route):
            return _location(route, resumed=resumed)
    response = _card_or_pill(request, conn, user_id, card)
    trigger(response, Event.GUIDE_CHANGED)
    return response


def finish_response(
    request: Request, conn: sqlite3.Connection, user_id: int, state: guide.GuideState
) -> Response:
    """The answer to `finish`: the summary once the run ended, else the card as it is."""
    return action_response(request, conn, user_id, state, finished=state.status == "finished")


def prefs_back(request: Request) -> Response:
    """The answer to a Settings tours control: no body for HTMX (the control updated itself),
    else a 303 back to the preferences tab."""
    if is_hx_request(request):
        return Response(status_code=HTTPStatus.NO_CONTENT)
    return Response(status_code=HTTPStatus.SEE_OTHER, headers={"Location": PREFS_URL})
