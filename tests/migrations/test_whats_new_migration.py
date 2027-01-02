"""#712 - migration 0025 (whats_new_state): baseline backfill, CHECK, down file, checksum."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from pathlib import Path

import pytest

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import (
    MIGRATIONS_DIR,
    _split_sql_statements,
    apply_migrations,
    discover,
)

pytestmark = pytest.mark.integration

DOWN_SQL = MIGRATIONS_DIR / "down" / "0025_whats_new_down.sql"
MIGRATION_SQL = MIGRATIONS_DIR / "0025_whats_new.sql"
FROZEN_SHA256 = (
    "3dc8882bf0d64e493ada5bd4e26a69a8f9e48d65bd75ac2f45867cefbdd79483"  # pragma: allowlist secret
)
DEMO_DB = Path(__file__).resolve().parents[2] / "data" / "demo.sqlite"


def _open(db: Path) -> sqlite3.Connection:
    return get_connection(Settings(_env_file=None, database_url=f"sqlite:///{db.as_posix()}"))


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {r["name"] for r in rows}


def _before_0025(tmp_path: Path) -> Path:
    src = tmp_path / "before"
    src.mkdir()
    for mig in discover():
        if mig.version < 25:
            shutil.copy(MIGRATIONS_DIR / mig.filename, src / mig.filename)
    return src


def test_existing_users_get_baseline_row(tmp_path: Path) -> None:
    conn = _open(tmp_path / "bf.sqlite")
    try:
        apply_migrations(conn, _before_0025(tmp_path))
        conn.execute("INSERT INTO users (id, name) VALUES (2, 'b')")
        assert [m.version for m in apply_migrations(conn)] == [25]
        rows = conn.execute(
            "SELECT user_id, seen_version, seen_at, created_at, updated_at"
            " FROM whats_new_state ORDER BY user_id"
        ).fetchall()
        assert [(r["user_id"], r["seen_version"]) for r in rows] == [(1, "3.10.1"), (2, "3.10.1")]
        for r in rows:
            assert r["seen_at"] is None
            assert r["created_at"].endswith("Z")
            assert r["updated_at"].endswith("Z")
    finally:
        conn.close()


def test_seen_version_check(conn: sqlite3.Connection) -> None:
    cur = conn.execute("INSERT INTO users (name) VALUES ('second')")
    uid = cur.lastrowid
    conn.execute("INSERT INTO whats_new_state (user_id, seen_version) VALUES (?, NULL)", (uid,))
    for ok in ("3.11.0", "10.0.12"):
        conn.execute("UPDATE whats_new_state SET seen_version = ? WHERE user_id = ?", (ok, uid))
    for bad in ("3.11", "v3.11.0", "3.11.x", "3..1", "3.1.2.4", "", "abc", ".1.2"):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            conn.execute(
                "UPDATE whats_new_state SET seen_version = ? WHERE user_id = ?", (bad, uid)
            )
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        conn.execute("INSERT INTO whats_new_state (user_id) VALUES (?)", (uid,))
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
        conn.execute("INSERT INTO whats_new_state (user_id) VALUES (999)")


def test_down_removes_table_and_up_again(tmp_path: Path) -> None:
    conn = _open(tmp_path / "rt.sqlite")
    try:
        apply_migrations(conn)
        assert "whats_new_state" in _tables(conn)
        for stmt in _split_sql_statements(DOWN_SQL.read_text(encoding="utf-8")):
            conn.execute(stmt)
        assert "whats_new_state" not in _tables(conn)
        assert "guide_state" in _tables(conn)
        conn.execute("DELETE FROM schema_migrations WHERE version = 25")
        apply_migrations(conn)
        assert "whats_new_state" in _tables(conn)
    finally:
        conn.close()


def test_checksum_frozen_and_recorded(tmp_path: Path) -> None:
    assert hashlib.sha256(MIGRATION_SQL.read_bytes()).hexdigest() == FROZEN_SHA256
    conn = _open(tmp_path / "ck.sqlite")
    try:
        apply_migrations(conn)
        row = conn.execute(
            "SELECT filename, checksum FROM schema_migrations WHERE version = 25"
        ).fetchone()
        assert (row["filename"], row["checksum"]) == ("0025_whats_new.sql", FROZEN_SHA256)
    finally:
        conn.close()


def test_rehearsal_on_demo_copy(tmp_path: Path) -> None:
    db = tmp_path / "demo-copy.sqlite"
    shutil.copy(DEMO_DB, db)
    conn = _open(db)
    try:
        users = [r["id"] for r in conn.execute("SELECT id FROM users ORDER BY id")]
        apply_migrations(conn)
        rows = conn.execute("SELECT user_id, seen_version FROM whats_new_state ORDER BY 1")
        assert [tuple(r) for r in rows] == [(u, "3.10.1") for u in users]
    finally:
        conn.close()
