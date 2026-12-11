"""Isolation cases for the goal allocation service (T-GS04b)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.domain.errors import NotFoundError
from budget_planner.domain.goals import GoalAllocation, GoalKind, NewGoalAllocation
from budget_planner.repositories import goal_allocations as allocations_repo, goals as goals_repo
from budget_planner.services import goal_allocations, goals
from budget_planner.services.fx import BaseCurrency
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_TODAY = date(2026, 12, 11)
_FX = BaseCurrency("PLN")
_NOW = _TODAY


def _goal(conn: sqlite3.Connection, user_id: int, name: str) -> int:
    return goals.create_goal(
        conn,
        user_id,
        kind=GoalKind.ENVELOPE,
        name=name,
        target_amount=1_000_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=_TODAY,
    ).id


def _seed_other(
    conn: sqlite3.Connection, goal_id: int, world: World, amount: int
) -> GoalAllocation:
    # The other user's account balance is not positive, so seed past the free-balance rule.
    return allocations_repo.insert(
        conn,
        OTHER_ID,
        NewGoalAllocation(
            goal_id=goal_id, account_id=world.other.account_id, op_date=_TODAY, amount=amount
        ),
    )


def _sums(conn: sqlite3.Connection, user_id: int) -> dict[tuple[int, int], int]:
    return allocations_repo.sums_by_goal_account(conn, user_id)


@covers("goal_allocations.allocate")
def _case_allocate(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    with pytest.raises(NotFoundError):
        goal_allocations.allocate(
            conn,
            OWNER_ID,
            own,
            world.other.account_id,
            100,
            op_date=_TODAY,
            settings=_FX,
            today=_NOW,
        )
    with pytest.raises(NotFoundError):
        goal_allocations.allocate(
            conn,
            OWNER_ID,
            other,
            world.owner.account_id,
            100,
            op_date=_TODAY,
            settings=_FX,
            today=_NOW,
        )
    assert _sums(conn, OWNER_ID) == {}
    assert _sums(conn, OTHER_ID) == {}
    goal_allocations.allocate(
        conn, OWNER_ID, own, world.owner.account_id, 100, op_date=_TODAY, settings=_FX, today=_NOW
    )
    assert _sums(conn, OWNER_ID) == {(own, world.owner.account_id): 100}
    assert _sums(conn, OTHER_ID) == {}


@covers("goal_allocations.release")
def _case_release(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    goal_allocations.allocate(
        conn, OWNER_ID, own, world.owner.account_id, 300, op_date=_TODAY, settings=_FX, today=_NOW
    )
    _seed_other(conn, other, world, 200)
    with pytest.raises(NotFoundError):
        goal_allocations.release(
            conn,
            OWNER_ID,
            other,
            world.other.account_id,
            50,
            op_date=_TODAY,
            settings=_FX,
            today=_NOW,
        )
    goal_allocations.release(
        conn, OWNER_ID, own, world.owner.account_id, 100, op_date=_TODAY, settings=_FX, today=_NOW
    )
    assert _sums(conn, OWNER_ID) == {(own, world.owner.account_id): 200}
    assert _sums(conn, OTHER_ID) == {(other, world.other.account_id): 200}


@covers("goal_allocations.edit_allocation")
def _case_edit_allocation(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    mine = goal_allocations.allocate(
        conn, OWNER_ID, own, world.owner.account_id, 300, op_date=_TODAY, settings=_FX, today=_NOW
    )
    theirs = _seed_other(conn, other, world, 200)
    with pytest.raises(NotFoundError):
        goal_allocations.edit_allocation(
            conn, OWNER_ID, other, theirs.id, amount=1, op_date=_TODAY, settings=_FX, today=_NOW
        )
    with pytest.raises(NotFoundError):
        goal_allocations.edit_allocation(
            conn, OWNER_ID, own, theirs.id, amount=1, op_date=_TODAY, settings=_FX, today=_NOW
        )
    goal_allocations.edit_allocation(
        conn, OWNER_ID, own, mine.id, amount=400, op_date=_TODAY, settings=_FX, today=_NOW
    )
    assert _sums(conn, OWNER_ID) == {(own, world.owner.account_id): 400}
    assert _sums(conn, OTHER_ID) == {(other, world.other.account_id): 200}


@covers("goal_allocations.delete_allocation")
def _case_delete_allocation(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    mine = goal_allocations.allocate(
        conn, OWNER_ID, own, world.owner.account_id, 300, op_date=_TODAY, settings=_FX, today=_NOW
    )
    theirs = _seed_other(conn, other, world, 200)
    with pytest.raises(NotFoundError):
        goal_allocations.delete_allocation(
            conn, OWNER_ID, other, theirs.id, settings=_FX, today=_NOW
        )
    assert _sums(conn, OTHER_ID) == {(other, world.other.account_id): 200}
    goal_allocations.delete_allocation(conn, OWNER_ID, own, mine.id, settings=_FX, today=_NOW)
    assert _sums(conn, OWNER_ID) == {}


@covers("goal_allocations.stamp_reached_if_needed")
def _case_stamp_reached(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    mine = goals_repo.get_goal(conn, OWNER_ID, own)
    theirs = goals_repo.get_goal(conn, OTHER_ID, other)
    assert mine is not None
    assert theirs is not None
    with pytest.raises(LookupError):
        goal_allocations.stamp_reached_if_needed(conn, OWNER_ID, theirs, 2_000_000)
    untouched = goals_repo.get_goal(conn, OTHER_ID, other)
    assert untouched is not None
    assert untouched.first_reached_at is None
    stamped = goal_allocations.stamp_reached_if_needed(conn, OWNER_ID, mine, 2_000_000)
    assert stamped.first_reached_at is not None


@covers("goal_allocations.owned_allocation")
def _case_owned_allocation(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    mine = goal_allocations.allocate(
        conn, OWNER_ID, own, world.owner.account_id, 300, op_date=_TODAY, settings=_FX, today=_NOW
    )
    theirs = _seed_other(conn, other, world, 200)
    with pytest.raises(NotFoundError):
        goal_allocations.owned_allocation(conn, OWNER_ID, theirs.id)
    assert goal_allocations.owned_allocation(conn, OWNER_ID, mine.id).id == mine.id


@covers("goal_allocations.preview_allocation")
def _case_preview_allocation(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    with pytest.raises(NotFoundError):
        goal_allocations.preview_allocation(
            conn, OWNER_ID, other, world.owner.account_id, 100, settings=_FX, today=_NOW
        )
    with pytest.raises(NotFoundError):
        goal_allocations.preview_allocation(
            conn, OWNER_ID, own, world.other.account_id, 100, settings=_FX, today=_NOW
        )
    preview = goal_allocations.preview_allocation(
        conn, OWNER_ID, own, world.owner.account_id, 100, settings=_FX, today=_NOW
    )
    assert preview.goal_name == "Mine"
    assert _sums(conn, OWNER_ID) == {}


@covers("goal_allocations.edit_limit")
def _case_edit_limit(conn: sqlite3.Connection, world: World) -> None:
    own = _goal(conn, OWNER_ID, "Mine")
    mine = goal_allocations.allocate(
        conn, OWNER_ID, own, world.owner.account_id, 300, op_date=_TODAY, settings=_FX, today=_NOW
    )
    other_goal = _goal(conn, OTHER_ID, "Theirs")
    theirs = _seed_other(conn, other_goal, world, 200)
    assert goal_allocations.edit_limit(conn, OTHER_ID, theirs) == 0
    assert goal_allocations.edit_limit(conn, OWNER_ID, mine) >= 300


@covers("goal_allocations.restore_allocation")
def _case_restore_allocation(conn: sqlite3.Connection, world: World) -> None:
    own, other = _goal(conn, OWNER_ID, "Mine"), _goal(conn, OTHER_ID, "Theirs")
    mine = goal_allocations.allocate(
        conn, OWNER_ID, own, world.owner.account_id, 300, op_date=_TODAY, settings=_FX, today=_NOW
    )
    theirs = _seed_other(conn, other, world, 200)
    goal_allocations.delete_allocation(conn, OWNER_ID, own, mine.id, settings=_FX, today=_NOW)
    allocations_repo.soft_delete(conn, OTHER_ID, theirs.id)
    with pytest.raises(NotFoundError):
        goal_allocations.restore_allocation(conn, OWNER_ID, theirs.id, settings=_FX, today=_NOW)
    assert _sums(conn, OTHER_ID) == {}
    goal_allocations.restore_allocation(conn, OWNER_ID, mine.id, settings=_FX, today=_NOW)
    assert _sums(conn, OWNER_ID) == {(own, world.owner.account_id): 300}
