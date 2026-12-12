"""Budget period baselines repository (requirements S1.4, ADR-0022).

Write-once per ``(user, year, month, category)``: the resolved budget before the first change.
Every statement is scoped by ``user_id``.
"""

from __future__ import annotations

import sqlite3

from budget_planner import clock
from budget_planner.domain.starter_types import BudgetBaseline
from budget_planner.repositories._shared import mutate, parse_dt_required, require_owned

_COLUMNS = "id, user_id, year, month, category_id, amount, created_at"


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


def get(
    conn: sqlite3.Connection, user_id: int, year: int, month: int, category_id: int
) -> BudgetBaseline | None:
    row = conn.execute(
        f"SELECT {_COLUMNS} FROM budget_period_baselines "  # constant column list
        "WHERE user_id = ? AND year = ? AND month = ? AND category_id = ?",
        (user_id, year, month, category_id),
    ).fetchone()
    return _baseline_row(row) if row is not None else None


def insert_once(
    conn: sqlite3.Connection, user_id: int, year: int, month: int, category_id: int, *, amount: int
) -> BudgetBaseline | None:
    """Write the baseline once; ``None`` (no write, no audit) when the key already has one."""
    require_owned(conn, user_id, category_ids=(category_id,))
    if get(conn, user_id, year, month, category_id) is not None:
        return None

    def _insert_baseline_row(c: sqlite3.Connection) -> tuple[int, BudgetBaseline]:
        cursor = c.execute(
            "INSERT INTO budget_period_baselines "
            "(user_id, year, month, category_id, amount, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, year, month, category_id, amount, clock.utc_now_iso()),
        )
        new_id = int(cursor.lastrowid or 0)
        created = get(c, user_id, year, month, category_id)
        if created is None:
            raise LookupError(f"budget_period_baseline {new_id} vanished mid-mutation")
        return new_id, created

    return mutate(
        conn,
        entity_type="budget_period_baseline",
        operation="create",
        prev=None,
        action=_insert_baseline_row,
        user_id=user_id,
    )
