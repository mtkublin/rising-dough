"""The guide card for a page: one builder for the card fragment and the page shell (ADR-0192).

``build_card`` serves the card routes (``guide_flow``) on their request's connection; ``page_card``
serves a full-page render (``rendering``) on a short-lived connection, like the header badge.
"""

from __future__ import annotations

import sqlite3
from urllib.parse import urlparse

from fastapi import Request

from budget_planner import clock
from budget_planner.domain.guide import display_status
from budget_planner.services import (
    accounts as accounts_svc,
    guide as guide_svc,
    guide_facts,
    preferences as preferences_svc,
    starter as starter_svc,
)
from budget_planner.services.connections import get_connection
from budget_planner.web.guide_view import GuideCard, GuideStarter, card_view
from budget_planner.web.http_headers import HX_CURRENT_URL
from budget_planner.web.middleware.auth import CurrentUser

_RUNNING = ("in_progress", "chapter_done")


def _current_path(request: Request) -> str:
    """The page the card sits on (path and query), from ``HX-Current-URL``."""
    parsed = urlparse(request.headers.get(HX_CURRENT_URL, ""))
    return f"{parsed.path}?{parsed.query}" if parsed.query else parsed.path


def build_card(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    *,
    resumed: bool = False,
    path: str | None = None,
) -> GuideCard | None:
    """The card for the user's stored state on the page; `None` when none shows."""
    state = guide_svc.state_for(conn, user_id)
    if state.current_step is None or display_status(state) not in _RUNNING:
        return None  # no card: read nothing of the starter
    # the badge read of a full-page render: the snapshot the header badge keeps, never the view
    seen = starter_svc.badge_state(conn, user_id, clock.utc_now(), request.app.state.settings)
    starter = GuideStarter(
        seen.shown,
        preferences_svc.get_starter_name(conn, user_id),
        seen.state.value if seen.shown else "",
    )
    accounts = accounts_svc.list_all(conn, user_id)
    period = (
        guide_facts.anchor_period(conn, user_id, clock.today_local(request.app.state.settings))
        if state.current_step == "salary"
        else None
    )
    return card_view(
        state,
        guide_facts.build(conn, user_id),
        _current_path(request) if path is None else path,
        starter,
        existing=accounts[0].name if accounts else "",
        resumed=resumed,
        period=period,
    )


def page_card(request: Request) -> GuideCard | None:
    """The card of a full-page render, `None` without a signed-in user or a running guide."""
    user = getattr(request.state, "user", None)
    if not isinstance(user, CurrentUser):
        return None
    url = request.url
    path = f"{url.path}?{url.query}" if url.query else url.path
    conn = get_connection(request.app.state.settings)
    try:
        return build_card(request, conn, user.id, path=path)
    finally:
        conn.close()
