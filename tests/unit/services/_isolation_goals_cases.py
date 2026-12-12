"""Isolation cases for the goal CRUD service (T-GS04)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.config import Settings
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goals import Goal, GoalKind, NewGoalAllocation
from budget_planner.repositories import goal_allocations as allocations_repo, goals as goals_repo
from budget_planner.services import fortune, fx, goals
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_TODAY = date(2026, 12, 11)
_FX = Settings(_env_file=None)


def _make(conn: sqlite3.Connection, user_id: int, name: str, target: int) -> Goal:
    return goals.create_goal(
        conn,
        user_id,
        kind=GoalKind.ENVELOPE,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=_TODAY,
    )


def _snapshot(conn: sqlite3.Connection, user_id: int) -> list[tuple[int, str, int, int]]:
    return [
        (g.id, g.name, g.target_amount, g.sort_order)
        for g in goals_repo.list_goals(conn, user_id, include_archived=True)
    ]


@covers("goals.create_goal")
def _case_create_goal(conn: sqlite3.Connection, world: World) -> None:
    # The same name for both users is fine: uniqueness is per user, and sort order restarts at 0.
    own = _make(conn, OWNER_ID, "Holiday", 1_000)
    other = _make(conn, OTHER_ID, "Holiday", 2_000)
    assert _snapshot(conn, OWNER_ID) == [(own.id, "Holiday", 1_000, 0)]
    assert _snapshot(conn, OTHER_ID) == [(other.id, "Holiday", 2_000, 0)]
    with pytest.raises(ValidationError):
        _make(conn, OWNER_ID, "Holiday", 5)


@covers("goals.edit_goal")
def _case_edit_goal(conn: sqlite3.Connection, world: World) -> None:
    own = _make(conn, OWNER_ID, "Mine", 1_000)
    other = _make(conn, OTHER_ID, "Theirs", 2_000)
    with pytest.raises(NotFoundError):
        goals.edit_goal(
            conn, OWNER_ID, other.id, name="X", target_amount=1, deadline=None, color=None,
            note=None, today=_TODAY,
        )  # fmt: skip
    assert _snapshot(conn, OTHER_ID) == [(other.id, "Theirs", 2_000, 0)]
    goals.edit_goal(
        conn, OWNER_ID, own.id, name="Mine2", target_amount=3_000, deadline=None, color=None,
        note=None, today=_TODAY,
    )  # fmt: skip
    assert _snapshot(conn, OWNER_ID) == [(own.id, "Mine2", 3_000, 0)]


@covers("goals.reorder_goals")
def _case_reorder_goals(conn: sqlite3.Connection, world: World) -> None:
    a, b = _make(conn, OWNER_ID, "A", 1), _make(conn, OWNER_ID, "B", 1)
    other = _make(conn, OTHER_ID, "O", 1)
    with pytest.raises(NotFoundError):
        goals.reorder_goals(conn, OWNER_ID, [b.id, other.id, a.id])
    assert _snapshot(conn, OWNER_ID) == [(a.id, "A", 1, 0), (b.id, "B", 1, 1)]
    goals.reorder_goals(conn, OWNER_ID, [b.id, a.id])
    assert _snapshot(conn, OWNER_ID) == [(b.id, "B", 1, 0), (a.id, "A", 1, 1)]
    assert _snapshot(conn, OTHER_ID) == [(other.id, "O", 1, 0)]


@covers("goals.delete_goal")
def _case_delete_goal(conn: sqlite3.Connection, world: World) -> None:
    own = _make(conn, OWNER_ID, "Mine", 1)
    other = _make(conn, OTHER_ID, "Theirs", 1)
    with pytest.raises(NotFoundError):
        goals.delete_goal(conn, OWNER_ID, other.id)
    assert _snapshot(conn, OTHER_ID) == [(other.id, "Theirs", 1, 0)]
    goals.delete_goal(conn, OWNER_ID, own.id)
    assert _snapshot(conn, OWNER_ID) == []


@covers("goals.unarchive_goal")
def _case_unarchive_goal(conn: sqlite3.Connection, world: World) -> None:
    own = _make(conn, OWNER_ID, "Mine", 1)
    other = _make(conn, OTHER_ID, "Theirs", 1)
    goals_repo.archive_goal(conn, OWNER_ID, own.id)
    goals_repo.archive_goal(conn, OTHER_ID, other.id)
    with pytest.raises(NotFoundError):
        goals.unarchive_goal(conn, OWNER_ID, other.id)
    stored_other = goals_repo.get_goal(conn, OTHER_ID, other.id)
    assert stored_other is not None
    assert stored_other.archived_at is not None
    assert goals.unarchive_goal(conn, OWNER_ID, own.id).archived_at is None


@covers("goals.archive_goal")
def _case_archive_goal(conn: sqlite3.Connection, world: World) -> None:
    own = _make(conn, OWNER_ID, "Mine", 1)
    other = _make(conn, OTHER_ID, "Theirs", 1)
    with pytest.raises(NotFoundError):
        goals.archive_goal(conn, OWNER_ID, other.id, _TODAY)
    stored_other = goals_repo.get_goal(conn, OTHER_ID, other.id)
    assert stored_other is not None
    assert stored_other.archived_at is None
    assert goals.archive_goal(conn, OWNER_ID, own.id, _TODAY).archived_at is not None


@covers("goals.owned_goal")
def _case_owned_goal(conn: sqlite3.Connection, world: World) -> None:
    own = _make(conn, OWNER_ID, "Mine", 1)
    other = _make(conn, OTHER_ID, "Theirs", 1)
    assert goals.owned_goal(conn, OWNER_ID, own.id).name == "Mine"
    with pytest.raises(NotFoundError):
        goals.owned_goal(conn, OWNER_ID, other.id)


@covers("goals.has_allocations")
def _case_has_allocations(conn: sqlite3.Connection, world: World) -> None:
    own = _make(conn, OWNER_ID, "Mine", 1)
    other = _make(conn, OTHER_ID, "Theirs", 1)
    allocations_repo.insert(
        conn,
        OTHER_ID,
        NewGoalAllocation(
            goal_id=other.id, account_id=world.other.account_id, op_date=_TODAY, amount=5
        ),
    )
    assert goals.has_allocations(conn, OWNER_ID, own.id) is False
    assert goals.has_allocations(conn, OTHER_ID, other.id) is True
    with pytest.raises(NotFoundError):
        goals.has_allocations(conn, OWNER_ID, other.id)


def _net(conn: sqlite3.Connection, user_id: int) -> int:
    return fortune.compute_fortune(conn, user_id, fx.converter_for(conn, _FX, _TODAY)).net_base


@covers("fortune.net_in_currency")
def _case_net_in_currency(conn: sqlite3.Connection, world: World) -> None:
    converter = fx.converter_for(conn, _FX, _TODAY)
    assert fortune.net_in_currency(conn, OWNER_ID, converter, "PLN") == _net(conn, OWNER_ID)
    assert fortune.net_in_currency(conn, OTHER_ID, converter, "PLN") == _net(conn, OTHER_ID)
    assert _net(conn, OWNER_ID) != _net(conn, OTHER_ID)


@covers("goals.fortune_today")
def _case_fortune_today(conn: sqlite3.Connection, world: World) -> None:
    assert goals.fortune_today(conn, OWNER_ID, "PLN", _TODAY, _FX) == _net(conn, OWNER_ID)
    assert goals.fortune_today(conn, OTHER_ID, "PLN", _TODAY, _FX) == _net(conn, OTHER_ID)


@covers("goals.past_target_errors")
def _case_past_target_errors(conn: sqlite3.Connection, world: World) -> None:
    own, other = _net(conn, OWNER_ID), _net(conn, OTHER_ID)
    assert own > other

    def check(user_id: int, target: int) -> dict[str, str]:
        return goals.past_target_errors(
            conn, user_id, target_amount=target, currency="PLN", today=_TODAY, settings=_FX
        )

    # Each user's floor is their own fortune: a target equal to the owner's is met for the owner
    # and above the other user's, so only the owner is rejected.
    assert list(check(OWNER_ID, own)) == ["target_amount"]
    assert check(OWNER_ID, own + 1) == {}
    assert check(OTHER_ID, own) == {}


@covers("goals.check_goal_fields")
def _case_check_goal_fields(conn: sqlite3.Connection, world: World) -> None:
    _make(conn, OWNER_ID, "Mine", 1)

    def check(user_id: int) -> dict[str, str]:
        return goals.check_goal_fields(
            conn,
            user_id,
            kind=GoalKind.ENVELOPE,
            name="mine",
            target_amount=5,
            currency="PLN",
            deadline=None,
            today=_TODAY,
            settings=_FX,
        )

    assert check(OWNER_ID) == {"name": "You already have a goal with this name"}
    assert check(OTHER_ID) == {}
