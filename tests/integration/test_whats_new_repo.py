"""What's-new repository (#713): user-scoped reads, audited upserts."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from budget_planner.repositories import whats_new as repo

pytestmark = pytest.mark.integration

NOW = datetime(2027, 1, 2, 10, 0, tzinfo=UTC)
LATER = datetime(2027, 1, 3, 11, 30, tzinfo=UTC)


def _user(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
        (user_id, f"u{user_id}", f"u{user_id}@example.test", "x"),
    )


def _audit(conn: sqlite3.Connection) -> list[tuple[int, str, int | None]]:
    rows = conn.execute(
        "SELECT entity_id, operation, user_id FROM audit_log "
        "WHERE entity_type = 'whats_new_state' ORDER BY id"
    ).fetchall()
    return [(r["entity_id"], r["operation"], r["user_id"]) for r in rows]


def test_get_seen_is_none_without_row(conn: sqlite3.Connection) -> None:
    _user(conn, 7)
    assert repo.get_seen(conn, 7) is None


def test_set_seen_creates_then_updates_with_audit(conn: sqlite3.Connection) -> None:
    _user(conn, 7)
    repo.set_seen(conn, 7, "3.10.1", NOW)
    repo.set_seen(conn, 7, "3.11.0", LATER)
    row = repo.get_seen(conn, 7)
    assert row == repo.WhatsNewRow(user_id=7, seen_version="3.11.0", seen_at=LATER)
    assert _audit(conn) == [(7, "create", 7), (7, "update", 7)]
    raw = conn.execute("SELECT seen_version, seen_at FROM whats_new_state WHERE user_id = 7")
    stored = raw.fetchone()
    assert stored["seen_version"] == "3.11.0"
    assert stored["seen_at"].startswith("2027-01-03T11:30:00")


def test_set_seen_accepts_null_version(conn: sqlite3.Connection) -> None:
    _user(conn, 7)
    repo.set_seen(conn, 7, None, NOW)
    row = repo.get_seen(conn, 7)
    assert row is not None
    assert row.seen_version is None


def test_second_users_row_is_untouched(conn: sqlite3.Connection) -> None:
    _user(conn, 7)
    _user(conn, 8)
    repo.set_seen(conn, 8, "3.10.1", NOW)
    repo.set_seen(conn, 7, "3.11.0", LATER)
    other = repo.get_seen(conn, 8)
    assert other == repo.WhatsNewRow(user_id=8, seen_version="3.10.1", seen_at=NOW)
    assert repo.get_seen(conn, 9) is None
