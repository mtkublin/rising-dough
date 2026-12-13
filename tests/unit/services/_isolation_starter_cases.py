"""Isolation cases for the starter repositories (T-GS10b): four tables, second user absent."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime

import pytest

from budget_planner.domain.starter_types import Milestone
from budget_planner.repositories import budget_baselines, starter
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_T = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
_DAY = date(2026, 12, 10)
_SINCE = date(2026, 12, 1)


@covers("starter_repo.list_milestones")
def _case_milestones(conn: sqlite3.Connection, world: World) -> None:
    del world
    starter.insert_milestone_once(conn, OWNER_ID, Milestone.FIRST_GOAL, _T)
    gone = starter.insert_milestone_once(conn, OWNER_ID, Milestone.FIRST_ENTRY, _T)
    assert gone is not None
    conn.execute(
        "UPDATE starter_milestones SET deleted_at = ? WHERE id = ?", ("2026-12-02", gone.id)
    )
    starter.insert_milestone_once(conn, OTHER_ID, Milestone.FIRST_ACCOUNT, _T)
    assert [m.milestone for m in starter.list_milestones(conn, OWNER_ID)] == [Milestone.FIRST_GOAL]
    assert [m.milestone for m in starter.list_milestones(conn, OTHER_ID)] == [
        Milestone.FIRST_ACCOUNT
    ]
    assert starter.mark_announced(conn, OWNER_ID, Milestone.FIRST_ACCOUNT, _T) is None


@covers("starter_repo.list_checkins")
def _case_checkins(conn: sqlite3.Connection, world: World) -> None:
    del world
    mine = starter.insert_checkin(conn, OWNER_ID, _DAY)
    theirs = starter.insert_checkin(conn, OTHER_ID, _DAY)
    gone = starter.insert_checkin(conn, OWNER_ID, date(2026, 12, 9))
    assert starter.soft_delete_checkin(conn, OWNER_ID, gone.id) is True
    assert starter.soft_delete_checkin(conn, OWNER_ID, theirs.id) is False
    assert [c.id for c in starter.list_checkins(conn, OWNER_ID, _SINCE)] == [mine.id]
    assert [c.id for c in starter.list_checkins(conn, OTHER_ID, _SINCE)] == [theirs.id]


@covers("starter_repo.get_state")
def _case_state(conn: sqlite3.Connection, world: World) -> None:
    del world
    starter.upsert_state(conn, OTHER_ID, launched_at=_T)
    assert starter.get_state(conn, OWNER_ID) is None
    mine = starter.upsert_state(conn, OWNER_ID, welcomed_at=_T)
    assert (mine.user_id, mine.launched_at, mine.welcomed_at) == (OWNER_ID, None, _T)
    other = starter.get_state(conn, OTHER_ID)
    assert other is not None
    assert (other.launched_at, other.welcomed_at) == (_T, None)


@covers("budget_baselines.get")
def _case_baselines(conn: sqlite3.Connection, world: World) -> None:
    mine = budget_baselines.insert_once(
        conn, OWNER_ID, 2026, 12, world.owner.category_id, amount=500
    )
    theirs = budget_baselines.insert_once(
        conn, OTHER_ID, 2026, 12, world.other.category_id, amount=900
    )
    assert mine is not None
    assert theirs is not None
    with pytest.raises(LookupError):
        budget_baselines.insert_once(conn, OWNER_ID, 2026, 12, world.other.category_id, amount=1)
    assert budget_baselines.get(conn, OWNER_ID, 2026, 12, world.owner.category_id) == mine
    assert budget_baselines.get(conn, OWNER_ID, 2026, 12, world.other.category_id) is None
    assert budget_baselines.get(conn, OTHER_ID, 2026, 12, world.owner.category_id) is None
    assert budget_baselines.get(conn, OTHER_ID, 2026, 12, world.other.category_id) == theirs
