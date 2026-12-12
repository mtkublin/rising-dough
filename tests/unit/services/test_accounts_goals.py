"""Allocated / free / over-allocated per account and unbacked goals (T-GS04d, G1.5, G1.11)."""

from __future__ import annotations

import sqlite3
from datetime import date

from budget_planner.clock import DEFAULT_DISPLAY_TIMEZONE
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import Goal, GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts as accounts_repo, goal_allocations as alloc_repo
from budget_planner.services import (
    accounts as accounts_svc,
    analytics,
    balance,
    forecast,
    fx as fx_svc,
    goal_views,
    goals,
)

USER = 1
OTHER = 2
TODAY = date(2026, 12, 11)
SETTINGS = Settings(_env_file=None)


def _goal(conn: sqlite3.Connection, name: str, user_id: int = USER) -> Goal:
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
        today=TODAY,
    )


def _allocate(conn: sqlite3.Connection, goal: Goal, account_id: int, amount: int) -> None:
    alloc_repo.insert(
        conn,
        goal.user_id,
        NewGoalAllocation(goal_id=goal.id, account_id=account_id, op_date=TODAY, amount=amount),
    )


def _account(
    conn: sqlite3.Connection, name: str, balance_minor: int, *, liability: bool = False
) -> int:
    return accounts_repo.create(
        conn,
        USER,
        NewAccount(
            name=name, currency="PLN", opening_balance=balance_minor, is_liability=liability
        ),
    ).id


def test_figures_per_asset_account_and_none_for_liability(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER,))
    main = _account(conn, "Main", 500_000)
    card = _account(conn, "Card", 30_000, liability=True)
    idle = _account(conn, "Idle", 1_000)
    trip = _goal(conn, "Trip")
    home = _goal(conn, "Home")
    _allocate(conn, trip, main, 200_000)
    _allocate(conn, home, main, 50_000)
    _allocate(conn, home, main, -10_000)
    other_acc = accounts_repo.create(
        conn, OTHER, NewAccount(name="Theirs", currency="PLN", opening_balance=9_999)
    ).id
    _allocate(conn, _goal(conn, "Theirs", OTHER), other_acc, 9_000)

    figures = accounts_svc.goal_figures(conn, USER)

    assert set(figures) == {main, idle}
    assert card not in figures
    assert figures[main] == accounts_svc.AccountGoalFigures(
        account_id=main,
        allocated_minor=240_000,
        free_minor=260_000,
        over_allocated_by_minor=0,
        goal_names=("Trip", "Home"),
    )
    assert (figures[idle].allocated_minor, figures[idle].free_minor) == (0, 1_000)
    assert figures[idle].goal_names == ()


def test_over_allocated_and_unbacked_goal(conn: sqlite3.Connection) -> None:
    main = _account(conn, "Main", 100_000)
    other_acc = _account(conn, "Other", 100_000)
    trip = _goal(conn, "Trip")
    home = _goal(conn, "Home")
    _allocate(conn, trip, main, 80_000)
    _allocate(conn, home, other_acc, 10_000)
    # Spending below the allocations: nothing is shrunk, the account is flagged.
    conn.execute("UPDATE accounts SET opening_balance = 50000 WHERE id = ?", (main,))

    fig = accounts_svc.goal_figures(conn, USER)[main]

    assert (fig.allocated_minor, fig.free_minor, fig.over_allocated_by_minor) == (
        80_000,
        -30_000,
        30_000,
    )
    overview = goal_views.goals_overview(conn, USER, TODAY, SETTINGS)
    by_name = {v.goal.name: v.unbacked for v in overview.live}
    assert by_name == {"Trip": True, "Home": False}
    assert [a.amount for a in alloc_repo.list_for_account(conn, USER, main)] == [80_000]


def test_allocations_leave_balance_forecast_analytics_identical(conn: sqlite3.Connection) -> None:
    main = _account(conn, "Main", 500_000)
    fx = fx_svc.converter_for(conn, SETTINGS, TODAY)

    def snapshot() -> tuple[object, ...]:
        return (
            balance.derive_balance(conn, USER, main),
            repr(
                forecast.forecast(
                    conn, USER, fx, TODAY, 30, display_timezone=DEFAULT_DISPLAY_TIMEZONE
                )
            ),
            repr(forecast.monthly_for_settings(conn, USER, SETTINGS, TODAY, 6)),
            repr(analytics.bundle(conn, USER, fx, today=TODAY)),
        )

    before = snapshot()
    _allocate(conn, _goal(conn, "Trip"), main, 123_456)
    assert snapshot() == before


def test_overdrawn_asset_without_allocation_is_not_over_allocated(conn: sqlite3.Connection) -> None:
    overdrawn = _account(conn, "Overdrawn", -66_011)

    fig = accounts_svc.goal_figures(conn, USER)[overdrawn]

    assert (fig.allocated_minor, fig.free_minor, fig.over_allocated_by_minor) == (
        0,
        -66_011,
        0,
    )


def test_loaded_balances_give_the_same_figures(conn: sqlite3.Connection) -> None:
    main = _account(conn, "Main", 100_000)
    _allocate(conn, _goal(conn, "Trip"), main, 120_000)

    plain = accounts_svc.goal_figures(conn, USER)
    loaded = accounts_svc.goal_figures(conn, USER, loaded={main: 100_000})

    assert loaded == plain
    assert (loaded[main].free_minor, loaded[main].over_allocated_by_minor) == (-20_000, 20_000)
