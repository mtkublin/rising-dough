"""The guide card for a page: one builder for the card fragment and the page shell (ADR-0192).

``build_card`` serves the card routes (``guide_flow``) on their request's connection; ``page_card``
serves a full-page render (``rendering``) on a short-lived connection, like the header badge.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, replace
from urllib.parse import parse_qsl, urlencode, urlparse

from fastapi import Request

from budget_planner import clock
from budget_planner.domain.accounts import Account
from budget_planner.domain.guide import GuideState, display_status, scope_steps
from budget_planner.domain.preferences import DEFAULT_STARTER_NAME
from budget_planner.services import (
    accounts as accounts_svc,
    auth as auth_svc,
    guide as guide_svc,
    guide_facts,
    guide_tours,
    preferences as preferences_svc,
    starter as starter_svc,
)
from budget_planner.services.connections import get_connection
from budget_planner.web import guide_copy as copy, guide_entry
from budget_planner.web.guide_view import (
    GuideCard,
    GuideMenu,
    GuideStarter,
    card_view,
    finish_card,
    menu_view,
    overlay_tour_card,
    page_tour_card,
    pins_ready,
    tour_id,
)
from budget_planner.web.http_headers import HX_CURRENT_URL
from budget_planner.web.middleware.auth import CurrentUser

_RUNNING = ("in_progress", "chapter_done")
TOUR_PARAM = "tour"  # `?tour=1`: a one-shot ask to open the page tour (what's new `show me`)
GUIDE_FOCUS_HEADER = "X-Guide-Focus"  # sent by the HX-Location of a resume: land on the card


def _current_path(request: Request) -> str:
    """The page the card sits on (path and query), from ``HX-Current-URL``."""
    parsed = urlparse(request.headers.get(HX_CURRENT_URL, ""))
    return f"{parsed.path}?{parsed.query}" if parsed.query else parsed.path


def on_step_page(request: Request, route: str) -> bool:
    """Whether the HTMX request came from the page `route` (path and query)."""
    return _current_path(request) == route


@dataclass(frozen=True)
class ResumePill:
    """The paused run's pill: a step badge and ``guide · 4 of 12 · resume``; activating it
    resumes on the same step."""

    number: int
    label: str
    aria_label: str


def pill_view(state: GuideState) -> ResumePill | None:
    """The pill of a paused run, `None` for any other state."""
    if state.status != "paused" or state.current_step is None:
        return None
    keys = [s.key for s in scope_steps(state.scope)]
    if state.current_step not in keys:
        return None
    number = keys.index(state.current_step) + 1
    where = f"{number} of {len(keys)}"
    return ResumePill(
        number,
        f"guide \N{MIDDLE DOT} {where} \N{MIDDLE DOT} resume",
        f"Resume the guide, step {where}",
    )


def build_pill(conn: sqlite3.Connection, user_id: int) -> ResumePill | None:
    """The resume pill for the user's stored state."""
    return pill_view(guide_svc.state_for(conn, user_id))


def page_pill(request: Request) -> ResumePill | None:
    """The pill of a full-page render: `None` without a signed-in user or a paused run."""
    user = getattr(request.state, "user", None)
    if not isinstance(user, CurrentUser):
        return None
    conn = get_connection(request.app.state.settings)
    try:
        return build_pill(conn, user.id)
    finally:
        conn.close()


def _starter(conn: sqlite3.Connection, user_id: int) -> GuideStarter:
    return GuideStarter(
        preferences_svc.get_show_starter(conn, user_id),
        preferences_svc.get_starter_name(conn, user_id),
    )


def build_tour_card(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    page: str,
    *,
    is_admin: bool,
    first_visit: bool = False,
) -> GuideCard | None:
    """The page-tour card of `page` (a page URL); reads only, writes no guide state.

    A tour of an admin-only page (users) is never offered to a member (#352).
    """
    parsed = urlparse(page)
    if not page.startswith("/") or page.startswith("//") or parsed.scheme or parsed.netloc:
        return None  # a same-site relative path only: the card's `done` link returns to it
    found = tour_id(parsed.path, dict(parse_qsl(parsed.query)))
    if found is None or (copy.PAGE_TOURS[found].admin_only and not is_admin):
        return None
    settings = request.app.state.settings
    facts = guide_facts.build(
        conn, user_id, clock.today_local(settings), base_currency=settings.base_currency
    )
    return page_tour_card(
        found,
        _starter(conn, user_id),
        page,
        facts,
        settings.base_currency,
        first_visit=first_visit,
    )


def build_overlay_tour_card(
    conn: sqlite3.Connection, user_id: int, overlay: str
) -> GuideCard | None:
    """The tour card of an overlay (#599); reads only, writes no guide state.

    The starter drawer is not offered while the starter is hidden.
    """
    return overlay_tour_card(overlay, _starter(conn, user_id))


def page_menu(request: Request) -> GuideMenu | None:
    """The guide rows of a full-page render, `None` without a signed-in user."""
    user = getattr(request.state, "user", None)
    if not isinstance(user, CurrentUser):
        return None
    conn = get_connection(request.app.state.settings)
    try:
        state = guide_svc.state_for(conn, user.id)
    finally:
        conn.close()
    here = request.url.path
    if tour_id(here, dict(request.query_params)) is None:
        return menu_view(state, None)
    return menu_view(state, f"{here}?{request.url.query}" if request.url.query else here)


