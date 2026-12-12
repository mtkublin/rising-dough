"""``services.starter.view``: health, state and feeds from stored data (T-GS14b, S1.1, S1.8, S1.9).

Expected values are derived from ``starter_tuning`` so a retune does not break them.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

import pytest

from budget_planner.domain import starter_tuning as t
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.starter import StarterState
from budget_planner.domain.starter_types import Milestone
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    goals as goals_repo,
    planned as planned_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from budget_planner.services import (
    account_reconcile,
    preferences as preferences_svc,
    starter as starter_svc,
)
from tests.unit.services.conftest import OTHER_ID, OWNER_ID

TODAY = date(2026, 12, 12)
_NOTE = account_reconcile.RECONCILE_SNAPSHOT_NOTE


@dataclass(frozen=True)
class _Settings:
    base_currency: str = "PLN"
    display_timezone: str = "Europe/Warsaw"


_SETTINGS = _Settings()
_CFG = {"base_currency": "PLN", "display_timezone": "Europe/Warsaw"}


def _at(day: date, hour: int = 9) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=UTC)


def _ts(day: date, hour: int = 10) -> str:
    return f"{day.isoformat()}T{hour:02d}:00:00.000Z"


def _round(value: float) -> int:
    return int(value + 0.5)


def _fade(points: int, window: int, age: int) -> float:
    return points * (1 - age / window)


def _band(health: int) -> StarterState:
    assert health < t.RISING_THRESHOLD
    return StarterState.BUBBLY if health >= t.BUBBLY_THRESHOLD else StarterState.SLEEPY


@dataclass(frozen=True)
class _Ids:
    account: int
    expense: int
    income: int


def _user(conn: sqlite3.Connection, user_id: int) -> _Ids:
    conn.execute(
        "INSERT OR IGNORE INTO users (id, name, email, password_hash) VALUES (?, 'u', ?, 'x')",
        (user_id, f"u{user_id}@example.test"),
    )
    account = accounts_repo.create(conn, user_id, NewAccount(name="main", currency="PLN"))
    food = categories_repo.create(
        conn, user_id, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    salary = categories_repo.create(
        conn, user_id, NewCategory(name="Salary", direction=Direction.INCOME)
    )
    return _Ids(account.id, food.id, salary.id)


def _entry(
    conn: sqlite3.Connection, user_id: int, ids: _Ids, day: date, *, income: bool = False
) -> None:
    transactions_repo.create(
        conn,
        user_id,
        NewTransaction(
            operation_date=day,
            category_id=ids.income if income else ids.expense,
            account_id=ids.account,
            amount=5_000 if income else 100,
        ),
    )


def _snapshot(conn: sqlite3.Connection, account_id: int, day: date, note: str = _NOTE) -> None:
    conn.execute(
        "INSERT INTO account_snapshots (account_id, taken_at, balance, note) "
        "VALUES (?, ?, 5000, ?)",
        (account_id, _ts(day), note),
    )


def _allocation(conn: sqlite3.Connection, user_id: int, ids: _Ids, day: date) -> None:
    goal_id = _goal(conn, user_id, "Trip")
    conn.execute(
        "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount, created_at)"
        " VALUES (?, ?, ?, ?, 1000, ?)",
        (user_id, goal_id, ids.account, day.isoformat(), _ts(day)),
    )


def _goal(conn: sqlite3.Connection, user_id: int, name: str, reached: date | None = None) -> int:
    goal = goals_repo.insert_goal(
        conn,
        user_id,
        NewGoal(kind=GoalKind.ENVELOPE, name=name, target_amount=100_000, currency="PLN"),
    )
    if reached is not None:
        conn.execute("UPDATE goals SET first_reached_at = ? WHERE id = ?", (_ts(reached), goal.id))
    return goal.id


def _view(conn: sqlite3.Connection, user_id: int = OWNER_ID) -> starter_svc.StarterOverview:
    return starter_svc.view(conn, user_id, TODAY, _SETTINGS)


def _keys(view: starter_svc.StarterOverview) -> tuple[tuple[str, date | None, bool], ...]:
    return tuple((f.key, f.day, f.ongoing) for f in view.feeds)


def _fresh_account(conn: sqlite3.Connection, user_id: int, name: str) -> int:
    return accounts_repo.create(conn, user_id, NewAccount(name=name, currency="PLN")).id


def test_checkin_today_and_reconcile_yesterday(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    _fresh_account(conn, OWNER_ID, "never checked")  # keeps accounts_in_sync false
    planned_repo.create(
        conn,
        OWNER_ID,
        NewPlannedTransaction(
            operation_date=TODAY - timedelta(days=4),
            category_id=ids.expense,
            account_id=ids.account,
            amount=100,
        ),
    )  # overdue past the 3-day grace: nothing_overdue false
    _entry(conn, OWNER_ID, ids, TODAY)
    _snapshot(conn, ids.account, TODAY - timedelta(days=1))
    view = _view(conn)
    expected = _round(
        _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 0)
        + _fade(t.RECONCILE_POINTS, t.RECONCILE_WINDOW_DAYS, 1)
    )
    assert view.health == expected == 13
    assert view.state is _band(expected)
    assert view.name == "Levi"
    assert _keys(view) == (
        ("checkin", TODAY, False),
        ("reconcile", TODAY - timedelta(days=1), False),
    )
    assert view.has_unseen_feed is True


def test_hidden_starter_computes_the_same_values(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    _entry(conn, OWNER_ID, ids, TODAY)
    shown = _view(conn)
    preferences_svc.set_starter_preferences(conn, OWNER_ID, show=False, name="Pip")
    hidden = _view(conn)
    assert hidden == starter_svc.StarterOverview(
        health=shown.health,
        state=shown.state,
        name="Pip",
        feeds=shown.feeds,
        has_unseen_feed=shown.has_unseen_feed,
    )
    assert hidden.health == _round(
        _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 0) + t.NOTHING_OVERDUE_POINTS
    )


def _record_at(conn: sqlite3.Connection, day: date, hour: int) -> None:
    """Pin the recording time of the ledger entries dated ``day``."""
    conn.execute(
        "UPDATE transactions SET created_at = ? WHERE operation_date = ?",
        (_ts(day, hour), day.isoformat()),
    )


def test_mark_seen_and_same_day_unseen_feeds(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    yesterday = TODAY - timedelta(days=1)
    _entry(conn, OWNER_ID, ids, yesterday)
    _record_at(conn, yesterday, 8)
    assert _view(conn).has_unseen_feed is True  # never looked
    seen_at = _at(TODAY, 12)
    starter_svc.mark_seen(conn, OWNER_ID, seen_at)
    state = starter_repo.get_state(conn, OWNER_ID)
    assert state is not None
    assert state.last_seen_feed_at == seen_at
    assert _view(conn).has_unseen_feed is False
    _entry(conn, OWNER_ID, ids, TODAY)
    _record_at(conn, TODAY, 11)  # same day, recorded before the look
    assert _view(conn).has_unseen_feed is False
    _record_at(conn, TODAY, 13)  # same day, recorded after the look
    assert _view(conn).has_unseen_feed is True


def _return_health(*, silent_for: int | None, conn: sqlite3.Connection, user_id: int) -> int:
    ids = _user(conn, user_id)
    if silent_for is not None:
        _entry(conn, user_id, ids, TODAY - timedelta(days=silent_for))
    _entry(conn, user_id, ids, TODAY)
    return _view(conn, user_id).health


def test_return_after_a_gap_beyond_the_lookback_is_a_comeback(conn: sqlite3.Connection) -> None:
    gap = starter_svc.VIEW_LOOKBACK_DAYS + 15
    health = _return_health(silent_for=gap, conn=conn, user_id=OWNER_ID)
    assert health == _round(
        _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 0) * t.COMEBACK_MULTIPLIER
        + t.NOTHING_OVERDUE_POINTS
    )


def test_return_after_a_short_gap_or_never_active_is_no_comeback(
    conn: sqlite3.Connection,
) -> None:
    short = t.COMEBACK_GAP_DAYS - 1
    expected_short = _round(
        _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, short)
        + _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 0)
        + t.NOTHING_OVERDUE_POINTS
    )
    assert _return_health(silent_for=short, conn=conn, user_id=OWNER_ID) == expected_short
    first_ever = _return_health(silent_for=None, conn=conn, user_id=OTHER_ID)
    assert first_ever == _round(t.CHECKIN_POINTS + t.NOTHING_OVERDUE_POINTS)


def test_gap_detection_counts_old_checkins_and_ignores_other_users(
    conn: sqlite3.Connection,
) -> None:
    mine = _user(conn, OWNER_ID)
    theirs = _user(conn, OTHER_ID)
    old = TODAY - timedelta(days=starter_svc.VIEW_LOOKBACK_DAYS + 15)
    _entry(conn, OTHER_ID, theirs, old)  # only the other user was active back then
    _entry(conn, OWNER_ID, mine, TODAY)
    assert _view(conn).health == _round(t.CHECKIN_POINTS + t.NOTHING_OVERDUE_POINTS)
    _entry(conn, OWNER_ID, mine, old - timedelta(days=1))
    starter_repo.insert_checkin(conn, OWNER_ID, old)  # a recorded check-in day counts too
    assert _view(conn).health == _round(
        t.CHECKIN_POINTS * t.COMEBACK_MULTIPLIER + t.NOTHING_OVERDUE_POINTS
    )


def test_state_signals_true_and_false(conn: sqlite3.Connection) -> None:
    empty = _view(conn)
    assert (empty.health, empty.state) == (t.NOTHING_OVERDUE_POINTS, StarterState.DORMANT)
    assert _keys(empty) == (("nothing_overdue", None, True),)  # no accounts: not in sync
    ids = _user(conn, OWNER_ID)
    stale = TODAY - timedelta(days=31)
    _snapshot(conn, ids.account, stale, note="manual")
    assert [k for k, *_ in _keys(_view(conn))] == ["nothing_overdue"]
    _snapshot(conn, ids.account, TODAY - timedelta(days=30), note="manual")
    synced = _view(conn)
    assert _keys(synced) == (
        ("accounts_in_sync", None, True),
        ("nothing_overdue", None, True),
    )
    assert synced.health == t.ACCOUNTS_IN_SYNC_POINTS + t.NOTHING_OVERDUE_POINTS
    assert synced.state is StarterState.DORMANT  # signals alone never wake the starter
    liability = accounts_repo.create(
        conn, OWNER_ID, NewAccount(name="card", currency="PLN", is_liability=True)
    )
    assert liability.id > 0
    assert _keys(_view(conn))[0] == ("accounts_in_sync", None, True)  # liabilities are ignored
    _fresh_account(conn, OWNER_ID, "never checked")
    assert [k for k, *_ in _keys(_view(conn))] == ["nothing_overdue"]


def test_overdue_grace_is_three_days(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)

    def plan(days_ago: int) -> None:
        planned_repo.create(
            conn,
            OWNER_ID,
            NewPlannedTransaction(
                operation_date=TODAY - timedelta(days=days_ago),
                category_id=ids.expense,
                account_id=ids.account,
                amount=100,
            ),
        )

    plan(3)
    assert [k for k, *_ in _keys(_view(conn))] == ["nothing_overdue"]
    plan(4)
    assert _keys(_view(conn)) == ()


def test_every_event_kind_from_stored_data(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    launch = TODAY - timedelta(days=11)
    starter_svc.sync_milestones(conn, OWNER_ID, _at(launch), **_CFG)  # retro launch + welcome
    d = timedelta
    # closed November: budgeted, covered on 17 of 30 days, net worth up
    budgets_repo.set_default(
        conn, OWNER_ID, NewBudgetDefault(category_id=ids.expense, amount=100_000)
    )
    for n in range(1, 17):
        _entry(conn, OWNER_ID, ids, date(2026, 11, n))
    _entry(conn, OWNER_ID, ids, date(2026, 11, 20), income=True)
    _entry(conn, OWNER_ID, ids, TODAY - d(days=2))  # check-in
    _allocation(conn, OWNER_ID, ids, TODAY - d(days=3))  # saving week
    _snapshot(conn, ids.account, TODAY - d(days=4))  # reconcile
    _goal(conn, OWNER_ID, "Laptop", reached=TODAY - d(days=5))  # goal reached (after launch)
    starter_svc.sync_milestones(conn, OWNER_ID, _at(TODAY - d(days=6)), **_CFG)  # setup unlocks
    starter_repo.insert_milestone_once(
        conn, OWNER_ID, Milestone.FIRST_NO_SPEND_CHECKIN, _at(TODAY - d(days=7)), retro=False
    )  # achievement
    view = _view(conn)
    kinds = {f.key: f.day for f in view.feeds if not f.ongoing}
    assert launch < TODAY - timedelta(days=t.WELCOME_WINDOW_DAYS)  # the welcome has faded
    assert kinds == {
        "checkin": TODAY - d(days=2),
        "saving_week": TODAY - d(days=3),
        "reconcile": TODAY - d(days=4),
        "goal_reached": TODAY - d(days=5),
        "setup": TODAY - d(days=6),
        "achievement": TODAY - d(days=7),
        "budget": date(2026, 11, 30),
        "networth": date(2026, 11, 30),
    }
    days = [f.day for f in view.feeds if f.day is not None]
    assert days == sorted(days, reverse=True)
    assert all(f.ongoing for f in view.feeds[: len(view.feeds) - len(days)])


def test_event_points_sum_to_the_health(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    starter_svc.sync_milestones(conn, OWNER_ID, _at(TODAY - timedelta(days=30)), **_CFG)
    _goal(conn, OWNER_ID, "Laptop", reached=TODAY - timedelta(days=5))
    _allocation(conn, OWNER_ID, ids, TODAY - timedelta(days=3))
    starter_repo.insert_milestone_once(
        conn,
        OWNER_ID,
        Milestone.FIRST_NO_SPEND_CHECKIN,
        _at(TODAY - timedelta(days=7)),
        retro=False,
    )
    starter_repo.insert_milestone_once(
        conn, OWNER_ID, Milestone.FIRST_ENTRY, _at(TODAY - timedelta(days=6)), retro=False
    )
    view = _view(conn)
    expected = (
        _fade(t.GOAL_FIRST_POINTS, t.GOAL_WINDOW_DAYS, 5)
        + _fade(t.SAVING_WEEK_POINTS, t.SAVING_WEEK_WINDOW_DAYS, 3)
        + _fade(t.ACHIEVEMENT_POINTS, t.ACHIEVEMENT_WINDOW_DAYS, 7)
        + _fade(t.SETUP_POINTS, t.SETUP_WINDOW_DAYS, 6)
        + t.NOTHING_OVERDUE_POINTS
    )
    assert view.health == min(100, _round(expected))
    assert [f.key for f in view.feeds if not f.ongoing] == [
        "saving_week",
        "goal_reached",
        "setup",
        "achievement",
    ]


def test_closed_period_within_budget_and_net_worth_growth(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    budgets_repo.set_default(
        conn, OWNER_ID, NewBudgetDefault(category_id=ids.expense, amount=100_000)
    )
    for n in range(1, 17):
        _entry(conn, OWNER_ID, ids, date(2026, 11, n))
    _entry(conn, OWNER_ID, ids, date(2026, 11, 20), income=True)
    view = _view(conn)
    age = (TODAY - date(2026, 11, 30)).days
    assert _keys(view) == (
        ("nothing_overdue", None, True),
        ("budget", date(2026, 11, 30), False),
        ("networth", date(2026, 11, 30), False),
    )
    # the last entry (20 Nov) is 10 days before the period end: a comeback, so x1.5
    boosted = (
        _fade(t.BUDGET_POINTS, t.BUDGET_WINDOW_DAYS, age)
        + _fade(t.NETWORTH_POINTS, t.NETWORTH_WINDOW_DAYS, age)
    ) * t.COMEBACK_MULTIPLIER
    assert view.health == _round(boosted + t.NOTHING_OVERDUE_POINTS)


def test_period_over_budget_or_without_coverage_gives_no_event(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    budgets_repo.set_default(conn, OWNER_ID, NewBudgetDefault(category_id=ids.expense, amount=500))
    for n in range(1, 17):  # 1 600 spent against a budget of 500
        _entry(conn, OWNER_ID, ids, date(2026, 11, n))
    assert "budget" not in {f.key for f in _view(conn).feeds}
    other = _user(conn, OTHER_ID)
    budgets_repo.set_default(
        conn, OTHER_ID, NewBudgetDefault(category_id=other.expense, amount=100_000)
    )
    _entry(conn, OTHER_ID, other, date(2026, 11, 3))  # 1 of 30 days covered
    assert "budget" not in {f.key for f in _view(conn, OTHER_ID).feeds}


def test_comeback_multiplier_window(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    before = TODAY - timedelta(days=t.COMEBACK_GAP_DAYS + 8)
    first_back = TODAY - timedelta(days=5)
    second = TODAY - timedelta(days=3)
    for day in (before, first_back, second):
        _entry(conn, OWNER_ID, ids, day)
    boosted = (
        _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 5)
        + _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 3)
    ) * t.COMEBACK_MULTIPLIER
    assert _view(conn).health == _round(boosted + t.NOTHING_OVERDUE_POINTS)

    plain = _user(conn, OTHER_ID)
    for day in (first_back - timedelta(days=1), first_back, second):  # no gap before
        _entry(conn, OTHER_ID, plain, day)
    unboosted = (
        _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 6)
        + _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 5)
        + _fade(t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS, 3)
    )
    assert _view(conn, OTHER_ID).health == _round(unboosted + t.NOTHING_OVERDUE_POINTS)


def test_backfilled_checkin_older_than_the_window_contributes_nothing(
    conn: sqlite3.Connection,
) -> None:
    ids = _user(conn, OWNER_ID)
    old = TODAY - timedelta(days=t.CHECKIN_WINDOW_DAYS + 3)
    _entry(conn, OWNER_ID, ids, old - timedelta(days=1))
    starter_repo.insert_checkin(conn, OWNER_ID, old)  # recorded now, dated 10 days ago
    _entry(conn, OWNER_ID, ids, TODAY - timedelta(days=60))  # beyond the 45 day lookback
    view = _view(conn)
    assert _keys(view) == (("nothing_overdue", None, True),)
    assert view.health == t.NOTHING_OVERDUE_POINTS


def test_launch_milestones_are_retro_and_the_welcome_feeds(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    _entry(conn, OWNER_ID, ids, TODAY - timedelta(days=20))
    _goal(conn, OWNER_ID, "Old", reached=TODAY - timedelta(days=2))
    starter_svc.sync_milestones(conn, OWNER_ID, _at(TODAY), **_CFG)
    view = _view(conn)
    assert _keys(view) == (
        ("nothing_overdue", None, True),
        ("welcome", TODAY, False),
    )
    assert view.health == _round(t.WELCOME_POINTS + t.NOTHING_OVERDUE_POINTS)
    assert view.state is StarterState.SLEEPY


def test_first_goal_reached_after_launch_is_the_first(conn: sqlite3.Connection) -> None:
    _user(conn, OWNER_ID)
    starter_svc.sync_milestones(conn, OWNER_ID, _at(TODAY - timedelta(days=20)), **_CFG)
    _goal(conn, OWNER_ID, "Laptop", reached=TODAY - timedelta(days=4))
    _goal(conn, OWNER_ID, "Trip", reached=TODAY - timedelta(days=1))
    view = _view(conn)
    assert [f.key for f in view.feeds if not f.ongoing] == ["goal_reached", "goal_reached"]
    assert view.health == _round(
        _fade(t.GOAL_FIRST_POINTS, t.GOAL_WINDOW_DAYS, 4)
        + _fade(t.GOAL_LATER_POINTS, t.GOAL_WINDOW_DAYS, 1)
        + t.NOTHING_OVERDUE_POINTS
    )


def test_the_other_users_data_is_absent(conn: sqlite3.Connection) -> None:
    mine = _user(conn, OWNER_ID)
    theirs = _user(conn, OTHER_ID)
    _entry(conn, OTHER_ID, theirs, TODAY)
    _snapshot(conn, theirs.account, TODAY - timedelta(days=1))
    _allocation(conn, OTHER_ID, theirs, TODAY - timedelta(days=2))
    starter_svc.sync_milestones(conn, OTHER_ID, _at(TODAY), **_CFG)
    assert mine.account > 0
    assert _keys(_view(conn)) == (("nothing_overdue", None, True),)
    assert _view(conn).health == t.NOTHING_OVERDUE_POINTS
    assert {f.key for f in _view(conn, OTHER_ID).feeds if not f.ongoing} == {
        "checkin",
        "reconcile",
        "saving_week",
        "welcome",
    }


def test_event_reads_start_at_today_minus_45_days(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    _user(conn, OWNER_ID)
    since = TODAY - timedelta(days=starter_svc.VIEW_LOOKBACK_DAYS)
    seen: dict[str, list[date | None]] = {}

    def spy(name: str, position: int) -> None:
        original = getattr(starter_repo, name)

        def wrapper(*args: object, **kwargs: object) -> object:
            seen.setdefault(name, []).append(args[position])  # type: ignore[arg-type]  # test spy
            return original(*args, **kwargs)

        monkeypatch.setattr(starter_repo, name, wrapper)

    spy("list_allocation_rows", 2)
    spy("list_reconcile_rows", 3)
    spy("list_ledger_days", 2)
    spy("list_checkins", 2)
    _view(conn)
    assert since == date(2026, 10, 28)
    assert seen["list_allocation_rows"] == [since]
    assert seen["list_reconcile_rows"] == [since]
    # the feed read, then the coverage read from the start of the first period reaching in
    assert seen["list_ledger_days"] == [since, date(2026, 10, 1)]
    assert seen["list_checkins"] == [since, date(2026, 10, 1)]
