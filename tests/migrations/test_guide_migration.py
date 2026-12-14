"""#331 - migration 0024 (guide tables): constraints, existing-user backfill, up-down-up."""

from __future__ import annotations

import hashlib
import importlib.util
import shutil
import sqlite3
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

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

DOWN_SQL = MIGRATIONS_DIR / "down" / "0024_guide_down.sql"
GUIDE_TABLES = {"guide_state", "guide_steps", "guide_tours_seen"}


def _open(db: Path) -> sqlite3.Connection:
    return get_connection(Settings(_env_file=None, database_url=f"sqlite:///{db.as_posix()}"))


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {r["name"] for r in rows}


def _cols(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r["name"] for r in conn.execute("SELECT name FROM pragma_table_info(?)", (table,))]


def _before_0024(tmp_path: Path) -> Path:
    """A migrations dir holding everything before 0024."""
    src = tmp_path / "before"
    src.mkdir()
    for mig in discover():
        if mig.version < 24:
            shutil.copy(MIGRATIONS_DIR / mig.filename, src / mig.filename)
    return src


def test_existing_users_backfilled(tmp_path: Path) -> None:
    conn = _open(tmp_path / "bf.sqlite")
    try:
        apply_migrations(conn, _before_0024(tmp_path))
        assert conn.execute("SELECT id FROM users").fetchall()[0]["id"] == 1  # seeded by 0001
        conn.execute("INSERT INTO users (id, name) VALUES (2, 'b')")
        applied = apply_migrations(conn)
        assert [m.version for m in applied] == [24]
        rows = conn.execute(
            "SELECT user_id, status, version, welcome_seen_at, scope, current_step,"
            " reoffer_dismissed_version, started_at, finished_at"
            " FROM guide_state ORDER BY user_id"
        ).fetchall()
        assert [r["user_id"] for r in rows] == [1, 2]
        for r in rows:
            assert (r["status"], r["version"], r["scope"]) == ("not_started", 1, "all")
            assert r["welcome_seen_at"] is not None
            assert r["welcome_seen_at"].endswith("Z")
            assert (r["current_step"], r["reoffer_dismissed_version"]) == (None, None)
            assert (r["started_at"], r["finished_at"]) == (None, None)
        assert conn.execute("SELECT count(*) FROM guide_steps").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM guide_tours_seen").fetchone()[0] == 0
    finally:
        conn.close()


def test_exact_columns(conn: sqlite3.Connection) -> None:
    assert _cols(conn, "guide_state") == [
        "user_id",
        "status",
        "current_step",
        "scope",
        "version",
        "welcome_seen_at",
        "reoffer_dismissed_version",
        "started_at",
        "finished_at",
        "updated_at",
    ]
    assert _cols(conn, "guide_steps") == [
        "id",
        "user_id",
        "step",
        "status",
        "done_at",
        "reason",
        "tasks_json",
    ]
    assert _cols(conn, "guide_tours_seen") == ["id", "user_id", "tour_id", "seen_at"]


def _second_user(conn: sqlite3.Connection) -> int:
    cur = conn.execute("INSERT INTO users (name) VALUES ('second')")
    assert cur.lastrowid is not None
    return cur.lastrowid


def test_state_status_check_and_one_row_per_user(conn: sqlite3.Connection) -> None:
    uid = _second_user(conn)
    conn.execute("INSERT INTO guide_state (user_id) VALUES (?)", (uid,))
    for status in ("not_started", "in_progress", "paused", "finished", "dismissed"):
        conn.execute("UPDATE guide_state SET status = ? WHERE user_id = ?", (status, uid))
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        conn.execute("UPDATE guide_state SET status = 'running' WHERE user_id = ?", (uid,))
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        conn.execute("INSERT INTO guide_state (user_id) VALUES (?)", (uid,))
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
        conn.execute("INSERT INTO guide_state (user_id) VALUES (999)")


def test_steps_check_unique_and_user_isolation(conn: sqlite3.Connection) -> None:
    other = _second_user(conn)
    ins = "INSERT INTO guide_steps (user_id, step, status) VALUES (?, ?, ?)"
    for status in ("todo", "done", "skipped", "unavailable"):
        conn.execute(ins, (1, f"s-{status}", status))
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        conn.execute(ins, (1, "bad", "finished"))
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        conn.execute(ins, (1, "s-todo", "done"))
    conn.execute(ins, (other, "s-todo", "done"))
    mine = conn.execute("SELECT step FROM guide_steps WHERE user_id = ? ORDER BY step", (other,))
    assert [r["step"] for r in mine] == ["s-todo"]
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
        conn.execute(ins, (999, "x", "todo"))


