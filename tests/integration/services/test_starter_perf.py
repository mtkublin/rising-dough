"""T-GS14c: the starter compute stays bounded at 20 000 transactions (requirements 12.3, 10.2).

The starter ``view`` runs on every full page (the badge). The bound is structural: ``view``
issues the same number of SQL statements for 1 000 and for 20 000 transactions, and no
statement that reads event rows carries a lower date bound older than ``today - 45 days``.
The timed check is a pathology ceiling (p95 over 20 runs, CPU time), not a render budget.
A full-page ``/today`` render with the badge adds exactly one ``view`` call (T-GS18); other
pages read the lighter ``badge_state`` (T-MT84).
"""

from __future__ import annotations

import re
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.starter import StarterState
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    goals as goals_repo,
)
from budget_planner.services import starter as starter_svc
from tests.db_template import copy_template, sqlite_url
from tests.ui_map import _html, starter as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, settings

USER_ID = 1
TODAY = date(2026, 6, 30)
NOW = datetime(2026, 6, 30, 10, 0, tzinfo=UTC)
SETTINGS = Settings(_env_file=None)
ACCOUNTS = 10
GOALS = 6
HISTORY_DAYS = 365
SMALL = 1_000
LARGE = 20_000
RUNS = 20
P95_CEILING_S = 0.5
SEED_BUDGET_S = 10.0


def _seed(conn: sqlite3.Connection, n_transactions: int) -> None:
    accounts = [
        accounts_repo.create(
            conn, USER_ID, NewAccount(name=f"Acc {i}", currency="PLN", opening_balance=100_000)
        ).id
        for i in range(ACCOUNTS)
    ]
    expense = categories_repo.create(
        conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    ).id
    goals = [
        goals_repo.insert_goal(
            conn,
            USER_ID,
            NewGoal(
                kind=GoalKind.ENVELOPE, name=f"Goal {i}", target_amount=10_000_000, currency="PLN"
            ),
        ).id
        for i in range(GOALS)
    ]
    txns = [
        (
            USER_ID,
            (TODAY - timedelta(days=i % HISTORY_DAYS)).isoformat(),
            expense,
            accounts[i % ACCOUNTS],
            100 + i % 50,
        )
        for i in range(n_transactions)
    ]
    allocations = [
        (
            USER_ID,
            goals[i % GOALS],
            accounts[i % ACCOUNTS],
            (TODAY - timedelta(days=i % HISTORY_DAYS)).isoformat(),
            1_000,
        )
        for i in range(HISTORY_DAYS)
    ]
    conn.execute("BEGIN")  # the connection autocommits: one transaction, not 20 000 commits
    try:
        conn.executemany(
            "INSERT INTO transactions (user_id, operation_date, category_id, account_id, amount) "
            "VALUES (?, ?, ?, ?, ?)",
            txns,
        )
        conn.executemany(
            "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount) "
            "VALUES (?, ?, ?, ?, ?)",
            allocations,
        )
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


SINCE = TODAY - timedelta(days=starter_svc.VIEW_LOOKBACK_DAYS)
# The closed fiscal period that reaches into the window is read whole (coverage, S1.2), so the
# lower bound of an event read is the first day of the month holding ``SINCE`` (calendar periods).
WINDOW_FLOOR = SINCE.replace(day=1)
_EVENT_TABLES = ("transactions", "goal_allocations", "starter_checkins", "account_snapshots")
_LOWER_BOUND = re.compile(r">= '(\d{4}-\d{2}-\d{2})'|BETWEEN '(\d{4}-\d{2}-\d{2})'")
# Reads with no window bound by design: one-row gap lookups (`MAX(..) < cutoff`, S1.3), the
# last-checked MAX per account (snapshots, reconcile rows), and the period balance sums behind
# the net-worth event.
_UNBOUNDED_BY_DESIGN = re.compile(
    r"SELECT MAX\(.*< '\d{4}-\d{2}-\d{2}'$"
    r"|SELECT account_id, MAX\(operation_date\)"
    r"|SELECT s\.account_id AS account_id, MAX\(s\.taken_at\)"
    r"|SELECT c\.direction, t\.account_id, t\.dest_account_id, SUM\(t\.amount\)",
    re.DOTALL,
)


def _compact(sql: str) -> str:
    return " ".join(sql.split())


def _open(path: Path) -> sqlite3.Connection:
    return get_connection(Settings(_env_file=None, database_url=sqlite_url(path)))


