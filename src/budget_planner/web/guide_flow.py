"""Guide route glue: the card fragment and the answer to a card action (ADR-0192).

A card action answers an HTMX request with the card as stored now plus ``HX-Trigger:
guide-changed`` and a plain form post with a 303 to the page of the step the run is on.
"""

from __future__ import annotations

import sqlite3
from http import HTTPStatus
from typing import Final
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import RedirectResponse, Response

from budget_planner.domain import guide
from budget_planner.services import (
    accounts as accounts_svc,
    guide as guide_svc,
    guide_facts,
    preferences as preferences_svc,
)
from budget_planner.web.guide_view import GuideCard, GuideStarter, card_view
from budget_planner.web.htmx import Event, trigger
from budget_planner.web.http_headers import HX_CURRENT_URL
from budget_planner.web.rendering import is_hx_request, render

CARD_TEMPLATE: Final = "fragments/guide/card.html"
_FALLBACK_URL: Final = "/today"


def _current_path(request: Request) -> str:
    """The page the card sits on (path and query), from ``HX-Current-URL``."""
    parsed = urlparse(request.headers.get(HX_CURRENT_URL, ""))
    return f"{parsed.path}?{parsed.query}" if parsed.query else parsed.path


def build_card(
    request: Request, conn: sqlite3.Connection, user_id: int, *, resumed: bool = False
) -> GuideCard | None:
    """The card for the user's stored state on the requesting page; `None` when none shows."""
    state = guide_svc.state_for(conn, user_id)
    starter = GuideStarter(
        preferences_svc.get_show_starter(conn, user_id),
        preferences_svc.get_starter_name(conn, user_id),
    )
    accounts = accounts_svc.list_all(conn, user_id)
    return card_view(
        state,
        guide_facts.build(conn, user_id),
        _current_path(request),
        starter,
        existing=accounts[0].name if accounts else "",
        resumed=resumed,
    )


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
) -> Response:
    """The answer to a card action: card plus ``guide-changed`` (HTMX) or 303 to the step page."""
    if not is_hx_request(request):
        return RedirectResponse(
            step_url(state or guide_svc.state_for(conn, user_id)),
            status_code=HTTPStatus.SEE_OTHER,
        )
    card = build_card(request, conn, user_id, resumed=resumed)
    response = (
        render(request, CARD_TEMPLATE, card=card)
        if card is not None
        else Response(status_code=HTTPStatus.OK)
    )
    trigger(response, Event.GUIDE_CHANGED)
    return response
