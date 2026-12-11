"""Isolation cases for the goal view models (T-GS04c)."""

from __future__ import annotations

import sqlite3
from datetime import date

from budget_planner.config import Settings
from budget_planner.domain.goals import GoalKind, NewGoalAllocation
from budget_planner.repositories import goal_allocations as allocations_repo
from budget_planner.services import accounts, balance, fx, goal_views, goals
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_TODAY = date(2026, 12, 11)
_SETTINGS = Settings(_env_file=None)
_OWN_ALLOC = 5_000
_OTHER_ALLOC = 7_000


def _seed(conn: sqlite3.Connection, world: World) -> tuple[int, int]:
    """One envelope goal per user with an allocation on the user's own account."""
    ids: list[int] = []
    for user_id, rows, amount in (
        (OWNER_ID, world.owner, _OWN_ALLOC),
        (OTHER_ID, world.other, _OTHER_ALLOC),
    ):
        goal = goals.create_goal(
            conn,
            user_id,
            kind=GoalKind.ENVELOPE,
            name="Trip",
            target_amount=10_000,
            currency="PLN",
            deadline=None,
            color=None,
            note=None,
            today=_TODAY,
        )
        allocations_repo.insert(
            conn,
            user_id,
            NewGoalAllocation(
                goal_id=goal.id, account_id=rows.account_id, op_date=_TODAY, amount=amount
            ),
        )
        ids.append(goal.id)
    return ids[0], ids[1]


@covers("goal_views.goals_overview")
def _case_goals_overview(conn: sqlite3.Connection, world: World) -> None:
    _seed(conn, world)
    own = goal_views.goals_overview(conn, OWNER_ID, _TODAY, _SETTINGS)
    other = goal_views.goals_overview(conn, OTHER_ID, _TODAY, _SETTINGS)
    assert [v.progress for v in own.live] == [_OWN_ALLOC]
    assert own.set_aside_base == _OWN_ALLOC
    assert [v.progress for v in other.live] == [_OTHER_ALLOC]
    assert other.set_aside_base == _OTHER_ALLOC


@covers("goal_views.goal_detail")
def _case_goal_detail(conn: sqlite3.Connection, world: World) -> None:
    own_id, other_id = _seed(conn, world)
    detail = goal_views.goal_detail(conn, OWNER_ID, own_id, _TODAY, _SETTINGS)
    assert detail is not None
    assert [a.amount for a in detail.history] == [_OWN_ALLOC]
    assert goal_views.goal_detail(conn, OWNER_ID, other_id, _TODAY, _SETTINGS) is None


@covers("goal_views.today_goals")
def _case_today_goals(conn: sqlite3.Connection, world: World) -> None:
    _seed(conn, world)
    own = goal_views.today_goals(conn, OWNER_ID, _TODAY, _SETTINGS)
    assert [v.progress for v in own.goals] == [_OWN_ALLOC]
    assert (own.total_live, own.set_aside_base) == (1, _OWN_ALLOC)


@covers("accounts.goal_figures")
def _case_goal_figures(conn: sqlite3.Connection, world: World) -> None:
    _seed(conn, world)
    own = accounts.goal_figures(conn, OWNER_ID)
    other = accounts.goal_figures(conn, OTHER_ID)
    assert {a: f.allocated_minor for a, f in own.items()} == {world.owner.account_id: _OWN_ALLOC}
    assert {a: f.allocated_minor for a, f in other.items()} == {
        world.other.account_id: _OTHER_ALLOC
    }


@covers("accounts.free_total_base")
def _case_free_total_base(conn: sqlite3.Connection, world: World) -> None:
    _seed(conn, world)
    fx_conv = fx.converter_for(conn, _SETTINGS, _TODAY)
    own = accounts.free_total_base(conn, OWNER_ID, fx_conv)
    other = accounts.free_total_base(conn, OTHER_ID, fx_conv)
    assert own == balance.derive_balance(conn, OWNER_ID, world.owner.account_id) - _OWN_ALLOC
    # the other user's account is over-allocated: it counts 0, never a negative free
    assert balance.derive_balance(conn, OTHER_ID, world.other.account_id) < _OTHER_ALLOC
    assert other == 0
