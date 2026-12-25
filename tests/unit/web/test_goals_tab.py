"""Plan > Goals tab view model on the handoff sample (T-GS06c, G1.9; services.goal_views values)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import Goal, GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts, goal_allocations
from budget_planner.services import goal_views as goal_service, goals
from budget_planner.web import goal_views

USER = 1
TODAY = date(2026, 12, 11)
SETTINGS = Settings(_env_file=None)


def _goal(
    conn: sqlite3.Connection,
    name: str,
    target: int,
    *,
    kind: GoalKind = GoalKind.ENVELOPE,
    deadline: date | None = None,
    color: str | None = None,
) -> Goal:
    return goals.create_goal(
        conn,
        USER,
        kind=kind,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=deadline,
        color=color,
        note=None,
        today=TODAY,
    )


def _allocate(
    conn: sqlite3.Connection, goal: Goal, account_id: int, amount: int, day: date
) -> None:
    goal_allocations.insert(
        conn,
        USER,
        NewGoalAllocation(goal_id=goal.id, account_id=account_id, op_date=day, amount=amount),
    )


@pytest.fixture
def tab(conn: sqlite3.Connection) -> goal_views.GoalsTabView:
    """Vacation reached, Emergency fund with a pace, a behind laptop, net worth, 1 archived."""
    main = accounts.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=7_140_000)
    )
    vacation = _goal(conn, "Vacation", 800_000, deadline=date(2027, 6, 30), color="orange")
    emergency = _goal(conn, "Emergency fund", 2_000_000, color="teal")
    laptop = _goal(conn, "New laptop", 600_000, deadline=date(2027, 2, 28), color="indigo")
    _goal(conn, "Net worth", 10_000_000, kind=GoalKind.NET_WORTH, deadline=date(2027, 12, 11))
    old = _goal(conn, "Old bike", 400_000)
    _allocate(conn, vacation, main.id, 930_000, date(2026, 11, 20))
    _allocate(conn, emergency, main.id, 1_200_000, date(2026, 10, 20))
    _allocate(conn, laptop, main.id, 120_000, date(2026, 12, 1))
    goals.archive_goal(conn, USER, old.id, TODAY)
    return goal_views.goals_tab(goal_service.goals_overview(conn, USER, TODAY, SETTINGS))


def _row(tab: goal_views.GoalsTabView, name: str) -> goal_views.GoalRow:
    return next(r for r in (*tab.live, *tab.archived) if r.name == name)


def test_rows_follow_the_goal_order(tab: goal_views.GoalsTabView) -> None:
    assert [r.name for r in tab.live] == ["Vacation", "Emergency fund", "New laptop", "Net worth"]
    assert [r.name for r in tab.archived] == ["Old bike"]


def test_reached_goal_shows_percent_and_over_target(tab: goal_views.GoalsTabView) -> None:
    vacation = _row(tab, "Vacation")
    assert (vacation.saved, vacation.target, vacation.percent) == ("9,300.00", "8,000.00", "116%")
    assert vacation.status_main == "✓ reached"
    assert vacation.status_detail == "1,300.00 over target · release it any time"
    assert (vacation.bar_fill, vacation.bar_rest, vacation.reached) == ("█" * 10, "", True)
    assert vacation.bar_label == "116 percent saved, target reached"
    assert vacation.kind_line == "envelope · by 30 jun 2027"
    assert vacation.color == "orange"


def test_behind_envelope_states_the_required_monthly_saving(
    tab: goal_views.GoalsTabView, conn: sqlite3.Connection
) -> None:
    laptop = _row(tab, "New laptop")
    service = next(
        v
        for v in goal_service.goals_overview(conn, USER, TODAY, SETTINGS).live
        if v.goal.name == "New laptop"
    )
    assert service.required_per_month == 184_937
    assert (laptop.saved, laptop.target, laptop.percent) == ("1,200.00", "6,000.00", "20%")
    assert laptop.status_main == "◐ behind"
    assert laptop.status_detail == "save about 1,849.37 a month to make it"
    assert (laptop.bar_fill, laptop.bar_rest) == ("██", "░" * 8)


def test_envelope_without_deadline_shows_eta_and_pace(tab: goal_views.GoalsTabView) -> None:
    emergency = _row(tab, "Emergency fund")
    assert emergency.kind_line == "envelope · no deadline"
    assert emergency.status_main == "→ about feb 2027"
    assert emergency.status_detail == "at your recent pace, ~4,000.00 a month"


def test_net_worth_goal_reads_the_forecast_gap(tab: goal_views.GoalsTabView) -> None:
    networth = _row(tab, "Net worth")
    assert networth.kind_line == "net worth · by 11 dec 2027"
    assert (networth.saved, networth.target, networth.percent) == (
        "71,400.00",
        "100,000.00",
        "71%",
    )
    assert networth.status_main == "◐ behind"
    assert networth.status_detail == "about 2,384.97 more a month makes it"


def test_hero_figure_and_note(tab: goal_views.GoalsTabView) -> None:
    assert tab.set_aside_base == 2_250_000
    assert tab.base_currency == "PLN"
    assert tab.hero_note == (
        "4 goals · 3 envelopes · 1 reached · net worth 71,400.00 of 100,000.00"
    )


def test_archived_row_says_it_was_set_down(
    tab: goal_views.GoalsTabView, conn: sqlite3.Connection
) -> None:
    old = _row(tab, "Old bike")
    assert old.status_main == "○ set down · money released"
    stamped = goal_service.goals_overview(conn, USER, TODAY, SETTINGS).archived[0].goal.archived_at
    assert stamped is not None
    assert old.kind_line == f"envelope · archived {stamped.day} {stamped:%b %Y}".lower()
    assert [i.get("label") for i in old.menu_items] == ["bring back", "delete"]
    assert old.menu_items[0]["hx_post"] == f"/goals/{old.id}/unarchive"


def test_menu_items_follow_the_spec_and_disable_the_ends(tab: goal_views.GoalsTabView) -> None:
    first, last = tab.live[0], tab.live[-1]
    labels = [i.get("label", "—") for i in first.menu_items]
    assert labels == [
        "edit", "set aside", "release", "—", "move up", "move down", "—", "archive", "delete",
    ]  # fmt: skip
    assert first.menu_items[4] == {"label": "move up", "disabled": True}
    assert first.menu_items[5]["hx_post"] == "/goals/order"
    swapped = [tab.live[1].id, tab.live[0].id, tab.live[2].id, tab.live[3].id]
    assert first.menu_items[5]["hx_vals"] == '{"order": "' + ",".join(map(str, swapped)) + '"}'
    # a net-worth goal has no allocate / release, and move down is disabled on the last row
    assert [i.get("label", "—") for i in last.menu_items] == [
        "edit", "—", "move up", "move down", "—", "archive", "delete",
    ]  # fmt: skip
    assert last.menu_items[3] == {"label": "move down", "disabled": True}
    assert first.menu_items[-1]["danger"] is True
    assert (first.menu_title, first.menu_sub) == ("Vacation", "envelope · 9,300.00 of 8,000.00 PLN")


def test_no_goals_yet(conn: sqlite3.Connection) -> None:
    view = goal_views.goals_tab(goal_service.goals_overview(conn, USER, TODAY, SETTINGS))
    assert (view.hero_note, view.set_aside_base, view.live, view.archived) == (
        "no goals yet",
        0,
        (),
        (),
    )


def test_one_goal_with_nothing_set_aside(conn: sqlite3.Connection) -> None:
    _goal(conn, "Emergency fund", 2_000_000)
    view = goal_views.goals_tab(goal_service.goals_overview(conn, USER, TODAY, SETTINGS))
    assert view.hero_note == "1 goal · nothing set aside yet"
    row = view.live[0]
    assert (row.saved, row.percent) == ("0.00", "0%")
    assert (row.status_main, row.status_detail) == (
        "○ ready when you are",
        "set money aside from an account to start",
    )


def test_unbacked_goal_names_the_account_and_marks_the_bar(conn: sqlite3.Connection) -> None:
    main = accounts.create(
        conn, USER, NewAccount(name="mBank Savings", currency="PLN", opening_balance=300_000)
    )
    sofa = _goal(conn, "Sofa", 1_000_000)
    desk = _goal(conn, "Desk", 400_000)
    _allocate(conn, sofa, main.id, 600_000, TODAY)
    _allocate(conn, desk, main.id, 0 + 100_000, TODAY)
    view = goal_views.goals_tab(goal_service.goals_overview(conn, USER, TODAY, SETTINGS))
    rows = {r.name: r for r in view.live}
    # 7,000.00 allocated on 3,000.00: over-allocated by 4,000.00
    assert rows["Sofa"].status_main == "▲ 4,000.00 unbacked ▒"
    assert rows["Sofa"].status_detail == (
        "mBank Savings has 4,000.00 more set aside than it holds · release or top up"
    )
    assert (rows["Sofa"].bar_fill, rows["Sofa"].bar_warn, rows["Sofa"].bar_rest) == (
        "██",
        "▒▒▒▒",
        "░" * 4,
    )
    assert rows["Sofa"].bar_label == "60 percent saved, 4,000.00 unbacked"
    assert rows["Desk"].status_main == "▲ 1,000.00 unbacked ▒"
    assert rows["Desk"].status_detail == (
        "mBank Savings has 4,000.00 more set aside than it holds · release or top up"
    )
