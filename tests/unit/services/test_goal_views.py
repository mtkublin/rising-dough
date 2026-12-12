"""Goal view models on the handoff sample data (T-GS04c, G1.6, G1.7, G1.9, ADR-0139)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goal_projection import ProjectionStatus
from budget_planner.domain.goals import Goal, GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts, goal_allocations, goals as goals_repo
from budget_planner.services import goal_views, goals

USER = 1
OTHER = 2
TODAY = date(2026, 12, 11)
SETTINGS = Settings(_env_file=None)


def _goal(
    conn: sqlite3.Connection,
    name: str,
    target: int,
    *,
    user_id: int = USER,
    kind: GoalKind = GoalKind.ENVELOPE,
    deadline: date | None = None,
) -> Goal:
    return goals.create_goal(
        conn,
        user_id,
        kind=kind,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=deadline,
        color=None,
        note=None,
        today=TODAY,
    )


def _allocate(
    conn: sqlite3.Connection, goal: Goal, account_id: int, amount: int, day: date = TODAY
) -> None:
    goal_allocations.insert(
        conn,
        goal.user_id,
        NewGoalAllocation(goal_id=goal.id, account_id=account_id, op_date=day, amount=amount),
    )


@pytest.fixture
def sample(conn: sqlite3.Connection) -> dict[str, Goal]:
    """Handoff sample: 71 400.00 PLN net worth, 25 000.00 PLN set aside over three goals."""
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER,))
    pln = accounts.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=7_140_000)
    )
    vacation = _goal(conn, "Vacation", 800_000, deadline=date(2027, 6, 30))
    emergency = _goal(conn, "Emergency fund", 2_000_000)
    laptop = _goal(conn, "New laptop", 600_000)
    networth = _goal(
        conn, "Net worth", 10_000_000, kind=GoalKind.NET_WORTH, deadline=date(2027, 12, 11)
    )
    _allocate(conn, vacation, pln.id, 930_000, date(2026, 11, 20))
    _allocate(conn, emergency, pln.id, 1_200_000, date(2026, 10, 20))
    _allocate(conn, laptop, pln.id, 370_000, date(2026, 12, 1))
    return {"vacation": vacation, "emergency": emergency, "laptop": laptop, "networth": networth}


def test_overview_values(conn: sqlite3.Connection, sample: dict[str, Goal]) -> None:
    out = goal_views.goals_overview(conn, USER, TODAY, SETTINGS)
    assert [v.goal.name for v in out.live] == [
        "Vacation",
        "Emergency fund",
        "New laptop",
        "Net worth",
    ]
    vacation, emergency, laptop, networth = out.live
    assert (vacation.progress, vacation.percent, vacation.is_reached) == (930_000, 116, True)
    assert vacation.status is ProjectionStatus.REACHED
    assert (emergency.progress, emergency.percent, emergency.is_reached) == (1_200_000, 60, False)
    assert emergency.remaining == 800_000
    assert (laptop.progress, laptop.percent, laptop.remaining) == (370_000, 61, 230_000)
    assert (networth.progress, networth.percent) == (7_140_000, 71)
    assert networth.projected == 7_140_000
    assert networth.status is ProjectionStatus.BEHIND
    # 365 days left: 2_860_000 * 1461 / (48 * 365) = 238496.58 -> 238497
    assert networth.monthly_gap == 238_497
    assert out.set_aside_base == 2_500_000
    assert out.base_currency == "PLN"
    assert out.archived == ()


def test_today_card_top_three_and_total(conn: sqlite3.Connection, sample: dict[str, Goal]) -> None:
    out = goal_views.today_goals(conn, USER, TODAY, SETTINGS)
    assert [v.goal.name for v in out.goals] == ["Vacation", "Emergency fund", "New laptop"]
    assert (out.total_live, out.set_aside_base) == (4, 2_500_000)


def test_detail_breakdown_history_and_other_user(
    conn: sqlite3.Connection, sample: dict[str, Goal]
) -> None:
    main = accounts.list_all(conn, USER)[0]
    vacation = sample["vacation"]
    _allocate(conn, vacation, main.id, -30_000, date(2026, 12, 5))
    detail = goal_views.goal_detail(conn, USER, vacation.id, TODAY, SETTINGS)
    assert detail is not None
    assert detail.view.progress == 900_000
    assert [(s.account_id, s.amount, s.amount_goal_ccy) for s in detail.breakdown] == [
        (main.id, 900_000, 900_000)
    ]
    assert [a.amount for a in detail.history] == [-30_000, 930_000]
    assert goal_views.goal_detail(conn, OTHER, vacation.id, TODAY, SETTINGS) is None
    assert goal_views.goals_overview(conn, OTHER, TODAY, SETTINGS).live == ()


def test_envelope_projection_with_deadline(conn: sqlite3.Connection) -> None:
    acct = accounts.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=1_000_000)
    )
    trip = _goal(conn, "Trip", 600_000, deadline=date(2027, 3, 31))
    _allocate(conn, trip, acct.id, 300_000, date(2026, 11, 15))
    view = goal_views.goals_overview(conn, USER, TODAY, SETTINGS).live[0]
    assert view.remaining == 300_000
    # 110 days left: 300000 * 1461 / (48 * 110) = 83011.36
    assert view.required_per_month == 83_011
    assert view.pace == 100_000  # 300 000 over the last 90 days, per 30 days
    assert view.status is ProjectionStatus.ON_TRACK


def test_missing_fx_rate_is_left_out_not_a_500(conn: sqlite3.Connection) -> None:
    pln = accounts.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=100_000)
    )
    eur = accounts.create(
        conn, USER, NewAccount(name="Euro", currency="EUR", opening_balance=50_000)
    )
    trip = _goal(conn, "Trip", 80_000)
    _allocate(conn, trip, pln.id, 60_000)
    _allocate(conn, trip, eur.id, 20_000)
    view = goal_views.goals_overview(conn, USER, TODAY, SETTINGS).live[0]
    assert view.progress == 60_000  # EUR part counts 0, never as native PLN
    assert view.unconverted_ccys == ("EUR",)
    assert goals_repo.get_goal(conn, USER, trip.id) is not None
    _goal(conn, "Net worth", 1_000_000, kind=GoalKind.NET_WORTH, deadline=date(2027, 6, 30))
    nw = goal_views.goals_overview(conn, USER, TODAY, SETTINGS).live[1]
    assert (nw.progress, nw.projected, nw.monthly_gap) == (100_000, None, None)
    assert nw.unconverted_ccys == ("EUR",)
    assert goal_views.today_goals(conn, USER, TODAY, SETTINGS).set_aside_base == 60_000


def test_goals_on_one_over_allocated_account_each_carry_the_overshoot(
    conn: sqlite3.Connection,
) -> None:
    main = accounts.create(
        conn, USER, NewAccount(name="mBank Savings", currency="PLN", opening_balance=100_000)
    )
    sofa = _goal(conn, "Sofa", 1_000_000)
    desk = _goal(conn, "Desk", 200_000)
    _allocate(conn, sofa, main.id, 80_000)
    _allocate(conn, desk, main.id, 50_000)
    live = {v.goal.name: v for v in goal_views.goals_overview(conn, USER, TODAY, SETTINGS).live}
    for view in live.values():
        assert view.unbacked is True
        assert view.unbacked_amount == 30_000
        assert [(o.name, o.currency, o.over_by) for o in view.over_accounts] == [
            ("mBank Savings", "PLN", 30_000)
        ]


def test_a_backed_goal_has_no_unbacked_amount(conn: sqlite3.Connection) -> None:
    main = accounts.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=100_000)
    )
    sofa = _goal(conn, "Sofa", 1_000_000)
    _allocate(conn, sofa, main.id, 80_000)
    view = goal_views.goals_overview(conn, USER, TODAY, SETTINGS).live[0]
    assert (view.unbacked, view.unbacked_amount, view.over_accounts) == (False, 0, ())
