"""Planned transactions router (T-034)."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Final

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.errors import require_present
from budget_planner.services import (
    accounts as accounts_service,
    guide as guide_svc,
    planned as planned_service,
)
from budget_planner.web import entry_forms, form_responses, ledger_data
from budget_planner.web.deps import current_user_id, get_db, get_settings_dep, get_today
from budget_planner.web.dialogs import removed_response, saved_response
from budget_planner.web.errors import not_found_response
from budget_planner.web.htmx import Event, add_events, refresh_unless_on, toast_payload, trigger
from budget_planner.web.http_headers import (
    HTML_MEDIA_TYPE,
)
from budget_planner.web.paths import LEDGER_PATH, PLANNED_PATH, TABLE_PATH

router = APIRouter(prefix="/planned", tags=["planned"])


_PROMOTE_EVENTS: Final = (
    Event.LEDGER_STALE,
    Event.FORECAST_STALE,
    Event.BALANCE_STALE,
    Event.TODAY_STALE,
    Event.STARTER_CHANGED,
)


# ---------------------------------------------------------------------------
# T-R45 — Batch promote-due (ADR-0056 §6, ADR-0012). Registered BEFORE
# the dynamic `/{planned_id}` paths.
# ---------------------------------------------------------------------------
@router.post("/batch/promote-due", response_class=HTMLResponse)
def planned_batch_promote_due(
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    """Promote every unpromoted planned row with ``operation_date <= today``."""
    try:
        result = planned_service.batch_promote_due(conn, user_id, today)
    except (
        planned_service.AlreadyPromotedError,
        planned_service.CannotPromoteDeletedError,
        planned_service.UnsupportedDirectionError,
        planned_service.ValidationError,
    ) as exc:
        return Response(status_code=422, content=str(exc))
    resp = Response(status_code=204)
    trigger(
        resp,
        *_PROMOTE_EVENTS,
        toast=toast_payload(
            "success",
            f"Promoted {len(result.promoted_txn_ids)} planned row(s)",
            undo_url="/planned/batch/undo",
            undo_payload={
                "promoted_txn_ids": list(result.promoted_txn_ids),
                "promoted_planned_ids": list(result.promoted_planned_ids),
            },
        ),
    )
    return add_events(resp, Event.STARTER_CHANGED)


@router.post("/batch/undo", response_class=HTMLResponse)
async def planned_batch_undo(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Reverse a prior batch planned promote.

    Audited action (ADR-0019 amendment, T-Q228): soft-deletes each promoted
    transaction and clears ``promoted_to_txn_id`` on each planned row that is
    still stamped with one of this batch's transactions.
    """
    form = await request.form()
    try:
        txn_ids = [int(v) for v in str(form.get("promoted_txn_ids", "")).split(",") if v]
        planned_ids = [int(v) for v in str(form.get("promoted_planned_ids", "")).split(",") if v]
    except ValueError:
        return Response(status_code=422, content="invalid id list")

    result = planned_service.undo_batch(conn, user_id, txn_ids, planned_ids)
    message = "Undone"
    if result.skipped_planned_ids:
        message = f"Undone ({len(result.skipped_planned_ids)} row(s) changed since, left as is)"
    resp = Response(status_code=204)
    trigger(resp, *_PROMOTE_EVENTS, toast=toast_payload("info", message))
    return add_events(resp, Event.STARTER_CHANGED)


