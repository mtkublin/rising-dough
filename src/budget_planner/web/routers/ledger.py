"""Ledger router (T-064, T-Q265).

The ``/ledger`` page + ``/ledger/table`` fragment with a ``view`` query parameter
(actual or upcoming).
Parse, call, render: the data assembly lives in ``web/ledger_data.py``.
See ADR-0023 for the information-architecture decision.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from budget_planner.config import Settings
from budget_planner.services import occurrence_link, upcoming_formula as upcoming_formula_service
from budget_planner.services._promotion import ValidationError
from budget_planner.services.planned import PlannedNotFoundError
from budget_planner.services.recurring import InactiveRecurringError, RecurringNotFoundError
from budget_planner.services.recurring_formula_breakdown import FormulaFx
from budget_planner.web import (
    ledger_data,
    ledger_upcoming_formula_view as upcoming_formula_view,
    upcoming_link_data as link_data,
    upcoming_link_view as link_view,
)
from budget_planner.web.deps import (
    current_user_id,
    get_db,
    get_formula_fx,
    get_settings_dep,
    get_today,
)
from budget_planner.web.dialogs import dialog_response
from budget_planner.web.errors import not_found_response
from budget_planner.web.htmx import Event, toast_payload, trigger
from budget_planner.web.ledger_types import query_view
from budget_planner.web.ledger_upcoming_view import paid_by_url, unlink_url, upcoming_url
from budget_planner.web.params import ParamError, query_date
from budget_planner.web.paths import (
    LEDGER_PATH,
    TABLE_PATH,
    UPCOMING_FORMULA_PATH,
    UPCOMING_PAID_BY_PATH,
    UPCOMING_UNLINK_PATH,
)
from budget_planner.web.rendering import render, render_context

router = APIRouter(prefix=LEDGER_PATH, tags=["ledger"])

PICKER_TEMPLATE = "fragments/dialogs/paid-by-picker.html"
RESULTS_TEMPLATE = "fragments/dialogs/paid-by-results.html"
_LINK_EVENTS = (Event.LEDGER_STALE, Event.FORECAST_STALE, Event.BUDGET_STALE, Event.TODAY_STALE)
_NOT_FOUND = (PlannedNotFoundError, RecurringNotFoundError)


# Old bookmarks: the removed planned and recurring views are Upcoming filtered by type (T-LU22).
_LEGACY_VIEWS = frozenset({"planned", "recurring"})


@router.get("", response_class=HTMLResponse)
def index(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    legacy = request.query_params.get("view")
    if legacy in _LEGACY_VIEWS:
        target = upcoming_url(request.query_params, {"type": legacy})
        return RedirectResponse(target, status_code=303)
    view = query_view(request.query_params.get("view"))
    filters = ledger_data.parse_filters(request)
    ctx = ledger_data.index_context(
        conn,
        user_id,
        settings=settings,
        view=view,
        filters=filters,
        today=today,
        params=request.query_params,
    )
    return render_context(request, "pages/ledger/index.html", ctx)


@router.get(TABLE_PATH, response_class=HTMLResponse)
def table_fragment(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> HTMLResponse:
    view = query_view(request.query_params.get("view"))
    return ledger_data.render_table_for(
        request, conn, user_id, settings=settings, view=view, today=today
    )


@router.get("/recently-deleted", response_class=HTMLResponse)
def recently_deleted(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> HTMLResponse:
    """T-R70 — list soft-deleted transactions, planned, and categories (90-day cutoff).

    ADR-0019 (soft delete + audit); ADR-0022 (archived categories).
    """
    ctx = ledger_data.deleted_context(conn, user_id, settings)
    return render_context(request, "pages/ledger/recently-deleted.html", ctx)


@router.get("/recently-deleted/panel", response_class=HTMLResponse)
def recently_deleted_panel(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> HTMLResponse:
    """The deleted panel alone: it refetches itself after a restore (rows, counts, empty states)."""
    ctx = ledger_data.deleted_context(conn, user_id, settings)
    return render_context(request, "fragments/ledger/deleted-panel.html", ctx)


@router.get(f"{UPCOMING_FORMULA_PATH}/{{rule_id}}", response_class=HTMLResponse)
def upcoming_formula(
    request: Request,
    rule_id: int,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    fx: FormulaFx = Depends(get_formula_fx),
) -> HTMLResponse:
    """The derivation of a formula row for the month of ``occurrence_date`` (F3.12, T-LU18)."""
    day = query_date("occurrence_date", request.query_params.get("occurrence_date"))
    if day is None:
        raise ParamError({"occurrence_date": "occurrence_date is required"})
    derivation = upcoming_formula_service.formula_derivation(conn, user_id, rule_id, day, fx=fx)
    if derivation is None:
        return not_found_response(request, "rule", rule_id)
    return render(
        request,
        "fragments/ledger/upcoming-formula.html",
        detail=upcoming_formula_view.formula_detail(derivation),
    )


@router.get(UPCOMING_PAID_BY_PATH, response_class=HTMLResponse)
def paid_by_picker(
    request: Request,
    *,
    planned_id: int | None = Query(None),
    rule_id: int | None = Query(None),
    occurrence_date: str = Query(""),
    q: str = Query(""),
    txn_id: str = Query(""),
    part: str = Query(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
    fx: FormulaFx = Depends(get_formula_fx),
) -> Response:
    """The picker dialog; ``part=results`` is only the list the search field refreshes."""
    key, day = link_data.parse_occurrence(planned_id, rule_id, occurrence_date)
    shown = link_data.find_occurrence(conn, user_id, key, day=day, fx=fx, today=today)
    if shown is None:
        return not_found_response(request, *link_data.entity_of(planned_id, rule_id))
    picker = link_data.picker_view(
        conn, user_id, key, shown, search=q.strip(), today=today, picked=txn_id
    )
    status = 422 if picker.error else 200
    if part == "results":
        return render(request, RESULTS_TEMPLATE, status_code=status, picker=picker)
    return dialog_response(request, PICKER_TEMPLATE, {"picker": picker}, status_code=status)


@router.post(UPCOMING_PAID_BY_PATH)
def link_occurrence(
    request: Request,
    *,
    planned_id: int | None = Query(None),
    rule_id: int | None = Query(None),
    occurrence_date: str = Query(""),
    txn_id: str = Form(""),
    q: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
    fx: FormulaFx = Depends(get_formula_fx),
) -> Response:
    """Pay the occurrence by the picked transaction; a refused one re-opens the list with why."""
    key, day = link_data.parse_occurrence(planned_id, rule_id, occurrence_date)
    shown = link_data.find_occurrence(conn, user_id, key, day=day, fx=fx, today=today)
    if shown is None:
        return not_found_response(request, *link_data.entity_of(planned_id, rule_id))
    failure = link_view.PICK_ONE
    if txn_id.isdecimal():
        try:
            txn = occurrence_link.link(conn, user_id, key, int(txn_id))
        except _NOT_FOUND:
            return not_found_response(request, *link_data.entity_of(planned_id, rule_id))
        except occurrence_link.TransactionNotFoundError:
            failure = link_view.TRANSACTION_GONE
        except (InactiveRecurringError, ValidationError):
            failure = link_view.LINK_FAILED
        else:
            response = Response(status_code=200)  # empty: the swap closes the dialog
            trigger(
                response,
                *_LINK_EVENTS,
                toast=toast_payload(
                    "success",
                    link_data.link_message(conn, user_id, shown, txn),
                    undo_url=unlink_url(shown),
                ),
            )
            return response
    picker = link_data.picker_view(
        conn, user_id, key, shown, search=q.strip(), today=today, error=failure, picked=txn_id
    )
    return dialog_response(request, PICKER_TEMPLATE, {"picker": picker}, status_code=422)


@router.post(UPCOMING_UNLINK_PATH)
def unlink_occurrence(
    request: Request,
    *,
    planned_id: int | None = Query(None),
    rule_id: int | None = Query(None),
    occurrence_date: str = Query(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
    fx: FormulaFx = Depends(get_formula_fx),
) -> Response:
    """Return a row paid by a link to pending; the toast offers to link it again."""
    key, day = link_data.parse_occurrence(planned_id, rule_id, occurrence_date)
    shown = link_data.find_occurrence(conn, user_id, key, day=day, fx=fx, today=today)
    if shown is None:
        return not_found_response(request, *link_data.entity_of(planned_id, rule_id))
    try:
        txn = occurrence_link.unlink(conn, user_id, key)
    except _NOT_FOUND:
        return not_found_response(request, *link_data.entity_of(planned_id, rule_id))
    except (InactiveRecurringError, ValidationError) as exc:
        failure = str(exc) or "rule is inactive"
    else:
        failure = ""
    if failure:
        raise ParamError({"occurrence_date": failure})
    response = Response(status_code=204)
    trigger(
        response,
        *_LINK_EVENTS,
        toast=toast_payload(
            "success",
            link_view.unlink_message(shown),
            undo_url=paid_by_url(shown),
            undo_payload={"txn_id": txn.id},
        ),
    )
    return response
