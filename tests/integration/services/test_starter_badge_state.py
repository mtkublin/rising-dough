"""T-MT84: the header badge state equals ``view`` and costs the same at any history length.

``badge_state`` runs the one ``_evaluate`` behind ``view``; the closed-period walk reads
budgets, baselines and expenses in a constant number of statements.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain import starter as starter_domain
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.fx import NewFxRate
from budget_planner.domain.goals import GoalKind, NewGoal, NewGoalAllocation
from budget_planner.domain.preferences import PREF_STARTER_NAME
from budget_planner.domain.recurring import NewRecurringOverride, NewRecurringRule
from budget_planner.domain.snapshots import NewAccountSnapshot
from budget_planner.domain.starter import StarterState, StarterView
from budget_planner.domain.starter_types import Milestone
from budget_planner.domain.transactions import NewTransaction, PatchTransaction, TransactionFilter
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    fx as fx_repo,
    goal_allocations as allocations_repo,
    goals as goals_repo,
    preferences as preferences_repo,
    recurring as recurring_repo,
    snapshots as snapshots_repo,
    starter as starter_repo,
    transactions as txn_repo,
)
from budget_planner.services import account_reconcile, starter as starter_svc
from tests.db_template import copy_template, sqlite_url

USER_ID = 1
TODAY = date(2026, 6, 30)
NOW = datetime(2026, 6, 30, 10, 0, tzinfo=UTC)
SETTINGS = Settings(_env_file=None)
LATER = datetime(2026, 6, 30, 11, 0, tzinfo=UTC)
AFTER_ALL_WRITES = datetime(2100, 1, 1, tzinfo=UTC)  # rows record the wall clock, not NOW
VIEW_GAP_DAYS = 40  # past the last activity: the state moves with no write


@contextmanager
def _world(
    migrated_template: Path, tmp_path: Path, closed_periods: int
) -> Iterator[sqlite3.Connection]:
    path = copy_template(migrated_template, tmp_path / f"world{closed_periods}.sqlite")
    conn = get_connection(Settings(_env_file=None, database_url=sqlite_url(path)))
    try:
        account = accounts_repo.create(
            conn, USER_ID, NewAccount(name="Main", currency="PLN", opening_balance=100_000)
        ).id
        food = categories_repo.create(
            conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
        ).id
        budgets_repo.set_default(conn, USER_ID, NewBudgetDefault(category_id=food, amount=50_000))
        for back in range(closed_periods + 1):
            txn_repo.create(
                conn,
                USER_ID,
                NewTransaction(
                    operation_date=TODAY - timedelta(days=30 * back + 1),
                    category_id=food,
                    account_id=account,
                    amount=1_000,
                    description="",
                ),
            )
        starter_svc.sync_milestones(
            conn, USER_ID, NOW, base_currency="PLN", display_timezone="Europe/Warsaw"
        )
        yield conn
    finally:
        conn.close()


def _count(conn: sqlite3.Connection, run: Callable[[], object]) -> int:
    log: list[str] = []
    conn.set_trace_callback(log.append)
    try:
        run()
    finally:
        conn.set_trace_callback(None)
    return len(log)


@pytest.mark.parametrize("state", list(StarterState))
def test_badge_state_equals_view_for_every_state(
    state: StarterState, migrated_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = starter_domain.starter_view

    def forced(*args: Any, **kwargs: Any) -> StarterView:
        result = real(*args, **kwargs)
        return StarterView(health=result.health, state=state, recent_feeds=result.recent_feeds)

    monkeypatch.setattr(starter_svc, "starter_view", forced)
    with _world(migrated_template, tmp_path, 2) as conn:
        overview = starter_svc.view(conn, USER_ID, TODAY, SETTINGS)
        badge = starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
    assert overview.state is state
    assert (badge.shown, badge.state, badge.name, badge.fed, badge.announce) == (
        True,
        overview.state,
        overview.name,
        overview.has_unseen_feed,
        (),
    )


def test_badge_state_fed_follows_the_last_look(migrated_template: Path, tmp_path: Path) -> None:
    with _world(migrated_template, tmp_path, 2) as conn:
        assert starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS).fed is True
        starter_svc.mark_seen(conn, USER_ID, AFTER_ALL_WRITES)
        after = starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
        overview = starter_svc.view(conn, USER_ID, TODAY, SETTINGS)
    assert (after.fed, overview.has_unseen_feed) == (False, False)


def test_badge_state_statement_count_ignores_closed_periods(
    migrated_template: Path, tmp_path: Path
) -> None:
    counts = []
    for periods in (1, 12):
        with _world(migrated_template, tmp_path, periods) as conn:
            counts.append(
                _count(conn, lambda: starter_svc.badge_state(conn, USER_ID, NOW, SETTINGS))
            )
    assert counts[0] == counts[1]


def test_milestone_sync_statement_count_ignores_closed_periods(
    migrated_template: Path, tmp_path: Path
) -> None:
    counts = []
    for periods in (1, 12):
        with _world(migrated_template, tmp_path, periods) as conn:
            counts.append(
                _count(
                    conn,
                    lambda: starter_svc.sync_milestones(
                        conn, USER_ID, LATER, base_currency="PLN", display_timezone="Europe/Warsaw"
                    ),
                )
            )
    assert counts[0] == counts[1]


# -- #721: the persisted badge snapshot ----------------------------------------------------------

WARM_BADGE_STATEMENTS = 4  # show_starter, fingerprint, snapshot, name
WRITES_AT = datetime(2099, 1, 1, 12, 0, tzinfo=UTC)  # after every wall-clock stamp of the world


@dataclass(frozen=True, slots=True)
class _Ids:
    account: int
    food: int
    txn: int
    goal: int
    rule: int
    checkin: int


def _extras(conn: sqlite3.Connection) -> _Ids:
    """A goal, a rule and a check-in on top of ``_world`` (stamped before ``WRITES_AT``)."""
    with clock.frozen(WRITES_AT - timedelta(days=1)):
        account = accounts_repo.list_all(conn, USER_ID)[0].id
        food = next(c.id for c in categories_repo.list_all(conn, USER_ID) if c.name == "Food")
        txn = txn_repo.list_filtered(conn, USER_ID, TransactionFilter())[0].id
        goal = goals_repo.insert_goal(
            conn,
            USER_ID,
            NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=90_000, currency="PLN"),
        ).id
        rule = recurring_repo.create_rule(
            conn,
            USER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=TODAY + timedelta(days=3),
                category_id=food,
                account_id=account,
                default_amount=2_000,
            ),
        ).id
        checkin = starter_repo.insert_checkin(conn, USER_ID, TODAY - timedelta(days=3)).id
    return _Ids(account, food, txn, goal, rule, checkin)


_WRITES: dict[str, Callable[[sqlite3.Connection, _Ids], object]] = {
    "transaction-create": lambda c, i: txn_repo.create(
        c,
        USER_ID,
        NewTransaction(operation_date=TODAY, category_id=i.food, account_id=i.account, amount=700),
    ),
    "transaction-edit": lambda c, i: txn_repo.update(
        c, USER_ID, i.txn, PatchTransaction(amount=1_234)
    ),
    "transaction-delete": lambda c, i: txn_repo.soft_delete(c, USER_ID, i.txn),
    "allocation": lambda c, i: allocations_repo.insert(
        c,
        USER_ID,
        NewGoalAllocation(goal_id=i.goal, account_id=i.account, op_date=TODAY, amount=5_000),
    ),
    "check-in": lambda c, _i: starter_repo.insert_checkin(c, USER_ID, TODAY),
    "check-in-undo": lambda c, i: starter_repo.soft_delete_checkin(c, USER_ID, i.checkin),
    "reconcile": lambda c, i: snapshots_repo.create(
        c,
        USER_ID,
        NewAccountSnapshot(
            account_id=i.account, balance=95_000, note=account_reconcile.RECONCILE_SNAPSHOT_NOTE
        ),
    ),
    "budget-edit": lambda c, i: budgets_repo.set_default(
        c, USER_ID, NewBudgetDefault(category_id=i.food, amount=60_000)
    ),
    "goal-edit": lambda c, i: goals_repo.update_goal(c, USER_ID, i.goal, {"target_amount": 1}),
    "goal-reached": lambda c, i: goals_repo.stamp_first_reached(c, USER_ID, i.goal),
    "milestone": lambda c, _i: starter_repo.insert_milestone_once(
        c, USER_ID, Milestone.FIRST_PASSKEY, WRITES_AT
    ),
    "recurring-skip": lambda c, i: recurring_repo.upsert_override(
        c,
        USER_ID,
        NewRecurringOverride(
            rule_id=i.rule, occurrence_date=TODAY + timedelta(days=3), state=OverrideState.SKIPPED
        ),
    ),
    "starter-name": lambda c, _i: preferences_repo.upsert(c, USER_ID, PREF_STARTER_NAME, "Bao"),
    "last-look": lambda c, _i: starter_svc.mark_seen(c, USER_ID, WRITES_AT),
    "fx-rate": lambda c, _i: fx_repo.upsert_rate(
        c, NewFxRate(date=TODAY, from_ccy="EUR", to_ccy="PLN", rate=Decimal("4.25"))
    ),
}


def _badge_fields(badge: starter_svc.BadgeView) -> tuple[object, ...]:
    return (badge.shown, badge.state, badge.name, badge.fed, badge.announce)


def _view_fields(conn: sqlite3.Connection, today: date) -> tuple[object, ...]:
    overview = starter_svc.view(conn, USER_ID, today, SETTINGS)
    return (True, overview.state, overview.name, overview.has_unseen_feed, ())


def test_warm_badge_reads_the_snapshot_in_four_statements(
    migrated_template: Path, tmp_path: Path
) -> None:
    with _world(migrated_template, tmp_path, 2) as conn:
        cold = starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
        warm_count = _count(conn, lambda: starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS))
        warm = starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
        snapshot = starter_repo.get_badge_snapshot(conn, USER_ID)
        audit = conn.execute(
            "SELECT entity_id, operation, user_id FROM audit_log "
            "WHERE entity_type = 'starter_badge_snapshot'"
        ).fetchall()
        expected = _view_fields(conn, TODAY)
    assert warm_count == WARM_BADGE_STATEMENTS
    assert _badge_fields(cold) == _badge_fields(warm) == expected
    assert snapshot is not None
    assert (snapshot.user_id, snapshot.state, snapshot.fed) == (USER_ID, cold.state.value, cold.fed)
    assert snapshot.fingerprint.startswith("2026-06-30|PLN|Europe/Warsaw|")
    assert [tuple(r) for r in audit] == [(USER_ID, "create", USER_ID)]


@pytest.mark.parametrize("write", list(_WRITES))
def test_every_starter_write_moves_the_fingerprint(
    write: str, migrated_template: Path, tmp_path: Path
) -> None:
    with _world(migrated_template, tmp_path, 2) as conn:
        ids = _extras(conn)
        starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
        before = starter_svc.badge_fingerprint(conn, USER_ID, TODAY, SETTINGS)
        with clock.frozen(WRITES_AT):
            _WRITES[write](conn, ids)
        after = starter_svc.badge_fingerprint(conn, USER_ID, TODAY, SETTINGS)
        badge = starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
        snapshot = starter_repo.get_badge_snapshot(conn, USER_ID)
        expected = _view_fields(conn, TODAY)
    assert before != after
    assert _badge_fields(badge) == expected
    assert snapshot is not None
    assert snapshot.fingerprint == after


def test_a_day_boundary_moves_the_fingerprint(migrated_template: Path, tmp_path: Path) -> None:
    later_day = TODAY + timedelta(days=VIEW_GAP_DAYS)
    with _world(migrated_template, tmp_path, 2) as conn:
        first = starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
        today_key = starter_svc.badge_fingerprint(conn, USER_ID, TODAY, SETTINGS)
        next_key = starter_svc.badge_fingerprint(conn, USER_ID, TODAY + timedelta(days=1), SETTINGS)
        later = starter_svc.badge_state(
            conn, USER_ID, LATER + timedelta(days=VIEW_GAP_DAYS), SETTINGS
        )
        snapshot = starter_repo.get_badge_snapshot(conn, USER_ID)
        expected_first = _view_fields(conn, TODAY)
        expected_later = _view_fields(conn, later_day)
    assert today_key.split("|")[0] == "2026-06-30"
    assert next_key.split("|")[0] == "2026-07-01"
    assert today_key.split("|")[1:] == next_key.split("|")[1:]
    assert _badge_fields(first) == expected_first
    assert _badge_fields(later) == expected_later
    assert first.state is not later.state
    assert snapshot is not None
    assert snapshot.fingerprint.startswith(later_day.isoformat() + "|")


def test_a_second_users_rows_leave_the_snapshot_alone(
    migrated_template: Path, tmp_path: Path
) -> None:
    with _world(migrated_template, tmp_path, 2) as conn:
        other = int(conn.execute("INSERT INTO users (name) VALUES ('second')").lastrowid or 0)
        starter_svc.badge_state(conn, USER_ID, LATER, SETTINGS)
        before = starter_svc.badge_fingerprint(conn, USER_ID, TODAY, SETTINGS)
        with clock.frozen(WRITES_AT):
            starter_repo.insert_checkin(conn, other, TODAY)
            preferences_repo.upsert(conn, other, PREF_STARTER_NAME, "Other")
            starter_svc.mark_seen(conn, other, WRITES_AT)
        after = starter_svc.badge_fingerprint(conn, USER_ID, TODAY, SETTINGS)
        other_before = starter_repo.get_badge_snapshot(conn, other)
        starter_svc.badge_state(conn, other, LATER, SETTINGS)
        mine = starter_repo.get_badge_snapshot(conn, USER_ID)
        theirs = starter_repo.get_badge_snapshot(conn, other)
    assert before == after
    assert other_before is None
    assert mine is not None
    assert theirs is not None
    assert (mine.user_id, mine.fingerprint) == (USER_ID, before)
    assert theirs.user_id == other
    assert theirs.fingerprint != mine.fingerprint
