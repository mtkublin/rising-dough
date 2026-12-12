"""Record the budget baseline on default and year-grid budget writes (requirements S1.4).

The first write that changes a category's resolved budget for a fiscal month whose period has
already started stores the pre-change resolved budget once per ``(category, month)``; ``0`` when
the category had none. Resolution goes through ``budget.resolve_budget`` (``pick_tier``). The
recurring and clear paths record the same way (T-GS12b); a recurring change is recorded for the
current fiscal year's month.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from budget_planner.domain.budgets import (
    BudgetDefault,
    BudgetOneOffOverride,
    BudgetRecurringOverride,
    NewBudgetDefault,
    NewBudgetOneOffOverride,
    NewBudgetRecurringOverride,
)
from budget_planner.repositories import budget_baselines as baselines_repo
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import budget as budget_svc, budget_overrides
from budget_planner.services.pay_periods import (
    current_period,
    fiscal_month_for,
    picked_month_window,
    resolve_picker_month,
)


def _period_start(
    conn: sqlite3.Connection, user_id: int, year: int, month: int, today: date
) -> date:
    picked = resolve_picker_month(conn, user_id, today, year_raw=str(year), month_raw=str(month))
    if picked.is_fiscal:
        return current_period(conn, user_id, today).start
    return picked_month_window(conn, user_id, picked).start


def record_baseline_if_needed(
    conn: sqlite3.Connection,
    user_id: int,
    category_id: int,
    *,
    year: int,
    month: int,
    before_minor: int | None,
    today: date,
) -> None:
    """Store ``before_minor`` (0 when ``None``) once, if the month started and the budget changed.

    Call after the budget write, inside its transaction: the resolved value now is compared
    with ``before_minor``. A future month, an unchanged value or an existing baseline store nothing.
    """
    if _period_start(conn, user_id, year, month, today) > today:
        return
    after = budget_svc.resolve_budget(conn, user_id, category_id, year, month)
    if after == before_minor:
        return
    baselines_repo.insert_once(conn, user_id, year, month, category_id, amount=before_minor or 0)


def set_default_recording_baseline(
    conn: sqlite3.Connection, user_id: int, data: NewBudgetDefault, today: date
) -> BudgetDefault:
    """Set a default budget; record the baseline of the current fiscal month in one transaction."""
    year, month = fiscal_month_for(conn, user_id, today)
    with db_transaction(conn):
        before = budget_svc.resolve_budget(conn, user_id, data.category_id, year, month)
        row = budget_overrides.set_default(conn, user_id, data)
        record_baseline_if_needed(
            conn,
            user_id,
            data.category_id,
            year=year,
            month=month,
            before_minor=before,
            today=today,
        )
    return row


def set_year_cell_recording_baseline(
    conn: sqlite3.Connection, user_id: int, data: NewBudgetOneOffOverride, today: date
) -> BudgetOneOffOverride:
    """Set a year-grid cell (one-off); record the baseline of its month in the same transaction."""
    with db_transaction(conn):
        before = budget_svc.resolve_budget(conn, user_id, data.category_id, data.year, data.month)
        row = budget_overrides.set_one_off(conn, user_id, data)
        record_baseline_if_needed(
            conn,
            user_id,
            data.category_id,
            year=data.year,
            month=data.month,
            before_minor=before,
            today=today,
        )
    return row


def set_recurring_recording_baseline(
    conn: sqlite3.Connection, user_id: int, data: NewBudgetRecurringOverride, today: date
) -> BudgetRecurringOverride:
    """Set an every-year override; record the baseline of its month (this fiscal year)."""
    year, _ = fiscal_month_for(conn, user_id, today)
    with db_transaction(conn):
        before = budget_svc.resolve_budget(conn, user_id, data.category_id, year, data.month)
        row = budget_overrides.set_recurring(conn, user_id, data)
        record_baseline_if_needed(
            conn,
            user_id,
            data.category_id,
            year=year,
            month=data.month,
            before_minor=before,
            today=today,
        )
    return row


def clear_recurring_recording_baseline(
    conn: sqlite3.Connection, user_id: int, category_id: int, month: int, *, today: date
) -> None:
    """Clear an every-year override; record the baseline when the month's budget changes."""
    year, _ = fiscal_month_for(conn, user_id, today)
    with db_transaction(conn):
        before = budget_svc.resolve_budget(conn, user_id, category_id, year, month)
        budget_overrides.clear_recurring(conn, user_id, category_id, month)
        record_baseline_if_needed(
            conn, user_id, category_id, year=year, month=month, before_minor=before, today=today
        )


def clear_one_off_recording_baseline(
    conn: sqlite3.Connection, user_id: int, category_id: int, year: int, month: int, *, today: date
) -> None:
    """Clear a single-month override; record the baseline when the month's budget changes."""
    with db_transaction(conn):
        before = budget_svc.resolve_budget(conn, user_id, category_id, year, month)
        budget_overrides.clear_one_off(conn, user_id, category_id, year, month)
        record_baseline_if_needed(
            conn, user_id, category_id, year=year, month=month, before_minor=before, today=today
        )


__all__ = [
    "clear_one_off_recording_baseline",
    "clear_recurring_recording_baseline",
    "record_baseline_if_needed",
    "set_default_recording_baseline",
    "set_recurring_recording_baseline",
    "set_year_cell_recording_baseline",
]