def test_tours_seen_unique_and_user_isolation(conn: sqlite3.Connection) -> None:
    other = _second_user(conn)
    ins = "INSERT INTO guide_tours_seen (user_id, tour_id) VALUES (?, ?)"
    conn.execute(ins, (1, "today"))
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        conn.execute(ins, (1, "today"))
    conn.execute(ins, (other, "today"))
    rows = conn.execute("SELECT user_id, tour_id FROM guide_tours_seen ORDER BY user_id")
    assert [tuple(r) for r in rows] == [(1, "today"), (other, "today")]


def test_round_trip_up_down_up(tmp_path: Path) -> None:
    conn = _open(tmp_path / "rt.sqlite")
    try:
        apply_migrations(conn)
        assert _tables(conn) >= GUIDE_TABLES
        for stmt in _split_sql_statements(DOWN_SQL.read_text(encoding="utf-8")):
            conn.execute(stmt)
        assert not GUIDE_TABLES & _tables(conn)
        assert "starter_badge_snapshots" in _tables(conn)
        conn.execute("DELETE FROM schema_migrations WHERE version = 24")
        apply_migrations(conn)
        assert _tables(conn) >= GUIDE_TABLES
    finally:
        conn.close()


MIGRATION_SQL = MIGRATIONS_DIR / "0024_guide.sql"
FROZEN_SHA256 = (
    "965be6707745f3c6b4a742ec87872ada324ee60e40a98e7c344f9d11f399cb5f"  # pragma: allowlist secret
)
DEMO_DB = Path(__file__).resolve().parents[2] / "data" / "demo.sqlite"
SEED_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "demo" / "seed_demo_guide.py"


def test_checksum_frozen_and_recorded(tmp_path: Path) -> None:
    assert hashlib.sha256(MIGRATION_SQL.read_bytes()).hexdigest() == FROZEN_SHA256
    conn = _open(tmp_path / "ck.sqlite")
    try:
        apply_migrations(conn)
        row = conn.execute(
            "SELECT filename, checksum FROM schema_migrations WHERE version = 24"
        ).fetchone()
        assert (row["filename"], row["checksum"]) == ("0024_guide.sql", FROZEN_SHA256)
    finally:
        conn.close()


def test_rehearsal_on_demo_copy(tmp_path: Path) -> None:
    db = tmp_path / "demo-copy.sqlite"
    shutil.copy(DEMO_DB, db)
    conn = _open(db)
    try:
        users = [r["id"] for r in conn.execute("SELECT id FROM users ORDER BY id")]
        apply_migrations(conn)
        rows = conn.execute(
            "SELECT user_id, status, version, welcome_seen_at FROM guide_state ORDER BY user_id"
        ).fetchall()
        assert [r["user_id"] for r in rows] == users
        assert [(r["status"], r["version"]) for r in rows] == [("not_started", 1)] * len(users)
        assert all(r["welcome_seen_at"] is not None for r in rows)
    finally:
        conn.close()


def _seed_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("seed_demo_guide", SEED_SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _seed_main() -> Callable[[list[str]], int]:
    main: Callable[[list[str]], int] = _seed_module().main
    return main


def _guide_rows(db: Path) -> list[tuple[object, ...]]:
    conn = _open(db)
    try:
        rows = conn.execute(
            "SELECT user_id, status, version, welcome_seen_at, finished_at FROM guide_state"
            " ORDER BY user_id"
        ).fetchall()
        return [tuple(r) for r in rows]
    finally:
        conn.close()


def test_demo_seed_finishes_guide_and_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "seeded.sqlite"
    shutil.copy(DEMO_DB, db)
    main = _seed_main()
    assert main(["--db", str(db)]) == 0
    first = _guide_rows(db)
    assert len(first) >= 1
    user_id, status, version, welcome, finished = first[0]
    assert (user_id, status, version) == (1, "finished", 1)
    assert welcome is not None
    assert finished is not None
    assert main(["--db", str(db)]) == 0
    assert _guide_rows(db) == first


def test_demo_seed_refuses_prod_basename(tmp_path: Path) -> None:
    db = tmp_path / _seed_module().PROD_BASENAME
    db.write_bytes(b"")
    assert _seed_main()(["--db", str(db)]) == 2
    assert db.read_bytes() == b""
