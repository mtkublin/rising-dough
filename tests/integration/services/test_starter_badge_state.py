"""T-MT84: the header badge state equals ``view`` and costs the same at any history length.

``badge_state`` runs the one ``_evaluate`` behind ``view``; the closed-period walk reads
budgets, baselines and expenses in a constant number of statements.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain import starter as starter_domain
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.starter import StarterState, StarterView
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    transactions as txn_repo,
)
from budget_planner.services import starter as starter_svc
from tests.db_template import copy_template, sqlite_url

USER_ID = 1
TODAY = date(2026, 6, 30)
NOW = datetime(2026, 6, 30, 10, 0, tzinfo=UTC)
SETTINGS = Settings(_env_file=None)
LATER = datetime(2026, 6, 30, 11, 0, tzinfo=UTC)
AFTER_ALL_WRITES = datetime(2100, 1, 1, tzinfo=UTC)  # rows record the wall clock, not NOW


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


def _count(conn: sqlite3.Connection, run: object) -> int:
    log: list[str] = []
    conn.set_trace_callback(log.append)
    try:
        run()  # type: ignore[operator]  # the callers pass a no-argument closure
    finally:
        conn.set_trace_callback(None)
    return len(log)


@pytest.mark.parametrize("state", list(StarterState))
def test_badge_state_equals_view_for_every_state(
    state: StarterState, migrated_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = starter_domain.starter_view

    def forced(*args: object, **kwargs: object) -> StarterView:
        result = real(*args, **kwargs)  # type: ignore[arg-type]  # forwards the call unchanged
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
                _count(conn, lambda c=conn: starter_svc.badge_state(c, USER_ID, NOW, SETTINGS))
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
                    lambda c=conn: starter_svc.sync_milestones(
                        c, USER_ID, LATER, base_currency="PLN", display_timezone="Europe/Warsaw"
                    ),
                )
            )
    assert counts[0] == counts[1]
