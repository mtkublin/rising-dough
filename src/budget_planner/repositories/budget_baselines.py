"""Budget period baselines repository (requirements S1.4, ADR-0022).

Write-once per ``(user, year, month, category)``: the resolved budget before the first change.
Built on the shared ``OwnedTable`` helpers; every statement is scoped by ``user_id``.
"""

from __future__ import annotations

import sqlite3

from budget_planner.domain.starter_types import BudgetBaseline
from budget_planner.repositories._shared import (
    OwnedTable,
    find_owned,
    insert_owned,
    list_owned,
    parse_dt_required,
    require_owned,
)


def _baseline_row(row: sqlite3.Row) -> BudgetBaseline:
    return BudgetBaseline(
        id=row["id"],
        user_id=row["user_id"],
        year=row["year"],
        month=row["month"],
        category_id=row["category_id"],
        amount=row["amount"],
        created_at=parse_dt_required(row["created_at"]),
    )


_BASELINE: OwnedTable[BudgetBaseline] = OwnedTable(
    table="budget_period_baselines",
    entity_type="budget_period_baseline",
    columns="id, user_id, year, month, category_id, amount, created_at",
    hydrate=_baseline_row,
    updated_at=False,
    soft_deletes=False,
)


def get(
    conn: sqlite3.Connection, user_id: int, year: int, month: int, category_id: int
) -> BudgetBaseline | None:
    key = {"year": year, "month": month, "category_id": category_id}
    return find_owned(conn, _BASELINE, user_id, key)


def list_all(conn: sqlite3.Connection, user_id: int) -> list[BudgetBaseline]:
    """Every baseline of the user in one read (the starter's closed-period walk)."""
    return list_owned(conn, _BASELINE, user_id)


def insert_once(
    conn: sqlite3.Connection, user_id: int, year: int, month: int, category_id: int, *, amount: int
) -> BudgetBaseline | None:
    """Write the baseline once; ``None`` (no write, no audit) when the key already has one."""
    require_owned(conn, user_id, category_ids=(category_id,))
    if get(conn, user_id, year, month, category_id) is not None:
        return None
    key = {"year": year, "month": month, "category_id": category_id, "amount": amount}
    return insert_owned(conn, _BASELINE, user_id, key)
