"""Guide service (#333): transitions persisted in one transaction, user-scoped."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from budget_planner.domain import guide
from budget_planner.repositories import guide as guide_repo
from budget_planner.services import guide as guide_svc

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
USER = 7
OTHER = 8


def _user(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
        (user_id, f"u{user_id}", f"u{user_id}@example.test", "x"),
    )


def _two_users(conn: sqlite3.Connection) -> None:
    _user(conn, USER)
    _user(conn, OTHER)


def _snapshot(
    conn: sqlite3.Connection, user_id: int
) -> tuple[guide_repo.GuideStateRow | None, list[guide_repo.GuideStepRow]]:
    return guide_repo.get_state(conn, user_id), guide_repo.list_steps(conn, user_id)


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])  # noqa: S608  # fixed table names in this test


def test_new_user_is_not_started(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    state = guide_svc.state_for(conn, USER)
    assert (state.status, state.current_step, state.steps) == ("not_started", None, ())


def test_start_all_persists_first_step_and_version(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    guide_svc.start(conn, USER, NOW, scope="all")
    row = guide_repo.get_state(conn, USER)
    assert row is not None
    assert (row.status, row.current_step, row.scope, row.version) == (
        "in_progress",
        "make_it_yours",
        "all",
        guide.GUIDE_VERSION,
    )
    assert row.started_at == NOW
    audit = conn.execute(
        "SELECT operation, user_id FROM audit_log WHERE entity_type = 'guide_state'"
    ).fetchall()
    assert [(r["operation"], r["user_id"]) for r in audit] == [("create", USER)]


def test_start_chapter_and_derived_done_steps(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    state = guide_svc.start(conn, USER, NOW, scope=2, done_steps=["account"])
    assert state.current_step == "accounts_tour"
    row = guide_repo.get_state(conn, USER)
    assert row is not None and row.scope == "2"
    assert [(s.step, s.status, s.done_at) for s in guide_repo.list_steps(conn, USER)] == [
        ("account", "done", NOW)
    ]


def test_next_back_skip_roundtrip_through_the_db(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    guide_svc.start(conn, USER, NOW)
    guide_svc.next_step(conn, USER, NOW)
    state = guide_svc.state_for(conn, USER)
    assert state.current_step == "account"
    assert guide.step_status(state, "make_it_yours") == "done"
    guide_svc.skip(conn, USER, NOW)
    state = guide_svc.state_for(conn, USER)
    assert state.current_step == "accounts_tour"
    assert guide.step_status(state, "account") == "skipped"
    guide_svc.back(conn, USER, NOW)
    assert guide_svc.state_for(conn, USER).current_step == "account"


def test_pause_resume_and_stop_leave_user_data_alone(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    guide_svc.start(conn, USER, NOW)
    guide_svc.pause(conn, USER, NOW)
    assert guide_svc.state_for(conn, USER).status == "paused"
    guide_svc.resume(conn, USER, NOW)
    assert guide_svc.state_for(conn, USER).status == "in_progress"
    accounts, entries = _count(conn, "accounts"), _count(conn, "transactions")
    guide_svc.stop(conn, USER, NOW)
    row = guide_repo.get_state(conn, USER)
    assert row is not None and (row.status, row.current_step) == ("dismissed", None)
    assert (_count(conn, "accounts"), _count(conn, "transactions")) == (accounts, entries)


def test_chapter_end_is_never_persisted(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    state = guide_svc.start(conn, USER, NOW, scope=1)
    assert state.current_step == "make_it_yours"
    ended = guide_svc.next_step(conn, USER, NOW)
    assert guide.display_status(ended) == "chapter_done"  # transient result for display
    row = guide_repo.get_state(conn, USER)
    assert row is not None
    assert (row.status, row.current_step, row.scope) == ("paused", "account", "all")
    stored = guide_svc.state_for(conn, USER)
    assert stored.chapter_end is False
    assert guide.display_status(stored) == "paused"
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(guide_state)")}
    assert not {c for c in columns if "chapter" in c}
    guide_svc.resume(conn, USER, NOW)
    assert guide_svc.state_for(conn, USER).current_step == "account"


def test_finish_stores_version_and_finished_at(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    guide_svc.start(conn, USER, NOW, scope="all", done_steps=guide.STEP_KEYS[:-1])
    assert guide_svc.state_for(conn, USER).current_step == "today"
    guide_svc.finish(conn, USER, NOW)
    row = guide_repo.get_state(conn, USER)
    assert row is not None
    assert (row.status, row.version, row.finished_at) == ("finished", guide.GUIDE_VERSION, NOW)
    assert guide.step_status(guide_svc.state_for(conn, USER), "today") == "done"


def test_welcome_reoffer_and_tasks(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    guide_svc.mark_welcome_seen(conn, USER, NOW)
    guide_svc.mark_welcome_seen(conn, USER, datetime(2027, 1, 1, tzinfo=UTC))
    guide_svc.dismiss_reoffer(conn, USER)
    row = guide_repo.get_state(conn, USER)
    assert row is not None
    assert row.welcome_seen_at == NOW
    assert row.reoffer_dismissed_version == guide.GUIDE_VERSION
    guide_svc.record_task(conn, USER, "salary", "pick_category")
    guide_svc.record_task(conn, USER, "salary", "pick_category")
    guide_svc.record_task(conn, USER, "salary", "set_amount")
    step = guide_repo.get_step(conn, USER, "salary")
    assert step is not None
    assert (step.status, step.tasks_json) == ("todo", '["pick_category", "set_amount"]')


def test_a_second_users_rows_are_unchanged_by_every_action(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    guide_svc.start(conn, OTHER, NOW, done_steps=["account"])
    before = _snapshot(conn, OTHER)
    guide_svc.start(conn, USER, NOW)
    guide_svc.next_step(conn, USER, NOW)
    guide_svc.skip(conn, USER, NOW)
    guide_svc.back(conn, USER, NOW)
    guide_svc.pause(conn, USER, NOW)
    guide_svc.resume(conn, USER, NOW)
    guide_svc.mark_welcome_seen(conn, USER, NOW)
    guide_svc.record_task(conn, USER, "goal", "t")
    guide_svc.dismiss_reoffer(conn, USER)
    guide_svc.stop(conn, USER, NOW)
    guide_svc.start(conn, USER, NOW, scope=6)
    guide_svc.finish(conn, USER, NOW)
    assert _snapshot(conn, OTHER) == before


def _store(conn: sqlite3.Connection, status: str, key: str) -> None:
    _two_users(conn)
    guide_svc.start(conn, USER, NOW)
    conn.execute(
        "UPDATE guide_state SET status = ?, current_step = ? WHERE user_id = ?",
        (status, key, USER),
    )
    conn.execute(
        "INSERT INTO guide_steps (user_id, step, status, done_at) VALUES (?, 'gone', 'done', ?)",
        (USER, NOW.isoformat()),
    )


def test_paused_user_on_an_unknown_key_resumes_at_step_one(conn: sqlite3.Connection) -> None:
    _store(conn, "paused", "gone")
    state = guide_svc.state_for(conn, USER)
    assert (state.status, state.current_step) == ("paused", guide.STEP_KEYS[0])
    prog = guide_svc.progress(conn, USER)
    assert prog.resume_step == 1
    assert prog.done == 0  # the removed key's done row is not counted
    row = guide_repo.get_state(conn, USER)
    assert row is not None and row.current_step == "gone"  # read does not rewrite


def test_in_progress_user_on_an_unknown_key_maps_to_the_scope_start(
    conn: sqlite3.Connection,
) -> None:
    _store(conn, "in_progress", "gone")
    conn.execute("UPDATE guide_state SET scope = '3' WHERE user_id = ?", (USER,))
    state = guide_svc.state_for(conn, USER)
    assert (state.status, state.current_step) == ("in_progress", "categories")