@contextmanager
def _seeded(
    migrated_template: Path, tmp_path: Path, name: str, n_transactions: int
) -> Iterator[sqlite3.Connection]:
    conn = _open(copy_template(migrated_template, tmp_path / f"{name}.sqlite"))
    try:
        _seed(conn, n_transactions)
        starter_svc.sync_milestones(
            conn, USER_ID, NOW, base_currency="PLN", display_timezone="Europe/Warsaw"
        )
        yield conn
    finally:
        conn.close()


def _traced_view(conn: sqlite3.Connection) -> tuple[starter_svc.StarterOverview, list[str]]:
    log: list[str] = []
    conn.set_trace_callback(lambda sql: log.append(_compact(sql)))
    try:
        overview = starter_svc.view(conn, USER_ID, TODAY, SETTINGS)
    finally:
        conn.set_trace_callback(None)
    return overview, log


def test_seed_is_fast(migrated_template: Path, tmp_path: Path) -> None:
    conn = _open(copy_template(migrated_template, tmp_path / "seed.sqlite"))
    try:
        start = time.process_time()
        _seed(conn, LARGE)
        elapsed = time.process_time() - start
        count = conn.execute("SELECT COUNT(*) FROM transactions WHERE user_id = 1").fetchone()[0]
    finally:
        conn.close()
    assert count == LARGE
    assert elapsed < SEED_BUDGET_S


def test_view_work_is_independent_of_history_size(migrated_template: Path, tmp_path: Path) -> None:
    with _seeded(migrated_template, tmp_path, "small", SMALL) as small:
        small_view, small_log = _traced_view(small)
    with _seeded(migrated_template, tmp_path, "large", LARGE) as large:
        large_view, large_log = _traced_view(large)

    assert len(small_log) == len(large_log)
    assert large_view == small_view
    assert (large_view.health, large_view.state, large_view.name) == (
        60,
        StarterState.RISING,
        "Levi",
    )


def test_view_event_reads_stay_in_the_window(migrated_template: Path, tmp_path: Path) -> None:
    with _seeded(migrated_template, tmp_path, "large", LARGE) as conn:
        _, log = _traced_view(conn)

    reads = [s for s in log if any(f"FROM {t}" in s or f"JOIN {t}" in s for t in _EVENT_TABLES)]
    assert reads
    unbounded = []
    for sql in reads:
        bounds = [a or b for a, b in _LOWER_BOUND.findall(sql)]
        if bounds:
            assert all(date.fromisoformat(b) >= WINDOW_FLOOR for b in bounds), sql
        else:
            unbounded.append(sql)
    assert unbounded
    assert [s for s in unbounded if not _UNBOUNDED_BY_DESIGN.match(s)] == []


def test_view_p95_is_under_the_pathology_ceiling(migrated_template: Path, tmp_path: Path) -> None:
    with _seeded(migrated_template, tmp_path, "large", LARGE) as conn:
        times = []
        for _ in range(RUNS):
            start = time.process_time()
            starter_svc.view(conn, USER_ID, TODAY, SETTINGS)
            times.append(time.process_time() - start)
    p95 = sorted(times)[int(RUNS * 0.95) - 1]
    assert p95 <= P95_CEILING_S, f"p95 {p95:.3f}s over {RUNS} runs"


def test_a_full_today_render_with_the_badge_makes_one_view_call(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    real = starter_svc.view

    def counting(*args: object, **kwargs: object) -> starter_svc.StarterOverview:
        calls.append(1)
        return real(*args, **kwargs)  # type: ignore[arg-type]  # forwards the call unchanged

    monkeypatch.setattr(starter_svc, "view", counting)
    response = client.get("/today")
    assert response.status_code == 200
    assert _html.count(response.text, ui.badge) == 1  # the badge is on the page that was counted
    assert sum(calls) == 1


def test_a_page_without_the_card_reads_the_badge_state_and_never_the_view(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    views: list[int] = []
    badges: list[int] = []
    real_view = starter_svc.view
    real_badge = starter_svc.badge_state

    def counting_view(*args: object, **kwargs: object) -> starter_svc.StarterOverview:
        views.append(1)
        return real_view(*args, **kwargs)  # type: ignore[arg-type]  # forwards the call unchanged

    def counting_badge(*args: object, **kwargs: object) -> starter_svc.BadgeView:
        badges.append(1)
        return real_badge(*args, **kwargs)  # type: ignore[arg-type]  # forwards the call unchanged

    monkeypatch.setattr(starter_svc, "view", counting_view)
    monkeypatch.setattr(starter_svc, "badge_state", counting_badge)
    assert client.get("/ledger").status_code == 200
    assert (sum(views), sum(badges)) == (0, 1)
