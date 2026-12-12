"""Every milestone source through ``sync_milestones`` (T-GS14, S1.5, S1.10, ADR-0131)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.starter_types import Milestone
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    goals as goals_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from budget_planner.services import account_reconcile, starter as starter_svc
from tests.unit.services.conftest import OTHER_ID, OWNER_ID

_NOW = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
_CFG = {"base_currency": "PLN", "display_timezone": "Europe/Warsaw"}
_NOTE = account_reconcile.RECONCILE_SNAPSHOT_NOTE


def _ts(day: str, hour: int = 10) -> str:
    return f"{day}T{hour:02d}:00:00.000Z"


def _at(y: int, m: int, d: int, hour: int = 10) -> datetime:
    return datetime(y, m, d, hour, tzinfo=UTC)


def _user(conn: sqlite3.Connection, user_id: int) -> tuple[int, int]:
    """Create ``user_id`` if needed; return (account id, expense category id)."""
    conn.execute(
        "INSERT OR IGNORE INTO users (id, name, email, password_hash) VALUES (?, 'u', ?, 'x')",
        (user_id, f"u{user_id}@example.test"),
    )
    account = accounts_repo.create(conn, user_id, NewAccount(name="main", currency="PLN"))
    cat = categories_repo.create(
        conn, user_id, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    return account.id, cat.id


def _entry(conn: sqlite3.Connection, user_id: int, ids: tuple[int, int], day: date) -> None:
    transactions_repo.create(
        conn,
        user_id,
        NewTransaction(operation_date=day, category_id=ids[1], account_id=ids[0], amount=1_000),
    )


def _snapshot(conn: sqlite3.Connection, account_id: int, taken_at: str, note: str = _NOTE) -> None:
    conn.execute(
        "INSERT INTO account_snapshots (account_id, taken_at, balance, note) "
        "VALUES (?, ?, 5000, ?)",
        (account_id, taken_at, note),
    )


def _goal(conn: sqlite3.Connection, user_id: int, name: str = "Trip") -> int:
    return goals_repo.insert_goal(
        conn,
        user_id,
        NewGoal(kind=GoalKind.ENVELOPE, name=name, target_amount=100_000, currency="PLN"),
    ).id


def _allocation(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    account_id: int,
    op_date: str,
) -> None:
    """Allocation created on its own ``op_date``."""
    conn.execute(
        "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount, created_at)"
        " VALUES (?, ?, ?, ?, 1000, ?)",
        (user_id, goal_id, account_id, op_date, _ts(op_date)),
    )


def _passkey(conn: sqlite3.Connection, user_id: int, cred: bytes, created: str) -> None:
    conn.execute(
        "INSERT INTO webauthn_credentials (user_id, credential_id, public_key, created_at)"
        " VALUES (?, ?, X'00', ?)",
        (user_id, cred, created),
    )


def _rows(conn: sqlite3.Connection, user_id: int) -> dict[Milestone, tuple[datetime, bool]]:
    return {
        m.milestone: (m.unlocked_at, m.retro) for m in starter_repo.list_milestones(conn, user_id)
    }


def _sync(conn: sqlite3.Connection, user_id: int = OWNER_ID) -> None:
    starter_svc.sync_milestones(conn, user_id, _NOW, **_CFG)


def test_retro_launch_unlocks_each_source_at_its_original_date(conn: sqlite3.Connection) -> None:
    account_id, cat_id = _user(conn, OWNER_ID)
    goal_id = _goal(conn, OWNER_ID)
    conn.execute("UPDATE accounts SET created_at = ?", (_ts("2026-03-01"),))
    conn.execute("UPDATE categories SET created_at = ?", (_ts("2026-03-02"),))
    conn.execute("UPDATE goals SET created_at = ?", (_ts("2026-03-03"),))
    _passkey(conn, OWNER_ID, b"k1", _ts("2026-03-04"))
    _allocation(conn, OWNER_ID, goal_id, account_id, "2026-03-05")
    _snapshot(conn, account_id, _ts("2026-03-06"))
    _snapshot(conn, account_id, _ts("2026-02-01"), note="manual")
    assert cat_id > 0
    _sync(conn)
    assert _rows(conn, OWNER_ID) == {
        Milestone.FIRST_ACCOUNT: (_at(2026, 3, 1), True),
        Milestone.FIRST_CATEGORY: (_at(2026, 3, 2), True),
        Milestone.FIRST_GOAL: (_at(2026, 3, 3), True),
        Milestone.FIRST_PASSKEY: (_at(2026, 3, 4), True),
        Milestone.FIRST_ALLOCATION: (_at(2026, 3, 5), True),
        Milestone.FIRST_RECONCILIATION: (_at(2026, 3, 6), True),
    }


def test_zero_delta_reconcile_counts_and_other_users_snapshot_does_not(
    conn: sqlite3.Connection,
) -> None:
    mine, _ = _user(conn, OWNER_ID)
    theirs, _ = _user(conn, OTHER_ID)
    _snapshot(conn, theirs, _ts("2026-01-01"))
    _snapshot(conn, mine, _ts("2026-10-05"))  # no adjustment booked: delta 0 (S1.10)
    _sync(conn)
    assert _rows(conn, OWNER_ID)[Milestone.FIRST_RECONCILIATION] == (_at(2026, 10, 5), True)


def test_reconcile_of_a_soft_deleted_account_does_not_unlock(conn: sqlite3.Connection) -> None:
    mine, _ = _user(conn, OWNER_ID)
    _snapshot(conn, mine, _ts("2026-10-05"))
    conn.execute("UPDATE accounts SET deleted_at = '2026-11-01T00:00:00.000Z'")
    _sync(conn)
    assert Milestone.FIRST_RECONCILIATION not in _rows(conn, OWNER_ID)


def test_allocation_passkey_and_goal_reached_ignore_deleted_and_foreign_rows(
    conn: sqlite3.Connection,
) -> None:
    mine, _ = _user(conn, OWNER_ID)
    theirs, _ = _user(conn, OTHER_ID)
    goal_id = _goal(conn, OWNER_ID)
    dead_goal = _goal(conn, OWNER_ID, "Dead")
    other_goal = _goal(conn, OTHER_ID)
    _allocation(conn, OWNER_ID, goal_id, mine, "2026-10-06")
    _allocation(conn, OWNER_ID, goal_id, mine, "2026-10-01")
    conn.execute(
        "UPDATE goal_allocations SET deleted_at = '2026-10-02' WHERE op_date = '2026-10-01'"
    )
    _allocation(conn, OTHER_ID, other_goal, theirs, "2026-09-01")
    _passkey(conn, OWNER_ID, b"live", _ts("2026-10-07"))
    _passkey(conn, OWNER_ID, b"dead", _ts("2026-10-01"))
    _passkey(conn, OTHER_ID, b"theirs", _ts("2026-09-01"))
    conn.execute(
        "UPDATE webauthn_credentials SET deleted_at = '2026-10-02' "
        "WHERE credential_id = x'64656164'"
    )
    conn.execute(
        "UPDATE goals SET first_reached_at = ? WHERE id = ?", (_ts("2026-10-08", 12), goal_id)
    )
    conn.execute(
        "UPDATE goals SET first_reached_at = ?, deleted_at = '2026-10-09' WHERE id = ?",
        (_ts("2026-10-02"), dead_goal),
    )
    conn.execute(
        "UPDATE goals SET first_reached_at = ? WHERE id = ?", (_ts("2026-09-02"), other_goal)
    )
    _sync(conn)
    rows = _rows(conn, OWNER_ID)
    assert rows[Milestone.FIRST_ALLOCATION] == (_at(2026, 10, 6), True)
    assert rows[Milestone.FIRST_PASSKEY] == (_at(2026, 10, 7), True)
    assert rows[Milestone.FIRST_GOAL_REACHED] == (_at(2026, 10, 8, 12), True)


def test_nothing_to_log_checkin_needs_a_real_entry_in_the_14_days_up_to_it(
    conn: sqlite3.Connection,
) -> None:
    ids = _user(conn, OWNER_ID)
    _entry(conn, OWNER_ID, ids, date(2026, 9, 20))
    starter_repo.insert_checkin(conn, OWNER_ID, date(2026, 10, 10))  # 20 days after the entry
    conn.execute("UPDATE starter_checkins SET created_at = ?", (_ts("2026-10-10", 20),))
    _sync(conn)
    assert Milestone.FIRST_NO_SPEND_CHECKIN not in _rows(conn, OWNER_ID)


def test_nothing_to_log_checkin_at_the_window_edge_unlocks_at_its_creation(
    conn: sqlite3.Connection,
) -> None:
    ids = _user(conn, OWNER_ID)
    _entry(conn, OWNER_ID, ids, date(2026, 9, 27))  # D - 13
    starter_repo.insert_checkin(conn, OWNER_ID, date(2026, 10, 10))
    conn.execute("UPDATE starter_checkins SET created_at = ?", (_ts("2026-10-11", 20),))
    _sync(conn)
    assert _rows(conn, OWNER_ID)[Milestone.FIRST_NO_SPEND_CHECKIN] == (_at(2026, 10, 11, 20), True)


def test_soft_deleted_checkin_does_not_unlock(conn: sqlite3.Connection) -> None:
    ids = _user(conn, OWNER_ID)
    _entry(conn, OWNER_ID, ids, date(2026, 10, 10))
    checkin = starter_repo.insert_checkin(conn, OWNER_ID, date(2026, 10, 10))
    starter_repo.soft_delete_checkin(conn, OWNER_ID, checkin.id)
    _sync(conn)
    assert Milestone.FIRST_NO_SPEND_CHECKIN not in _rows(conn, OWNER_ID)


def _healthy_weeks(conn: sqlite3.Connection, weeks: int) -> None:
    """Weeks from Monday 2026-09-07: entry Mon, reconcile Tue, allocation Wed (3 kinds each)."""
    account_id, cat_id = _user(conn, OWNER_ID)
    goal_id = _goal(conn, OWNER_ID)
    for i in range(weeks):
        monday = date(2026, 9, 7) + timedelta(weeks=i)
        _entry(conn, OWNER_ID, (account_id, cat_id), monday)
        tuesday = monday + timedelta(days=1)
        _snapshot(conn, account_id, _ts(tuesday.isoformat()))
        wednesday = monday + timedelta(days=2)
        _allocation(conn, OWNER_ID, goal_id, account_id, wednesday.isoformat())


def test_four_consecutive_healthy_weeks_unlock_through_sync(conn: sqlite3.Connection) -> None:
    _healthy_weeks(conn, 4)
    _sync(conn)
    # The last event of the 4th ISO week (Mon Sep 28): the Wednesday allocation, Sep 30.
    assert _rows(conn, OWNER_ID)[Milestone.FOUR_HEALTHY_WEEKS] == (_at(2026, 9, 30, 0), True)


def test_three_healthy_weeks_do_not_unlock_four_healthy_weeks(conn: sqlite3.Connection) -> None:
    _healthy_weeks(conn, 3)
    _sync(conn)
    assert Milestone.FOUR_HEALTHY_WEEKS not in _rows(conn, OWNER_ID)
