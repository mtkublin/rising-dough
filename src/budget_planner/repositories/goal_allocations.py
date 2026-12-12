"""Goal allocations repository (ADR-0022, ADR-0160; requirements G1.3).

``amount`` is SIGNED (allocate +, release -): the second signed-amount
exception next to reconciliation. Every statement is scoped by ``user_id``.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from budget_planner.domain.goals import GoalAllocation, NewGoalAllocation
from budget_planner.repositories._shared import (
    OwnedTable,
    find_owned,
    insert_owned,
    list_owned,
    parse_dt,
    parse_dt_required,
    require_owned,
    soft_delete_owned,
    undelete_owned,
    update_owned,
)

_COLUMNS = "id, user_id, goal_id, account_id, op_date, amount, created_at, updated_at, deleted_at"


def _row_to_allocation(row: sqlite3.Row) -> GoalAllocation:
    return GoalAllocation(
        id=row["id"],
        user_id=row["user_id"],
        goal_id=row["goal_id"],
        account_id=row["account_id"],
        op_date=date.fromisoformat(row["op_date"]),
        amount=row["amount"],
        created_at=parse_dt_required(row["created_at"]),
        updated_at=parse_dt_required(row["updated_at"]),
        deleted_at=parse_dt(row["deleted_at"]),
    )


_ALLOCATION: OwnedTable[GoalAllocation] = OwnedTable(
    table="goal_allocations",
    entity_type="goal_allocation",
    columns=_COLUMNS,
    hydrate=_row_to_allocation,
    order_by="op_date ASC, id ASC",
)


def _require_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> None:
    row = conn.execute(
        "SELECT 1 FROM goals WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
        (goal_id, user_id),
    ).fetchone()
    if row is None:
        raise LookupError(f"goal {goal_id} not found")


def list_for_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> list[GoalAllocation]:
    return list_owned(conn, _ALLOCATION, user_id, where={"goal_id": goal_id})


def list_for_account(
    conn: sqlite3.Connection, user_id: int, account_id: int
) -> list[GoalAllocation]:
    return list_owned(conn, _ALLOCATION, user_id, where={"account_id": account_id})


def sums_by_goal_account(conn: sqlite3.Connection, user_id: int) -> dict[tuple[int, int], int]:
    """Exact signed minor-unit sum of live rows per ``(goal_id, account_id)``."""
    rows = conn.execute(
        "SELECT goal_id, account_id, SUM(amount) AS total FROM goal_allocations "
        "WHERE user_id = ? AND deleted_at IS NULL GROUP BY goal_id, account_id",
        (user_id,),
    ).fetchall()
    return {(r["goal_id"], r["account_id"]): int(r["total"]) for r in rows}


def sums_with_goal_names(
    conn: sqlite3.Connection, user_id: int
) -> list[tuple[int, str | None, int, int]]:
    """``(goal_id, goal name, account_id, net minor sum)`` of live rows, one statement.

    The name is ``None`` when the goal is deleted (its allocations still count as held).
    """
    rows = conn.execute(
        "SELECT a.goal_id, g.name, a.account_id, SUM(a.amount) AS total "
        "FROM goal_allocations a LEFT JOIN goals g "
        "ON g.id = a.goal_id AND g.user_id = a.user_id AND g.deleted_at IS NULL "
        "WHERE a.user_id = ? AND a.deleted_at IS NULL GROUP BY a.goal_id, a.account_id",
        (user_id,),
    ).fetchall()
    return [(r["goal_id"], r["name"], r["account_id"], int(r["total"])) for r in rows]


def insert(conn: sqlite3.Connection, user_id: int, data: NewGoalAllocation) -> GoalAllocation:
    """Insert an allocation event; goal and account must be the caller's live rows."""
    _require_goal(conn, user_id, data.goal_id)
    require_owned(conn, user_id, account_ids=(data.account_id,))
    return insert_owned(
        conn,
        _ALLOCATION,
        user_id,
        {
            "goal_id": data.goal_id,
            "account_id": data.account_id,
            "op_date": data.op_date.isoformat(),
            "amount": data.amount,
        },
    )


def update(
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    op_date: date | None = None,
    amount: int | None = None,
) -> GoalAllocation:
    """Patch date and/or amount; ``LookupError`` when the row is not the caller's."""
    changes: dict[str, object] = {}
    if op_date is not None:
        changes["op_date"] = op_date.isoformat()
    if amount is not None:
        changes["amount"] = amount
    return update_owned(conn, _ALLOCATION, user_id, allocation_id, changes)


def soft_delete(conn: sqlite3.Connection, user_id: int, allocation_id: int) -> None:
    soft_delete_owned(conn, _ALLOCATION, user_id, allocation_id)


def find_deleted(
    conn: sqlite3.Connection, user_id: int, allocation_id: int
) -> GoalAllocation | None:
    """The caller's soft-deleted allocation, or ``None`` (live, missing or foreign)."""
    row = find_owned(conn, _ALLOCATION, user_id, {"id": allocation_id}, include_deleted=True)
    return row if row is not None and row.deleted_at is not None else None


def restore(conn: sqlite3.Connection, user_id: int, allocation_id: int) -> GoalAllocation:
    """Bring back a soft-deleted allocation; ``LookupError`` unless it is yours."""
    if find_deleted(conn, user_id, allocation_id) is None:
        raise LookupError(f"goal_allocation {allocation_id} not found")
    return undelete_owned(conn, _ALLOCATION, user_id, allocation_id)
