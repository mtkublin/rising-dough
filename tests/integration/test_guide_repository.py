"""Guide repository (#333): user-scoped reads, audited upserts."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from budget_planner.repositories import guide as guide_repo

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def _user(conn: sqlite3.Connection, user_id: int) -> None:
    if not conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone():
        conn.execute(
            "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
            (user_id, f"u{user_id}", f"u{user_id}@example.test", "x"),
        )


def _state(user_id: int, status: str = "in_progress") -> guide_repo.GuideStateRow:
    return guide_repo.GuideStateRow(
        user_id=user_id,
        status=status,
        current_step="account",
        scope="all",
        version=2,
        welcome_seen_at=None,
        reoffer_dismissed_version=None,
        started_at=NOW,
        finished_at=None,
    )


def _audit(conn: sqlite3.Connection, entity_type: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT entity_id, operation, user_id FROM audit_log WHERE entity_type = ? ORDER BY id",
        (entity_type,),
    ).fetchall()


def test_save_state_creates_then_updates_with_audit(conn: sqlite3.Connection) -> None:
    _user(conn, 7)
    assert guide_repo.get_state(conn, 7) is None
    guide_repo.save_state(conn, 7, _state(7))
    guide_repo.save_state(conn, 7, _state(7, "paused"))
    row = guide_repo.get_state(conn, 7)
    assert row is not None
    assert (row.status, row.current_step, row.scope, row.version) == (
        "paused",
        "account",
        "all",
        2,
    )
    assert row.started_at == NOW
    ops = [(r["entity_id"], r["operation"], r["user_id"]) for r in _audit(conn, "guide_state")]
    assert ops == [(7, "create", 7), (7, "update", 7)]


def test_save_step_upserts_one_row_per_step_with_audit(conn: sqlite3.Connection) -> None:
    _user(conn, 1)
    first = guide_repo.save_step(
        conn, 1, "account", status="done", done_at=NOW, reason="derived", tasks_json=None
    )
    again = guide_repo.save_step(
        conn, 1, "account", status="skipped", done_at=None, reason=None, tasks_json='["a"]'
    )
    assert again.id == first.id
    steps = guide_repo.list_steps(conn, 1)
    assert [(s.step, s.status, s.tasks_json) for s in steps] == [("account", "skipped", '["a"]')]
    ops = [(r["entity_id"], r["operation"]) for r in _audit(conn, "guide_step")]
    assert ops == [(first.id, "create"), (first.id, "update")]


def test_reads_and_writes_never_touch_another_users_rows(conn: sqlite3.Connection) -> None:
    _user(conn, 1)
    _user(conn, 2)
    guide_repo.save_state(conn, 2, _state(2, "finished"))
    guide_repo.save_step(conn, 2, "goal", status="done", done_at=NOW, reason=None, tasks_json=None)
    before = guide_repo.get_state(conn, 2)
    guide_repo.save_state(conn, 1, _state(1))
    guide_repo.save_step(
        conn, 1, "goal", status="skipped", done_at=None, reason=None, tasks_json=None
    )
    assert guide_repo.get_state(conn, 2) == before
    assert [(s.step, s.status) for s in guide_repo.list_steps(conn, 2)] == [("goal", "done")]
    assert [(s.step, s.status) for s in guide_repo.list_steps(conn, 1)] == [("goal", "skipped")]
    assert guide_repo.get_step(conn, 1, "goal") is not None
    assert guide_repo.get_step(conn, 3, "goal") is None


def test_save_state_refuses_a_row_of_another_user(conn: sqlite3.Connection) -> None:
    _user(conn, 1)
    with pytest.raises(ValueError, match="another user"):
        guide_repo.save_state(conn, 1, _state(2))


def test_rename_and_delete_step_move_only_the_callers_rows_with_audit(
    conn: sqlite3.Connection,
) -> None:
    """The v1 -> v2 key map (#775): `salary` moves to `pay`, `make_it_yours` is deleted."""
    _user(conn, 1)
    _user(conn, 2)
    for user_id in (1, 2):
        guide_repo.save_step(
            conn, user_id, "salary", status="done", done_at=NOW, reason=None, tasks_json='["a"]'
        )
        guide_repo.save_step(
            conn,
            user_id,
            "make_it_yours",
            status="skipped",
            done_at=None,
            reason=None,
            tasks_json=None,
        )
    before = [(s.step, s.status, s.tasks_json) for s in guide_repo.list_steps(conn, 2)]
    moved = guide_repo.rename_step(conn, 1, "salary", "pay")
    assert moved is not None and (moved.step, moved.status, moved.done_at, moved.tasks_json) == (
        "pay",
        "done",
        NOW,
        '["a"]',
    )
    guide_repo.delete_step(conn, 1, "make_it_yours")
    assert guide_repo.rename_step(conn, 1, "salary", "pay") is None  # nothing left to move
    guide_repo.delete_step(conn, 1, "make_it_yours")  # a missing row changes nothing
    assert [(s.step, s.status) for s in guide_repo.list_steps(conn, 1)] == [("pay", "done")]
    assert [(s.step, s.status, s.tasks_json) for s in guide_repo.list_steps(conn, 2)] == before
    ops = [(r["operation"], r["user_id"]) for r in _audit(conn, "guide_step")]
    assert ops[-2:] == [("update", 1), ("delete", 1)]
