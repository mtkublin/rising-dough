"""Today router — Rising Dough v2.

Renders the v2 Today template (hero + Can-I-afford + Net worth + Upcoming)
at the canonical URL ``/today``. ``/`` redirects here (ADR-0077).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.ports import TokenSource
from budget_planner.services import (
    accounts as accounts_service,
    fortune as fortune_service,
    fx as fx_service,
)
from budget_planner.services.recurring_formula import FormulaFx
from budget_planner.services.starter import StarterOverview
from budget_planner.web import entry_forms, form_responses, guide_entry, starter_view, today_data
from budget_planner.web.auth_cookies import DEFAULT_LANDING
from budget_planner.web.auth_deps import rate_limit_now
from budget_planner.web.deps import (
    current_user,
    current_user_id,
    get_db,
    get_formula_fx,
    get_settings_dep,
    get_token_source,
)
from budget_planner.web.feedback_flow import FeedbackForm, file_report_response
from budget_planner.web.guide_view import today_slots
from budget_planner.web.middleware.auth import CurrentUser
from budget_planner.web.params import query_choice
from budget_planner.web.paths import GET_HEAD_METHODS
from budget_planner.web.rendering import render

router = APIRouter(tags=["today"])


@router.api_route("/", methods=list(GET_HEAD_METHODS), include_in_schema=False)
def root_redirect() -> RedirectResponse:
    """ADR-0077: no home page — ``/`` lands on Today."""
    return RedirectResponse(DEFAULT_LANDING, status_code=303)


@router.get("/today", response_class=HTMLResponse)
def today(
    request: Request,
    amount: str = "",
    *,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    fx: FormulaFx = Depends(get_formula_fx),
    overview: StarterOverview | None = Depends(starter_view.request_overview),
) -> HTMLResponse:
    today_d = clock.today_local(settings)
    # The fiscal cycle anchors the landing month: no future-cycle budget before payday (ADR-0064).
    base_ccy, tz = settings.base_currency, settings.display_timezone
    converter = fx_service.converter_for(conn, settings, today_d)
    account_rows, _ = today_data.collect_account_rows(conn, user_id, converter)
    fortune = fortune_service.compute_fortune(conn, user_id, converter, skip_unconvertible=True)
    budget, pace = today_data.budget_and_pace(conn, user_id, today_d, settings)
    afford_state = today_data.afford_state(
        conn, user_id, today_d, amount, base_currency=base_ccy, display_timezone=tz
    )

    window_label, window_days = today_data.window_from(request)
    upcoming = today_data.list_upcoming(conn, user_id, today_d, window_days, fx)
    categories_by_id = today_data.categories_with_archived(conn, user_id)
    accounts_by_id = {a.id: a for a in accounts_service.list_all(conn, user_id)}

    card = starter_view.today_card(overview, conn, user_id, today_d)
    return render(
        request,
        "pages/today/index.html",
        nav_current="today",
        view=today_data.today_view(budget, pace, fortune, len(account_rows), base_ccy),
        goals=today_data.today_goals_view(conn, user_id, today_d, settings),
        starter=card,
        guide_slots=today_slots(card is not None),
        guide_entry=guide_entry.entry_for(conn, user_id),
        starter_view=overview,  # the header badge reuses it: one view per render (D-VIEW)
        control=card.control if card is not None else None,
        dormant=card is not None and card.state == "dormant",
        fed=card is not None and card.fed_today,
        afford=today_data.afford_panel(afford_state, base_ccy, typed=amount),
        upcoming=today_data.today_upcoming(
            upcoming,
            today_d,
            categories_by_id,
            accounts_by_id,
            base_currency=base_ccy,
            window_label=window_label,
        ),
        window_label=window_label,
    )


@router.get("/today/upcoming", response_class=HTMLResponse)
def today_upcoming_fragment(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    fx: FormulaFx = Depends(get_formula_fx),
) -> HTMLResponse:
    """HTMX fragment ``today/upcoming-list``: the list body for the chosen window.

    Swapped in by the range control and after a promote, skip or batch promote
    (``today-stale``).
    """
    today_d = clock.today_local(settings)
    window_label, window_days = today_data.window_from(request)
    upcoming = today_data.list_upcoming(conn, user_id, today_d, window_days, fx)
    categories_by_id = today_data.categories_with_archived(conn, user_id)
    accounts_by_id = {a.id: a for a in accounts_service.list_all(conn, user_id)}
    return render(
        request,
        "fragments/today/upcoming-list.html",
        upcoming=today_data.today_upcoming(
            upcoming,
            today_d,
            categories_by_id,
            accounts_by_id,
            base_currency=settings.base_currency,
            window_label=window_label,
        ),
        window_label=window_label,
    )


@router.get("/today/afford", response_class=HTMLResponse)
def afford(
    request: Request,
    amount: str = "",
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> Response:
    """ADR-0056 §3: HTMX preview for the Can-I-afford input.

    Returns the ``today/afford-result`` fragment with the recomputed per-day figure
    and delta (or the over line). Pure read; no DB write. An invalid amount is a 422 whose
    body is the same output with the message, plus the field out of band with the typed text.
    """
    state = today_data.afford_state(
        conn,
        user_id,
        clock.today_local(settings),
        amount,
        base_currency=settings.base_currency,
        display_timezone=settings.display_timezone,
    )
    return render(
        request,
        "fragments/today/afford-result.html",
        200 if state.result is not None else 422,
        afford=today_data.afford_panel(state, settings.base_currency, typed=amount, answering=True),
        base_ccy=settings.base_currency,
        oob=state.result is None,
    )


@router.get("/add", response_class=HTMLResponse)
def add_entry_overlay(
    request: Request,
    *,
    when: str = "happened",
    hero: str = "",
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    fx: FormulaFx = Depends(get_formula_fx),
) -> Response:
    """The new-entry dialog (happened / planned / repeats tab, T-UR07b).

    ``hero=1`` re-renders the dialog from the form's values for the hero refresh (account, category,
    amount source); the caller swaps only ``.rd-dialog__hero``.
    """
    tab = query_choice("when", when, entry_forms.ENTRY_TABS) or "happened"
    if hero:
        return form_responses.new_entry_hero(request, conn, user_id, tab=tab, fx=fx)
    return form_responses.open_new_entry(request, conn, user_id, tab=tab)


@router.post("/feedback")
def submit_feedback(
    request: Request,
    *,
    form: Annotated[FeedbackForm, Form()],
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    user: Annotated[CurrentUser, Depends(current_user)],
    tokens: Annotated[TokenSource, Depends(get_token_source)],
    now: Annotated[datetime, Depends(rate_limit_now)],
) -> JSONResponse:
    """File a feedback report (T-FB19, ADR-0182): JSON 201, 413, 422, 429 or 503.

    A plain ``def`` so FastAPI runs it in the threadpool: decoding, sanitizing and masking a
    2 MB snapshot is seconds of CPU and must never block the event loop.
    """
    return file_report_response(
        conn,
        request.app.state.feedback_sink,
        request.app.state.feedback_cache,
        tokens=tokens,
        settings=settings,
        form=form,
        user_id=user.id,
        now=now,
    )