def _created_first(accounts: Sequence[Account]) -> str:
    """The name of the earliest created live account (the guide's own), `""` without one."""
    return min(accounts, key=lambda a: (a.created_at, a.id)).name if accounts else ""


def build_card(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    *,
    resumed: bool = False,
    path: str | None = None,
    transient: GuideState | None = None,
) -> GuideCard | None:
    """The card for the user's stored state on the page; `None` when none shows.

    `transient` is a chapter-end result of an action (never stored): its chapter-done card shows."""
    state = transient or guide_svc.state_for(conn, user_id)
    if state.current_step is None or display_status(state) not in _RUNNING:
        return None  # no card: read nothing of the starter
    # the badge read of a full-page render: the snapshot the header badge keeps, never the view
    seen = starter_svc.badge_state(conn, user_id, clock.utc_now(), request.app.state.settings)
    name = preferences_svc.get_starter_name(conn, user_id)
    starter = GuideStarter(
        seen.shown,
        name,
        seen.state.value if seen.shown else "",
        name_set=name != DEFAULT_STARTER_NAME,
    )
    accounts = accounts_svc.list_all(conn, user_id)
    today = clock.today_local(request.app.state.settings)
    anchor = (
        guide_facts.anchor_preview(conn, user_id, today)
        if state.current_step == "anchor"  # step 7 names the windows of the choice (#778)
        else None
    )
    return card_view(
        state,
        guide_facts.build(
            conn,
            user_id,
            today,
            # the Accounts step names the net worth, so it alone reads the rates (#813)
            base_currency=request.app.state.settings.base_currency
            if state.current_step == "accounts_tour"
            else "",
        ),
        _current_path(request) if path is None else path,
        starter,
        existing=_created_first(accounts),
        resumed=resumed,
        anchor=anchor,
        currency=request.app.state.settings.base_currency,
        ticked=guide_svc.recorded_tasks(conn, user_id, state.current_step or ""),
    )


def build_finish_card(request: Request, conn: sqlite3.Connection, user_id: int) -> GuideCard:
    """The summary card after `finish`: what the run set up, from the user's data."""
    accounts = accounts_svc.list_all(conn, user_id)
    shown = preferences_svc.get_show_starter(conn, user_id)
    return finish_card(
        guide_svc.state_for(conn, user_id),
        guide_facts.build(conn, user_id, clock.today_local(request.app.state.settings)),
        GuideStarter(shown, preferences_svc.get_starter_name(conn, user_id)),
        account=_created_first(accounts),
        currency=request.app.state.settings.base_currency,
        has_passkey=bool(auth_svc.list_passkeys(conn, user_id)),
    )


def _tour_ready(request: Request, conn: sqlite3.Connection, user_id: int, page: str) -> bool:
    """The page holds the data its tour points at: its own fact, and half of the points' facts."""
    facts = guide_facts.build(conn, user_id, clock.today_local(request.app.state.settings))
    return guide_tours.page_has_data(page, facts) and pins_ready(copy.PAGE_TOURS[page], facts)


def _asked_tour(
    request: Request, conn: sqlite3.Connection, user: CurrentUser, page: str
) -> GuideCard | None:
    """The page's tour card for `?tour=1`: no first-visit rule, no Settings switch, no pill check.

    An admin-only tour opens nothing for a member. The card's `done` link returns to the page
    without the one-shot query.
    """
    kept = [(k, v) for k, v in request.query_params.multi_items() if k != TOUR_PARAM]
    path = f"{request.url.path}?{urlencode(kept)}" if kept else request.url.path
    opened = build_tour_card(request, conn, user.id, path, is_admin=user.is_admin)
    return replace(opened, seen_tour=page) if opened is not None else None


def page_card(request: Request) -> GuideCard | None:
    """The card of a full-page render, `None` without a signed-in user or a card to show.

    A running guide's step card owns its page, and marks that page's tour seen when it shows the
    page's pins (#784). Otherwise the page's tour opens by itself on the first visit, unless the
    welcome dialog is pending or the Settings switch is off.
    """
    user = getattr(request.state, "user", None)
    if not isinstance(user, CurrentUser):
        return None
    url = request.url
    path = f"{url.path}?{url.query}" if url.query else url.path
    conn = get_connection(request.app.state.settings)
    try:
        # a resume that moved the user here (guide_flow `_location`) asks for the resumed card
        resumed = request.headers.get(GUIDE_FOCUS_HEADER) == "1"
        card = build_card(request, conn, user.id, path=path, resumed=resumed)
        page = tour_id(url.path, dict(request.query_params))
        if page is None:
            return card
        if card is not None:
            return replace(card, seen_tour=page) if card.pins else card
        if request.query_params.get(TOUR_PARAM) == "1":  # what's new `show me` (#714)
            return _asked_tour(request, conn, user, page)
        paused = guide_svc.state_for(conn, user.id).status == "paused"  # its pill owns the page
        if not guide_tours.opens_on_first_visit(
            conn,
            user.id,
            page,
            blocked=paused or guide_entry.welcome_due(conn, user.id),
            ready=lambda: _tour_ready(request, conn, user.id, page),
        ):
            return None
        opened = build_tour_card(
            request, conn, user.id, path, is_admin=user.is_admin, first_visit=True
        )
        return replace(opened, seen_tour=page) if opened is not None else None
    finally:
        conn.close()