@router.get(TABLE_PATH, response_class=HTMLResponse)
def table_fragment(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> HTMLResponse:
    """Legacy fragment alias (T-064).

    Delegates to the unified ledger fragment with ``view=upcoming`` (Planned became Upcoming).
    """
    return ledger_data.render_table_for(
        request, conn, user_id, settings=settings, view="upcoming", today=today
    )


@router.post("")
def create_planned(
    request: Request,
    *,
    operation_date: str = Form(""),
    category_id: str = Form(""),
    category: str = Form(""),
    account_id: str = Form(""),
    amount: str = Form(""),
    description: str = Form(""),
    dest_account_id: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    # The dialog posts the picker's "category" (vendored combobox.js), the old form category_id.
    chosen = entry_forms.category_choice(category_id, category)
    check = entry_forms.check_planned_create(
        conn,
        user_id,
        operation_date=operation_date,
        category_id=chosen,
        account_id=entry_forms.account_choice(account_id),
        amount=amount,
        dest_account_id=dest_account_id,
    )
    if check.errors:
        return form_responses.entry_create_errors(
            request,
            conn,
            user_id,
            tab="planned",
            chosen=chosen,
            errors=check.errors,
            posted=entry_forms.posted_entry(
                chosen,
                account_id,
                amount,
                operation_date=operation_date,
                description=description,
                dest_account_id=dest_account_id,
            ),
        )
    created = entry_forms.save_planned(conn, user_id, check, description)
    guide_svc.refresh(conn, user_id, clock.utc_now())  # a first planned entry may tick guide step 8
    title = description.strip() or require_present(check.category, "validated category").name
    return add_events(
        form_responses.created_planned_response(request, conn, user_id, created, title),
        Event.STARTER_CHANGED,
    )


@router.get("/{planned_id:int}/edit", response_class=HTMLResponse)
def edit_form(
    planned_id: int,
    request: Request,
    hero: str = "",
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """The edit-planned dialog (T-UR10); ``hero=1`` renders it from the form for the hero swap."""
    pl = planned_service.find_by_id(conn, user_id, planned_id)
    if pl is None:
        return not_found_response(request, "planned", planned_id)
    if hero:
        return form_responses.edit_planned_dialog(
            request,
            conn,
            user_id,
            pl,
            posted=dict(request.query_params),
            hero_only=True,
        )
    return form_responses.edit_planned_dialog(request, conn, user_id, pl)


@router.post("/{planned_id:int}")
def update_planned(
    planned_id: int,
    request: Request,
    *,
    operation_date: str = Form(""),
    category_id: str = Form(""),
    category: str = Form(""),
    account_id: str = Form(""),
    amount: str = Form(""),
    description: str = Form(""),
    dest_account_id: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    pl = planned_service.find_by_id(conn, user_id, planned_id)
    if pl is None:
        return not_found_response(request, "planned", planned_id)
    chosen = entry_forms.category_choice(category_id, category)
    account = entry_forms.account_choice(account_id)
    check = entry_forms.check_planned_update(
        conn,
        user_id,
        existing_dest_id=pl.dest_account_id,
        operation_date=operation_date,
        category_id=chosen,
        account_id=account,
        amount=amount,
        dest_account_id=dest_account_id,
    )
    if check.errors:
        return form_responses.edit_planned_dialog(
            request,
            conn,
            user_id,
            pl,
            posted=entry_forms.posted_entry(
                chosen,
                account_id,
                amount,
                operation_date=operation_date,
                description=description,
                dest_account_id=dest_account_id,
            ),
            errors=entry_forms.pick_category_error(check.errors, chosen),
        )
    entry_forms.save_planned_update(conn, user_id, planned_id, check, description)
    return form_responses.planned_saved(request)


@router.post("/{planned_id:int}/delete")
def delete_planned(
    planned_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Soft-delete: the row goes, the toast offers undo (``/restore``)."""
    pl = planned_service.find_by_id(conn, user_id, planned_id)
    if pl is None:
        return not_found_response(request, "planned", planned_id)
    planned_service.soft_delete(conn, user_id, planned_id)
    return removed_response(
        request,
        message="Planned entry deleted",
        undo_url=f"{PLANNED_PATH}/{planned_id}/restore",
        events=(Event.FORECAST_STALE, Event.LEDGER_STALE),
    )


@router.post("/{planned_id:int}/restore")
def restore_planned(
    planned_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """T-R70 — undo a soft-delete (ADR-0019)."""
    try:
        planned_service.undelete(conn, user_id, planned_id)
    except LookupError:
        return not_found_response(request, "planned", planned_id)
    resp = Response(content="", media_type=HTML_MEDIA_TYPE)
    trigger(
        resp,
        Event.FORECAST_STALE,
        Event.LEDGER_STALE,
        toast=toast_payload("success", "Planned entry restored"),
    )
    return resp


@router.get("/{planned_id:int}/promote", response_class=HTMLResponse)
def promote_form(
    planned_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    pl = planned_service.find_by_id(conn, user_id, planned_id)
    if pl is None:
        return not_found_response(request, "planned", planned_id)
    acc = accounts_service.find_by_id(conn, user_id, pl.account_id)
    return form_responses.promote_planned_dialog(request, conn, user_id, pl, acc)


@router.post("/{planned_id:int}/promote")
def promote_submit(
    planned_id: int,
    request: Request,
    *,
    operation_date: str = Form(""),
    amount: str = Form(""),
    description: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    pl = planned_service.find_by_id(conn, user_id, planned_id)
    if pl is None:
        return not_found_response(request, "planned", planned_id)
    acc = accounts_service.find_by_id(conn, user_id, pl.account_id)
    op_date, minor, errors = entry_forms.check_promote_input(acc, operation_date, amount)
    posted = {"amount": amount, "operation_date": operation_date, "description": description}
    if errors or op_date is None or minor is None:
        return form_responses.promote_planned_dialog(
            request, conn, user_id, pl, acc, posted=posted, errors=errors
        )
    try:
        planned_service.promote_to_actual(
            conn,
            user_id,
            planned_id,
            planned_service.PromotionEdits(
                operation_date=op_date,
                amount_minor=minor,
                description=description or None,
            ),
        )
    except (
        planned_service.AlreadyPromotedError,
        planned_service.CannotPromoteDeletedError,
        planned_service.UnsupportedDirectionError,
        planned_service.ValidationError,
    ) as exc:
        return form_responses.promote_planned_dialog(
            request, conn, user_id, pl, acc, posted=posted, errors={"promotion": str(exc)}
        )
    guide_svc.refresh(conn, user_id, clock.utc_now())  # a promoted plan is a first entry: step 7
    html = saved_response(
        request,
        None,
        {},
        message="Planned entry promoted",
        events=(Event.BALANCE_STALE, Event.FORECAST_STALE, Event.LEDGER_STALE),
    )
    refresh_unless_on(request, html, LEDGER_PATH)
    return add_events(html, Event.STARTER_CHANGED)
