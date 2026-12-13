"""Milestone sync and the starter launch (T-GS14; requirements S1.5, S1.6): exact rows and dates."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.starter import FeedEvent, FeedKind
from budget_planner.domain.starter_events import welcome_event
from budget_planner.domain.starter_types import Milestone
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    goals as goals_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from budget_planner.services import starter as starter_svc
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_NOW = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
_CFG = {"base_currency": "PLN", "display_timezone": "Europe/Warsaw"}
_LATER = datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
_CREATED = "2026-03-04T08:30:00.000Z"
_CREATED_DT = datetime(2026, 3, 4, 8, 30, tzinfo=UTC)
_SETUP = {
    Milestone.FIRST_ACCOUNT,
    Milestone.FIRST_CATEGORY,
    Milestone.FIRST_ENTRY,
    Milestone.FIRST_RECURRING_RULE,
    Milestone.FIRST_PLANNED_PAYMENT,
    Milestone.FIRST_BUDGET,
}


def _backdate(conn: sqlite3.Connection, user_id: int) -> None:
    """Give every source row of the user the same original creation instant."""
    for table in (
        "accounts",
        "categories",
        "transactions",
        "recurring_rules",
        "planned_transactions",
        "budget_defaults",
    ):
        conn.execute(f"UPDATE {table} SET created_at = ? WHERE user_id = ?", (_CREATED, user_id))  # noqa: S608 - fixed table names, test only


def _rows(conn: sqlite3.Connection, user_id: int) -> dict[Milestone, tuple[datetime, bool]]:
    return {
        m.milestone: (m.unlocked_at, m.retro) for m in starter_repo.list_milestones(conn, user_id)
    }


def test_launch_unlocks_satisfied_milestones_retro_with_original_dates(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    _backdate(conn, OWNER_ID)
    result = starter_svc.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    assert result.launched is True
    assert set(result.unlocked) == _SETUP
    assert _rows(conn, OWNER_ID) == dict.fromkeys(_SETUP, (_CREATED_DT, True))
    state = starter_repo.get_state(conn, OWNER_ID)
    assert state is not None
    assert (state.launched_at, state.welcomed_at) == (_NOW, _NOW)
    assert starter_svc.welcome_feed(conn, OWNER_ID, "Europe/Warsaw") == welcome_event(
        date(2026, 12, 12)
    )
    audited = conn.execute(
        "SELECT COUNT(*) FROM audit_log WHERE entity_type = 'starter_milestone' AND user_id = ?",
        (OWNER_ID,),
    ).fetchone()[0]
    assert audited == len(_SETUP)


def test_second_sync_writes_nothing(conn: sqlite3.Connection, world_with_two_users: World) -> None:
    _backdate(conn, OWNER_ID)
    starter_svc.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    before = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    again = starter_svc.sync_milestones(conn, OWNER_ID, _LATER, **_CFG)
    assert (again.launched, again.unlocked) == (False, ())
    assert conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == before
    assert len(_rows(conn, OWNER_ID)) == len(_SETUP)


def test_later_unlock_is_normal_not_retro(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    starter_svc.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    goals_repo.insert_goal(
        conn,
        OWNER_ID,
        NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=100_000, currency="PLN"),
    )
    result = starter_svc.sync_milestones(conn, OWNER_ID, _LATER, **_CFG)
    assert result.unlocked == (Milestone.FIRST_GOAL,)
    assert _rows(conn, OWNER_ID)[Milestone.FIRST_GOAL] == (_LATER, False)


def test_deleting_the_source_does_not_revoke(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    starter_svc.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    conn.execute("UPDATE accounts SET deleted_at = ? WHERE user_id = ?", ("2026-12-13", OWNER_ID))
    again = starter_svc.sync_milestones(conn, OWNER_ID, _LATER, **_CFG)
    assert again.unlocked == ()
    assert Milestone.FIRST_ACCOUNT in _rows(conn, OWNER_ID)


def test_other_users_data_never_unlocks(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (?, 'b', 'b@example.test', 'x')",
        (OTHER_ID,),
    )
    accounts_repo.create(conn, OTHER_ID, NewAccount(name="theirs", currency="PLN"))
    mine = starter_svc.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    assert mine.unlocked == ()
    assert _rows(conn, OWNER_ID) == {}
    theirs = starter_svc.sync_milestones(conn, OTHER_ID, _NOW, **_CFG)
    assert theirs.unlocked == (Milestone.FIRST_ACCOUNT,)
    assert starter_repo.get_state(conn, OWNER_ID) is not None  # own launch, still no milestones


def _seed_budget_history(conn: sqlite3.Connection, days: int, spent_per_day: int) -> None:
    """User 1: a budget of 100 000 and ``days`` expense entries in September 2026."""
    account = accounts_repo.create(conn, OWNER_ID, NewAccount(name="main", currency="PLN"))
    cat = categories_repo.create(
        conn, OWNER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    budgets_repo.set_default(conn, OWNER_ID, NewBudgetDefault(category_id=cat.id, amount=100_000))
    for day in range(1, days + 1):
        transactions_repo.create(
            conn,
            OWNER_ID,
            NewTransaction(
                operation_date=date(2026, 9, day),
                category_id=cat.id,
                account_id=account.id,
                amount=spent_per_day,
            ),
        )
    conn.execute("UPDATE budget_defaults SET created_at = '2026-09-01T08:00:00.000Z'")


def test_first_period_within_budget_unlocks_at_period_end(conn: sqlite3.Connection) -> None:
    _seed_budget_history(conn, days=15, spent_per_day=1_000)
    starter_svc.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    unlocked_at, retro = _rows(conn, OWNER_ID)[Milestone.FIRST_PERIOD_WITHIN_BUDGET]
    assert (unlocked_at, retro) == (datetime(2026, 9, 30, tzinfo=UTC), True)


def test_over_budget_or_uncovered_period_does_not_unlock(conn: sqlite3.Connection) -> None:
    _seed_budget_history(conn, days=15, spent_per_day=10_000)  # 150 000 > 100 000
    starter_svc.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    assert Milestone.FIRST_PERIOD_WITHIN_BUDGET not in _rows(conn, OWNER_ID)


def test_four_consecutive_healthy_weeks_date_the_last_event_of_week_four() -> None:
    def week(monday: date, kinds: tuple[FeedKind, ...]) -> list[FeedEvent]:
        return [FeedEvent(k, monday + timedelta(days=i), 1, 7) for i, k in enumerate(kinds)]

    three = (FeedKind.CHECKIN, FeedKind.RECONCILE, FeedKind.SAVING_WEEK)
    mondays = [date(2026, 9, 7) + timedelta(weeks=i) for i in range(5)]
    history = [e for m in mondays[:4] for e in week(m, three)]
    assert starter_svc.four_healthy_weeks_end(history) == date(2026, 9, 30)
    broken = [e for m in mondays[:2] for e in week(m, three)] + week(mondays[2], three[:2])
    broken += week(mondays[3], three) + week(mondays[4], three)
    assert starter_svc.four_healthy_weeks_end(broken) is None
