"""Guide route glue: the card fragment and the answer to a card action (ADR-0192).

A card action answers an HTMX request with the card as stored now plus ``HX-Trigger:
guide-changed`` and a plain form post with a 303 to the page of the step the run is on.
"""

from __future__ import annotations

import sqlite3
from http import HTTPStatus
from typing import Final

from fastapi import Request
from fastapi.responses import RedirectResponse, Response

from budget_planner.domain import guide
from budget_planner.services import guide as guide_svc
from budget_planner.web.guide_page import build_card, build_finish_card
from budget_planner.web.htmx import Event, trigger
from budget_planner.web.rendering import is_hx_request, render

CARD_TEMPLATE: Final = "fragments/guide/card.html"
_FALLBACK_URL: Final = "/today"


def card_response(request: Request, conn: sqlite3.Connection, user_id: int) -> Response:
    """``GET /guide/card``: the card, or 204 when no card shows."""
    card = build_card(request, conn, user_id)
    if card is None:
        return Response(status_code=HTTPStatus.NO_CONTENT)
    return render(request, CARD_TEMPLATE, card=card)


def step_url(state: guide.GuideState) -> str:
    """The page of the step the run is on; Today when there is none."""
    step = next((s for s in guide.STEPS if s.key == state.current_step), None)
    return step.route if step is not None else _FALLBACK_URL


def action_response(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    state: guide.GuideState | None = None,
    *,
    resumed: bool = False,
    finished: bool = False,
) -> Response:
    """The answer to a card action: card plus ``guide-changed`` (HTMX) or 303 to the step page.

    `finished` answers with the finish summary (a run that just ended has no card of its own).
    """
    if not is_hx_request(request):
        return RedirectResponse(
            step_url(state or guide_svc.state_for(conn, user_id)),
            status_code=HTTPStatus.SEE_OTHER,
        )
    card = (
        build_finish_card(request, conn, user_id)
        if finished
        else build_card(request, conn, user_id, resumed=resumed)
    )
    response = (
        render(request, CARD_TEMPLATE, card=card)
        if card is not None
        else Response(status_code=HTTPStatus.OK)
    )
    trigger(response, Event.GUIDE_CHANGED)
    return response


def finish_response(
    request: Request, conn: sqlite3.Connection, user_id: int, state: guide.GuideState
) -> Response:
    """The answer to `finish`: the summary once the run ended, else the card as it is."""
    return action_response(request, conn, user_id, state, finished=state.status == "finished")
