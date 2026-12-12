"""Budget Rules editor rows and override dispatch (T-Q266, ADR-0031 section 2).

Moved out of the budget router: the router parses the form, this module decides what a parsed
override means and which repository entry point stores it.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

from budget_planner.domain.budgets import (
    NewBudgetDefault,
    NewBudgetOneOffOverride,
    NewBudgetRecurringOverride,
)
from budget_planner.domain.enums import Direction
from budget_planner.services import (
    budget_baselines,
    budget_overrides,
    categories as categories_service,
)

OverrideCommand = NewBudgetDefault | NewBudgetRecurringOverride | NewBudgetOneOffOverride


@dataclass(frozen=True, slots=True)
class RulesRow:
    """One row of the Rules editor table (ADR-0031 section 2: category + default)."""

    category_id: int
    category_name: str
    category_direction: Direction
    category_color: str | None
    default_minor: int | None


def rules_rows(conn: sqlite3.Connection, user_id: int) -> tuple[RulesRow, ...]:
    """Per-expense-category rows for the Rules editor, sorted by name.

    Each row carries only the default amount (nullable); recurring and one-off overrides are
    authored on demand via the per-row Override slide-over.
    """
    cats = [
        c
        for c in categories_service.list_all(conn, user_id)
        if not c.is_system and c.direction is Direction.EXPENSE
    ]
    defaults = {d.category_id: d.amount for d in budget_overrides.list_defaults(conn, user_id)}
    rows = [
        RulesRow(
            category_id=cat.id,
            category_name=cat.name,
            category_direction=cat.direction,
            category_color=cat.color,
            default_minor=defaults.get(cat.id),
        )
        for cat in cats
    ]
    rows.sort(key=lambda r: r.category_name.casefold())
    return tuple(rows)


def apply_override(
    conn: sqlite3.Connection, user_id: int, command: OverrideCommand, today: date
) -> None:
    """Store one parsed default, recurring or one-off amount (each records the baseline, S1.4)."""
    if isinstance(command, NewBudgetDefault):
        budget_baselines.set_default_recording_baseline(conn, user_id, command, today)
    elif isinstance(command, NewBudgetRecurringOverride):
        budget_baselines.set_recurring_recording_baseline(conn, user_id, command, today)
    else:
        budget_baselines.set_year_cell_recording_baseline(conn, user_id, command, today)


def remove_override(
    conn: sqlite3.Connection,
    user_id: int,
    category_id: int,
    *,
    month: int,
    year: int | None,
    today: date,
) -> None:
    """Drop the one-off override of ``(year, month)``, or with no year the every-year one."""
    if year is None:
        budget_baselines.clear_recurring_recording_baseline(
            conn, user_id, category_id, month, today=today
        )
    else:
        budget_baselines.clear_one_off_recording_baseline(
            conn, user_id, category_id, year, month, today=today
        )
