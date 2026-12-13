"""#721 - migration 0023 (starter badge snapshot): columns, constraints, up-down-up round trip."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import MIGRATIONS_DIR, _split_sql_statements, apply_migrations

pytestmark = pytest.mark.integration

DOWN_SQL = MIGRATIONS_DIR / "down" / "0023_starter_badge_snapshot_down.sql"
TABLE = "starter_badge_snapshots"
COLUMNS = ["user_id", "fingerprint", "state", "fed", "created_at", "updated_at"]


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {r["name"] for r in rows}


def _cols(conn: sqlite3.Connection) -> list[str]:
    return [r["name"] for r in conn.execute("SELECT name FROM pragma_table_info(?)", (TABLE,))]


def test_exact_columns(conn: sqlite3.Connection) -> None:
    assert _cols(conn) == COLUMNS


def test_one_row_per_user_and_fed_is_boolean(conn: sqlite3.Connection) -> None:
    sql = (
        "INSERT INTO starter_badge_snapshots (user_id, fingerprint, state, fed) VALUES (?, ?, ?, ?)"
    )
    conn.execute(sql, (1, "k", "thriving", 1))
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        conn.execute(sql, (1, "k2", "dormant", 0))
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        conn.execute(sql, (2, "k", "dormant", 2))
    rows = conn.execute(
        "SELECT user_id, fingerprint, state, fed FROM starter_badge_snapshots"
    ).fetchall()
    assert [tuple(r) for r in rows] == [(1, "k", "thriving", 1)]


def test_round_trip_up_down_up(tmp_path: Path) -> None:
    db = tmp_path / "rt.sqlite"
    conn = get_connection(Settings(_env_file=None, database_url=f"sqlite:///{db.as_posix()}"))
    try:
        apply_migrations(conn)
        assert TABLE in _tables(conn)
        for stmt in _split_sql_statements(DOWN_SQL.read_text(encoding="utf-8")):
            conn.execute(stmt)
        assert TABLE not in _tables(conn)
        assert "starter_state" in _tables(conn)
        conn.execute("DELETE FROM schema_migrations WHERE version = 23")
        apply_migrations(conn)
        assert _cols(conn) == COLUMNS
    finally:
        conn.close()
