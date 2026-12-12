"""Isolation case for the bakery shelf (T-GS19)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime

from budget_planner.domain.goals import GoalKind
from budget_planner.services import goals, shelf
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_TODAY = date(2026, 12, 11)
_NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
_TZ = "Europe/Warsaw"


def _reached_goal(conn: sqlite3.Connection, user_id: int, name: str, reached: str) -> int:
    goal = goals.create_goal(
        conn,
        user_id,
        kind=GoalKind.ENVELOPE,
        name=name,
        target_amount=10_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=_TODAY,
    )
    conn.execute("UPDATE goals SET first_reached_at = ? WHERE id = ?", (reached, goal.id))
    return goal.id


@covers("shelf.shelf")
def _case_shelf(conn: sqlite3.Connection, world: World) -> None:
    del world
    own = _reached_goal(conn, OWNER_ID, "Mine", "2026-11-14T10:00:00Z")
    gone = _reached_goal(conn, OWNER_ID, "Gone", "2026-11-15T10:00:00Z")
    _reached_goal(conn, OTHER_ID, "Theirs", "2026-11-16T10:00:00Z")
    conn.execute("UPDATE goals SET deleted_at = '2026-11-20T10:00:00Z' WHERE id = ?", (gone,))
    assert [
        (v.goal_id, v.name, v.reached_on) for v in shelf.shelf(conn, OWNER_ID, now=_NOW, tz=_TZ)
    ] == [(own, "Mine", date(2026, 11, 14))]
    assert [v.name for v in shelf.shelf(conn, OTHER_ID, now=_NOW, tz=_TZ)] == ["Theirs"]
