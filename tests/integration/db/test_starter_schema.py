"""T-GS10 - migration 0022 (starter tables, budget baselines): schema, constraints, round trip.

Requirements section 12.2 S1.3 (check-ins), S1.4 (baselines), S1.5 (milestones),
S1.6 (starter state), S1.10 (account_snapshots unchanged).
"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from budget_planner.config import Settings
from budget_planner.db import startup_migrate
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import MIGRATIONS_DIR, _split_sql_statements, apply_migrations

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[3]
DEMO_DB = REPO_ROOT / "data" / "demo.sqlite"
DOWN_SQL = MIGRATIONS_DIR / "down" / "0022_starter_down.sql"
STARTER_TABLES = {
    "starter_milestones",
    "starter_checkins",
    "starter_state",
    "budget_period_baselines",
}
STARTER_INDEXES = {"ux_starter_checkins_user_day_live"}
COLUMNS = {
    "starter_milestones": [
        "id",
        "user_id",
        "milestone",
        "unlocked_at",
        "retro",
        "announced_at",
        "created_at",
        "updated_at",
        "deleted_at",
    ],
    "starter_checkins": ["id", "user_id", "day", "created_at", "deleted_at"],
    "starter_state": ["user_id", "launched_at", "welcomed_at", "last_seen_feed_at"],
    "budget_period_baselines": [
        "id",
        "user_id",
        "year",
        "month",
        "category_id",
        "amount",
        "created_at",
    ],
    "account_snapshots": ["id", "account_id", "taken_at", "balance", "note"],
}
UNIQUE_MSG = "UNIQUE constraint failed"


def _settings(db: Path) -> Settings:
    return Settings(_env_file=None, database_url=f"sqlite:///{db.as_posix()}")


def _names(conn: sqlite3.Connection, kind: str) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = ?", (kind,)).fetchall()
    return {r["name"] for r in rows}


def _cols(conn: sqlite3.Connection, table: str) -> list[str]:
    rows = conn.execute("SELECT name FROM pragma_table_info(?)", (table,)).fetchall()
    return [r["name"] for r in rows]


def _second_user(conn: sqlite3.Connection) -> int:
    cur = conn.execute("INSERT INTO users (name) VALUES ('second')")
    assert cur.lastrowid is not None
    return cur.lastrowid


def _checkin(conn: sqlite3.Connection, user_id: int, day: str) -> int:
    cur = conn.execute("INSERT INTO starter_checkins (user_id, day) VALUES (?, ?)", (user_id, day))
    assert cur.lastrowid is not None
    return cur.lastrowid


def _category(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM categories WHERE user_id = 1 LIMIT 1").fetchone()
    if row:
        return int(row["id"])
    cur = conn.execute(
        "INSERT INTO categories (user_id, name, direction) VALUES (1, 'Food', 'expense')"
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


def test_exact_columns(conn: sqlite3.Connection) -> None:
    for table, expected in COLUMNS.items():
        assert _cols(conn, table) == expected, table
    assert _names(conn, "index") >= STARTER_INDEXES


def test_round_trip_up_down_up(tmp_path: Path) -> None:
    conn = get_connection(_settings(tmp_path / "rt.sqlite"))
    try:
        apply_migrations(conn)
        assert _names(conn, "table") >= STARTER_TABLES
        assert _names(conn, "index") >= STARTER_INDEXES

        for stmt in _split_sql_statements(DOWN_SQL.read_text(encoding="utf-8")):
            conn.execute(stmt)
        assert not STARTER_TABLES & _names(conn, "table")
        assert not STARTER_INDEXES & _names(conn, "index")
        assert _cols(conn, "account_snapshots") == COLUMNS["account_snapshots"]

        conn.execute("DELETE FROM schema_migrations WHERE version = 22")
        apply_migrations(conn)
        assert _names(conn, "table") >= STARTER_TABLES
        assert _names(conn, "index") >= STARTER_INDEXES
    finally:
        conn.close()


def test_second_live_checkin_same_day_rejected(conn: sqlite3.Connection) -> None:
    _checkin(conn, 1, "2026-12-01")
    with pytest.raises(sqlite3.IntegrityError, match=UNIQUE_MSG):
        _checkin(conn, 1, "2026-12-01")
    assert conn.execute("SELECT COUNT(*) AS n FROM starter_checkins").fetchone()["n"] == 1


def test_checkin_after_soft_delete_succeeds(conn: sqlite3.Connection) -> None:
    first = _checkin(conn, 1, "2026-12-01")
    conn.execute(
        "UPDATE starter_checkins SET deleted_at = '2026-12-02T00:00:00Z' WHERE id = ?", (first,)
    )
    second = _checkin(conn, 1, "2026-12-01")
    live = conn.execute("SELECT id FROM starter_checkins WHERE deleted_at IS NULL").fetchall()
    assert [r["id"] for r in live] == [second]


def test_checkin_same_day_second_user_ok(conn: sqlite3.Connection) -> None:
    other = _second_user(conn)
    _checkin(conn, 1, "2026-12-01")
    _checkin(conn, other, "2026-12-01")
    rows = conn.execute("SELECT user_id FROM starter_checkins ORDER BY user_id").fetchall()
    assert [r["user_id"] for r in rows] == [1, other]


def test_milestone_unique_per_user_and_defaults(conn: sqlite3.Connection) -> None:
    other = _second_user(conn)
    sql = "INSERT INTO starter_milestones (user_id, milestone, unlocked_at) VALUES (?, ?, ?)"
    conn.execute(sql, (1, "first_account", "2026-12-01T10:00:00Z"))
    with pytest.raises(sqlite3.IntegrityError, match=UNIQUE_MSG):
        conn.execute(sql, (1, "first_account", "2026-12-02T10:00:00Z"))
    conn.execute(sql, (other, "first_account", "2026-12-03T10:00:00Z"))
    rows = conn.execute(
        "SELECT user_id, milestone, retro, announced_at, deleted_at FROM starter_milestones "
        "ORDER BY user_id"
    ).fetchall()
    assert [tuple(r) for r in rows] == [
        (1, "first_account", 0, None, None),
        (other, "first_account", 0, None, None),
    ]
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        conn.execute(
            "INSERT INTO starter_milestones (user_id, milestone, unlocked_at, retro) "
            "VALUES (1, 'x', '2026-12-01T10:00:00Z', 2)"
        )


def test_starter_state_one_row_per_user(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT INTO starter_state (user_id, launched_at) VALUES (1, '2026-12-01T00:00:00Z')"
    )
    with pytest.raises(sqlite3.IntegrityError, match=UNIQUE_MSG):
        conn.execute("INSERT INTO starter_state (user_id) VALUES (1)")
    row = conn.execute("SELECT * FROM starter_state").fetchone()
    assert tuple(row) == (1, "2026-12-01T00:00:00Z", None, None)


def test_baseline_unique_and_checks(conn: sqlite3.Connection) -> None:
    other = _second_user(conn)
    cat = _category(conn)
    sql = (
        "INSERT INTO budget_period_baselines (user_id, year, month, category_id, amount) "
        "VALUES (?, ?, ?, ?, ?)"
    )
    conn.execute(sql, (1, 2026, 12, cat, 0))
    with pytest.raises(sqlite3.IntegrityError, match=UNIQUE_MSG):
        conn.execute(sql, (1, 2026, 12, cat, 5_000))
    conn.execute(sql, (1, 2026, 11, cat, 5_000))
    conn.execute(sql, (other, 2026, 12, cat, 7_000))
    for month, amount in ((13, 1), (0, 1), (5, -1)):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            conn.execute(sql, (1, 2027, month, cat, amount))
    rows = conn.execute(
        "SELECT user_id, year, month, amount FROM budget_period_baselines ORDER BY user_id, month"
    ).fetchall()
    assert [tuple(r) for r in rows] == [
        (1, 2026, 11, 5_000),
        (1, 2026, 12, 0),
        (other, 2026, 12, 7_000),
    ]


def test_startup_migration_applies_on_demo_copy(tmp_path: Path) -> None:
    db = tmp_path / "demo-copy.sqlite"
    shutil.copy(DEMO_DB, db)
    startup_migrate.run_startup_migrations(_settings(db))
    conn = get_connection(_settings(db))
    try:
        assert _names(conn, "table") >= STARTER_TABLES
        assert _names(conn, "index") >= STARTER_INDEXES
        row = conn.execute("SELECT filename FROM schema_migrations WHERE version = 22").fetchone()
        assert row["filename"] == "0022_starter.sql"
        assert _cols(conn, "account_snapshots") == COLUMNS["account_snapshots"]
    finally:
        conn.close()
