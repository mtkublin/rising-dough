"""T-GS01 - migration 0021 (goals, goal_allocations): schema, constraints, round trip.

Requirements section 12.1 G1.1 (goals, unique live name per user), G1.3
(signed allocation ledger, the second signed-amount exception, ADR-0008).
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
DOWN_SQL = MIGRATIONS_DIR / "down" / "0021_goals_down.sql"
GOAL_TABLES = {"goals", "goal_allocations"}
GOAL_INDEXES = {
    "ux_goals_user_name_live",
    "ix_goals_user_live_sort",
    "ix_goal_allocations_user_goal_live",
    "ix_goal_allocations_user_account_live",
}


def _settings(db: Path) -> Settings:
    return Settings(_env_file=None, database_url=f"sqlite:///{db.as_posix()}")


def _names(conn: sqlite3.Connection, kind: str) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = ?", (kind,)).fetchall()
    return {r["name"] for r in rows}


def _goal(conn: sqlite3.Connection, user_id: int, name: str, **over: object) -> int:
    vals: dict[str, object] = {"kind": "envelope", "target_amount": 100_000, "currency": "PLN"}
    vals.update(over)
    cur = conn.execute(
        "INSERT INTO goals (user_id, kind, name, target_amount, currency) VALUES (?, ?, ?, ?, ?)",
        (user_id, vals["kind"], name, vals["target_amount"], vals["currency"]),
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


def _second_user(conn: sqlite3.Connection) -> int:
    cur = conn.execute("INSERT INTO users (name) VALUES ('second')")
    assert cur.lastrowid is not None
    return cur.lastrowid


def test_round_trip_up_down_up(tmp_path: Path) -> None:
    conn = get_connection(_settings(tmp_path / "rt.sqlite"))
    try:
        apply_migrations(conn)
        assert _names(conn, "table") >= GOAL_TABLES
        assert _names(conn, "index") >= GOAL_INDEXES

        for stmt in _split_sql_statements(DOWN_SQL.read_text(encoding="utf-8")):
            conn.execute(stmt)
        assert not GOAL_TABLES & _names(conn, "table")
        assert not GOAL_INDEXES & _names(conn, "index")

        conn.execute("DELETE FROM schema_migrations WHERE version = 21")
        apply_migrations(conn)
        assert _names(conn, "table") >= GOAL_TABLES
        assert _names(conn, "index") >= GOAL_INDEXES
    finally:
        conn.close()


def test_duplicate_live_name_same_user_rejected(conn: sqlite3.Connection) -> None:
    _goal(conn, 1, "Holiday")
    with pytest.raises(sqlite3.IntegrityError, match=r"goals\.user_id, goals\.name"):
        _goal(conn, 1, "Holiday")
    count = conn.execute("SELECT COUNT(*) AS n FROM goals WHERE name = 'Holiday'").fetchone()["n"]
    assert count == 1


def test_same_name_second_user_ok(conn: sqlite3.Connection) -> None:
    other = _second_user(conn)
    _goal(conn, 1, "Holiday")
    _goal(conn, other, "Holiday")
    rows = conn.execute("SELECT user_id FROM goals WHERE name = 'Holiday' ORDER BY user_id")
    assert [r["user_id"] for r in rows] == [1, other]


def test_soft_deleted_name_reusable(conn: sqlite3.Connection) -> None:
    first = _goal(conn, 1, "Holiday")
    conn.execute("UPDATE goals SET deleted_at = '2026-01-01T00:00:00Z' WHERE id = ?", (first,))
    second = _goal(conn, 1, "Holiday")
    assert second != first
    live = conn.execute("SELECT id FROM goals WHERE deleted_at IS NULL").fetchall()
    assert [r["id"] for r in live] == [second]


@pytest.mark.parametrize("kind", ["", "ENVELOPE", "savings"])
def test_kind_check_rejects_unknown(conn: sqlite3.Connection, kind: str) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        _goal(conn, 1, "G", kind=kind)


@pytest.mark.parametrize("target", [0, -1, -50_000])
def test_target_amount_check_rejects_non_positive(conn: sqlite3.Connection, target: int) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        _goal(conn, 1, "G", target_amount=target)


def test_both_kinds_accepted_and_defaults(conn: sqlite3.Connection) -> None:
    _goal(conn, 1, "Env", kind="envelope")
    _goal(conn, 1, "NW", kind="net_worth", target_amount=1)
    rows = conn.execute(
        "SELECT kind, target_amount, sort_order, name_bidx, deadline, deleted_at "
        "FROM goals ORDER BY id"
    ).fetchall()
    assert [tuple(r) for r in rows] == [
        ("envelope", 100_000, 0, None, None, None),
        ("net_worth", 1, 0, None, None, None),
    ]


def test_allocation_signed_amounts_and_foreign_keys(conn: sqlite3.Connection) -> None:
    goal_id = _goal(conn, 1, "Holiday")
    account_id = conn.execute(
        "INSERT INTO accounts (user_id, name, currency, opening_balance) "
        "VALUES (1, 'Savings', 'PLN', 0)"
    ).lastrowid
    for amount in (50_000, -20_000):
        conn.execute(
            "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount) "
            "VALUES (1, ?, ?, '2026-12-01', ?)",
            (goal_id, account_id, amount),
        )
    total = conn.execute(
        "SELECT SUM(amount) AS s FROM goal_allocations WHERE goal_id = ?", (goal_id,)
    ).fetchone()["s"]
    assert total == 30_000

    conn.execute("PRAGMA foreign_keys = ON")
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        conn.execute(
            "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount) "
            "VALUES (1, 9999, ?, '2026-12-01', 1)",
            (account_id,),
        )
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        conn.execute(
            "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount) "
            "VALUES (1, ?, 9999, '2026-12-01', 1)",
            (goal_id,),
        )


def test_startup_migration_applies_on_demo_copy(tmp_path: Path) -> None:
    db = tmp_path / "demo-copy.sqlite"
    shutil.copy(DEMO_DB, db)
    startup_migrate.run_startup_migrations(_settings(db))
    conn = get_connection(_settings(db))
    try:
        assert _names(conn, "table") >= GOAL_TABLES
        assert _names(conn, "index") >= GOAL_INDEXES
        row = conn.execute("SELECT filename FROM schema_migrations WHERE version = 21").fetchone()
        assert row["filename"] == "0021_goals.sql"
        # the tracked demo DB carries the 6 sample goals since T-GS05c (4 live, 2 archived)
        assert conn.execute("SELECT COUNT(*) AS n FROM goals").fetchone()["n"] == 6
    finally:
        conn.close()
