"""Afford warning over the free balance of asset accounts (T-GS04d, G1.10)."""

from __future__ import annotations

import sqlite3
from datetime import date

from budget_planner.clock import DEFAULT_DISPLAY_TIMEZONE
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts as accounts_repo, goal_allocations as alloc_repo
from budget_planner.services import goals, today as today_svc

USER = 1
TODAY = date(2026, 12, 11)
ALLOCATED = 279_981


def _afford(conn: sqlite3.Connection, amount: int) -> today_svc.AffordResult:
    return today_svc.afford(
        conn, USER, TODAY, amount, base_currency="PLN", display_timezone=DEFAULT_DISPLAY_TIMEZONE
    )


def _allocate_from(conn: sqlite3.Connection, account_id: int) -> None:
    goal = goals.create_goal(
        conn,
        USER,
        kind=GoalKind.ENVELOPE,
        name="Trip",
        target_amount=1_000_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=TODAY,
    )
    alloc_repo.insert(
        conn,
        USER,
        NewGoalAllocation(goal_id=goal.id, account_id=account_id, op_date=TODAY, amount=ALLOCATED),
    )


def _seed(conn: sqlite3.Connection) -> int:
    """Balance 15,000.00 of which 2,799.81 is allocated: free 12,200.19; a liability aside."""
    main = accounts_repo.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=1_500_000)
    )
    accounts_repo.create(
        conn,
        USER,
        NewAccount(name="Card", currency="PLN", opening_balance=900_000, is_liability=True),
    )
    _allocate_from(conn, main.id)
    return main.id


def test_amount_above_free_warns_with_goal_share(conn: sqlite3.Connection) -> None:
    _seed(conn)
    result = _afford(conn, 1_258_366)
    assert result.exceeds_free_balance is True
    assert result.from_goals_minor == 38_347


def test_amount_at_free_balance_does_not_warn(conn: sqlite3.Connection) -> None:
    _seed(conn)
    result = _afford(conn, 1_220_019)
    assert (result.exceeds_free_balance, result.from_goals_minor) == (False, 0)


def test_left_per_day_unchanged_by_allocations(conn: sqlite3.Connection) -> None:
    main = accounts_repo.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=1_500_000)
    )
    before = _afford(conn, 50_000)
    _allocate_from(conn, main.id)
    after = _afford(conn, 50_000)
    assert (after.per_day_minor, after.delta_minor, after.over_minor, after.days_left) == (
        before.per_day_minor,
        before.delta_minor,
        before.over_minor,
        before.days_left,
    )
