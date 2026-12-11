"""Goals repository (ADR-0022, ADR-0160; requirements section 12.1).

Every function takes ``user_id`` after ``conn`` and every statement carries
``user_id`` (ADR-0061 section 5). Mutators write one audit row each.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from datetime import date

from budget_planner import clock
from budget_planner.domain.goals import Goal, GoalKind, NewGoal
from budget_planner.repositories._shared import (
    OwnedTable,
    find_owned,
    insert_owned,
    list_owned,
    parse_dt,
    parse_dt_required,
    soft_delete_owned,
    transaction,
    update_owned,
)

_COLUMNS = (
    "id, user_id, kind, name, name_bidx, target_amount, currency, deadline, color, note, "
    "sort_order, first_reached_at, archived_at, created_at, updated_at, deleted_at"
)
# ``kind``, ``currency`` and ownership are immutable after insert (G1.1).
_EDITABLE = frozenset({"name", "name_bidx", "target_amount", "deadline", "color", "note"})


def _row_to_goal(row: sqlite3.Row) -> Goal:
    return Goal(
        id=row["id"],
        user_id=row["user_id"],
        kind=GoalKind(row["kind"]),
        name=row["name"],
        name_bidx=row["name_bidx"],
        target_amount=row["target_amount"],
        currency=row["currency"],
        deadline=date.fromisoformat(row["deadline"]) if row["deadline"] is not None else None,
        color=row["color"],
        note=row["note"],
        sort_order=row["sort_order"],
        first_reached_at=parse_dt(row["first_reached_at"]),
        archived_at=parse_dt(row["archived_at"]),
        created_at=parse_dt_required(row["created_at"]),
        updated_at=parse_dt_required(row["updated_at"]),
        deleted_at=parse_dt(row["deleted_at"]),
    )


_GOAL: OwnedTable[Goal] = OwnedTable(
    table="goals",
    entity_type="goal",
    columns=_COLUMNS,
    hydrate=_row_to_goal,
    order_by="sort_order ASC, id ASC",
)


def list_goals(
    conn: sqlite3.Connection, user_id: int, include_archived: bool = False
) -> list[Goal]:
    """Live goals of the caller by ``sort_order``; archived ones only on request."""
    goals = list_owned(conn, _GOAL, user_id)
    return goals if include_archived else [g for g in goals if g.archived_at is None]


def get_goal(
    conn: sqlite3.Connection, user_id: int, goal_id: int, *, include_deleted: bool = False
) -> Goal | None:
    return find_owned(conn, _GOAL, user_id, {"id": goal_id}, include_deleted=include_deleted)


def insert_goal(conn: sqlite3.Connection, user_id: int, data: NewGoal) -> Goal:
    return insert_owned(
        conn,
        _GOAL,
        user_id,
        {
            "kind": data.kind.value,
            "name": data.name,
            "name_bidx": data.name_bidx,
            "target_amount": data.target_amount,
            "currency": data.currency,
            "deadline": data.deadline.isoformat() if data.deadline else None,
            "color": data.color,
            "note": data.note,
            "sort_order": data.sort_order,
        },
    )


def update_goal(
    conn: sqlite3.Connection, user_id: int, goal_id: int, changes: Mapping[str, object]
) -> Goal:
    """Patch editable columns; ``LookupError`` when the goal is not the caller's."""
    unknown = set(changes) - _EDITABLE
    if unknown:
        raise ValueError(f"goal columns not editable: {sorted(unknown)}")
    norm = {k: v.isoformat() if isinstance(v, date) else v for k, v in changes.items()}
    return update_owned(conn, _GOAL, user_id, goal_id, norm)


def set_sort_orders(conn: sqlite3.Connection, user_id: int, ordered_ids: Sequence[int]) -> None:
    """Set ``sort_order`` to each id's position; all-or-nothing (foreign id raises LookupError)."""
    with transaction(conn):
        for position, goal_id in enumerate(ordered_ids):
            update_owned(conn, _GOAL, user_id, goal_id, {"sort_order": position})


def archive_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> Goal:
    return update_owned(conn, _GOAL, user_id, goal_id, {"archived_at": clock.utc_now_iso()})


def stamp_first_reached(conn: sqlite3.Connection, user_id: int, goal_id: int) -> Goal:
    """Stamp ``first_reached_at`` once; an already-stamped goal is returned unchanged, unaudited."""
    goal = get_goal(conn, user_id, goal_id)
    if goal is None:
        raise LookupError(f"goal {goal_id} not found")
    if goal.first_reached_at is not None:
        return goal
    return update_owned(conn, _GOAL, user_id, goal_id, {"first_reached_at": clock.utc_now_iso()})


def unarchive_goal(conn: sqlite3.Connection, user_id: int, goal_id: int, sort_order: int) -> Goal:
    """Clear ``archived_at`` and set ``sort_order``; ``first_reached_at`` is kept (G1.8)."""
    return update_owned(
        conn, _GOAL, user_id, goal_id, {"archived_at": None, "sort_order": sort_order}
    )


def soft_delete_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> None:
    soft_delete_owned(conn, _GOAL, user_id, goal_id)
