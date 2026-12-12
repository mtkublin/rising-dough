"""The allocation edit dialog (T-GS28, G1.3): context, live line and save.

Handoff ``goal-allocation-edit``: the event and the account are fixed, amount and date change.
The limit is the account's free balance with the row counted back (allocate row) or what the goal
holds with the row counted back (release row); an amount above it is a 422 with the
account-currency message of the service and the quick fix.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import Response

from budget_planner.config import Settings
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goals import GoalAllocation
from budget_planner.domain.money import format_figure, format_major
from budget_planner.services import (
    accounts as accounts_service,
    goal_allocations as allocations_service,
    goal_views,
)
from budget_planner.web import goal_allocation_view as view
from budget_planner.web.dialogs import dialog_response
from budget_planner.web.goal_forms import ParsedAllocation, parse_edit_form, submit_allocation
from budget_planner.web.params import parse_date
from budget_planner.web.paths import ALLOCATIONS_PATH, EDIT_PATH
from budget_planner.web.rendering import render_context

ALLOCATION_EDIT = "fragments/dialogs/goal-allocation-edit.html"
_DOT = "\N{MIDDLE DOT}"


def edit_url(allocation_id: int) -> str:
    """Route of the edit dialog (and of its save and live line)."""
    return f"{ALLOCATIONS_PATH}/{allocation_id}{EDIT_PATH}"


def _quick_fix(
    row: GoalAllocation, ccy: str, limit: int, parsed: ParsedAllocation | None
) -> view.QuickFix | None:
    if parsed is None or parsed.amount <= limit or limit <= 0:
        return None
    text = format_major(limit, ccy, grouped=True)
    why = "all that is free" if row.amount > 0 else "all it holds"
    query = urlencode({"use": text, "op_date": parsed.values.get("op_date", "")})
    return view.QuickFix(f"use {text} {_DOT} {why}", f"{edit_url(row.id)}?{query}")


def _dialog_context(
    conn: sqlite3.Connection,
    user_id: int,
    row: GoalAllocation,
    values: dict[str, str],
    *,
    today: date,
    settings: Settings,
    parsed: ParsedAllocation | None = None,
) -> dict[str, object]:
    detail = goal_views.goal_detail(conn, user_id, row.goal_id, today, settings)
    account = accounts_service.find_by_id(conn, user_id, row.account_id)
    if detail is None or account is None:
        raise NotFoundError("goal_allocation", row.id)
    limit = allocations_service.edit_limit(conn, user_id, row)
    allocate = row.amount > 0
    noun = "free" if allocate else "held"
    return {
        "detail": detail,
        "goal_id": row.goal_id,
        "allocation": row,
        "account": account,
        "limit": limit,
        "title": f"edit allocation {_DOT} {detail.view.goal.name}",
        "action": edit_url(row.id),
        "preview_url": edit_url(row.id),
        "event_label": "+ allocate" if allocate else "\N{MINUS SIGN} release",
        "account_label": "from account" if allocate else "back to account",
        "account_aside": f"{format_figure(limit, account.currency)} {noun} with this row",
        "unit": account.currency,
        "quick": _quick_fix(row, account.currency, limit, parsed),
        "values": values,
        "errors": {},
        "line": view.edit_preview(
            conn,
            user_id,
            row,
            values.get("amount", ""),
            today=today,
            settings=settings,
            limit=limit,
        ),
    }


def edit_dialog(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    today: date,
    settings: Settings,
    use: str = "",
    op_date: str = "",
) -> Response:
    """Open the dialog (``NotFoundError`` when the row is not the caller's).

    ``use`` and ``op_date`` come from the quick fix: the dialog reopens with the limit filled in.
    """
    row = allocations_service.owned_allocation(conn, user_id, allocation_id)
    account = accounts_service.find_by_id(conn, user_id, row.account_id)
    ccy = account.currency if account else ""
    when = parse_date(op_date.strip()) if op_date.strip() else None
    values = {
        "amount": use.strip() or format_major(abs(row.amount), ccy, grouped=True),
        "op_date": (when or row.op_date).isoformat(),
    }
    context = _dialog_context(conn, user_id, row, values, today=today, settings=settings)
    return dialog_response(request, ALLOCATION_EDIT, context)


def edit_preview_response(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    amount: str,
    today: date,
    settings: Settings,
) -> Response:
    """The live result line of the dialog for a raw amount; empty until it parses."""
    row = allocations_service.owned_allocation(conn, user_id, allocation_id)
    limit = allocations_service.edit_limit(conn, user_id, row)
    line = view.edit_preview(
        conn, user_id, row, amount, today=today, settings=settings, limit=limit
    )
    account = accounts_service.find_by_id(conn, user_id, row.account_id)
    unit = account.currency if account else ""
    return render_context(request, view.ALLOCATION_RESULT, {"line": line, "unit": unit})


def edit_from_allocation_form(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    amount: str,
    op_date: str,
    today: date,
    settings: Settings,
) -> Response:
    """Save an allocation edit, or answer 422 with the dialog and its errors."""
    row = allocations_service.owned_allocation(conn, user_id, allocation_id)
    parsed = parse_edit_form(conn, user_id, row, amount=amount, op_date=op_date, today=today)
    context = _dialog_context(
        conn, user_id, row, parsed.values, today=today, settings=settings, parsed=parsed
    )

    def write() -> str:
        if parsed.op_date is None:
            raise ValidationError(parsed.errors)
        allocations_service.edit_allocation(
            conn,
            user_id,
            row.goal_id,
            allocation_id,
            amount=parsed.amount,
            op_date=parsed.op_date,
            settings=settings,
            today=today,
        )
        return "Allocation saved"

    return submit_allocation(
        request, template=ALLOCATION_EDIT, context=context, parsed=parsed, write=write
    )
