"""Guide service (#333): transitions persisted in one transaction, user-scoped; the stored
version 1 -> 2 key migration (#775)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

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
        "account",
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
    state = guide_svc.start(conn, USER, NOW, scope=1, done_steps=["account"])
    assert state.current_step == "accounts_tour"
    row = guide_repo.get_state(conn, USER)
    assert row is not None and row.scope == "1"
    assert [(s.step, s.status, s.done_at) for s in guide_repo.list_steps(conn, USER)] == [
        ("account", "done", NOW)
    ]


def test_next_back_skip_roundtrip_through_the_db(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    guide_svc.start(conn, USER, NOW)
    guide_svc.next_step(conn, USER, NOW)
    state = guide_svc.state_for(conn, USER)
    assert state.current_step == "accounts_tour"
    assert guide.step_status(state, "account") == "done"
    guide_svc.skip(conn, USER, NOW)
    state = guide_svc.state_for(conn, USER)
    assert state.current_step == "categories"
    assert guide.step_status(state, "accounts_tour") == "skipped"
    guide_svc.back(conn, USER, NOW)
    assert guide_svc.state_for(conn, USER).current_step == "accounts_tour"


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
    assert state.current_step == "account"
    guide_svc.next_step(conn, USER, NOW)
    ended = guide_svc.next_step(conn, USER, NOW)
    assert guide.display_status(ended) == "chapter_done"  # transient result for display
    row = guide_repo.get_state(conn, USER)
    assert row is not None
    assert (row.status, row.current_step, row.scope) == ("paused", "categories", "all")
    stored = guide_svc.state_for(conn, USER)
    assert stored.chapter_end is False
    assert guide.display_status(stored) == "paused"
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(guide_state)")}
    assert not {c for c in columns if "chapter" in c}
    guide_svc.resume(conn, USER, NOW)
    assert guide_svc.state_for(conn, USER).current_step == "categories"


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
    guide_svc.record_task(conn, USER, "pay", "pick_category")
    guide_svc.record_task(conn, USER, "pay", "pick_category")
    guide_svc.record_task(conn, USER, "pay", "set_amount")
    step = guide_repo.get_step(conn, USER, "pay")
    assert step is not None
    assert (step.status, step.tasks_json) == ("todo", '["pick_category", "set_amount"]')
    # the removed step 1's theme tick (theme-switch.js) records nothing and never fails
    guide_svc.record_task(conn, USER, "make_it_yours", "theme")
    assert guide_repo.get_step(conn, USER, "make_it_yours") is None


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


V1_TO_V2 = {
    "make_it_yours": "account",  # removed: the first open step (nothing done yet)
    "account": "account",
    "accounts_tour": "accounts_tour",
    "categories": "categories",
    "salary": "pay",
    "budget": "budget",
    "entry": "entry",
    "planned": "planned",
    "recurring": "bill",
    "ripple": "ripple",
    "goal": "goal",
    "today": "today",
}


def _store_v1(
    conn: sqlite3.Connection,
    user_id: int,
    status: str,
    key: str | None,
    rows: tuple[tuple[str, str, str | None], ...] = (),
    *,
    scope: str = "all",
) -> None:
    """A 3.9.0 state as the old release left it (raw SQL: the repository writes v2 keys only)."""
    conn.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version) "
        "VALUES (?, ?, ?, ?, 1)",
        (user_id, status, key, scope),
    )
    for step, step_status, tasks in rows:
        conn.execute(
            "INSERT INTO guide_steps (user_id, step, status, done_at, tasks_json) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, step, step_status, NOW.isoformat(), tasks),
        )


def _rows(conn: sqlite3.Connection, user_id: int) -> list[tuple[str, str, str | None]]:
    return [(s.step, s.status, s.tasks_json) for s in guide_repo.list_steps(conn, user_id)]


@pytest.mark.parametrize("old", sorted(V1_TO_V2))
def test_a_user_paused_on_each_v1_key_loads_at_the_mapped_step(
    conn: sqlite3.Connection, old: str
) -> None:
    _two_users(conn)
    _store_v1(conn, USER, "paused", old, ((old, "skipped", '["x"]'),))
    _store_v1(conn, OTHER, "paused", old, ((old, "skipped", '["x"]'),))
    other_before = _snapshot(conn, OTHER)
    state = guide_svc.state_for(conn, USER)
    assert (state.status, state.current_step, state.scope) == ("paused", V1_TO_V2[old], None)
    row = guide_repo.get_state(conn, USER)
    assert row is not None
    assert (row.current_step, row.version) == (V1_TO_V2[old], 1)  # stored; version untouched
    if old in guide.REMOVED_STEPS:
        assert _rows(conn, USER) == []
    else:  # a kept or renamed row carries its status and tasks to the v2 key
        assert _rows(conn, USER) == [(V1_TO_V2[old], "skipped", '["x"]')]
    assert _snapshot(conn, OTHER) == other_before  # a second user's v1 rows are untouched


def test_the_migration_is_audited_and_runs_once(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    _store_v1(
        conn,
        USER,
        "in_progress",
        "salary",
        (
            ("make_it_yours", "done", '["theme"]'),
            ("account", "done", None),
            ("salary", "todo", None),
        ),
    )
    guide_svc.state_for(conn, USER)
    audit = conn.execute(
        "SELECT entity_type, operation, user_id FROM audit_log ORDER BY id"
    ).fetchall()
    assert [(r["entity_type"], r["operation"], r["user_id"]) for r in audit] == [
        ("guide_step", "delete", USER),
        ("guide_step", "update", USER),
        ("guide_state", "update", USER),
    ]
    assert _rows(conn, USER) == [("account", "done", None), ("pay", "todo", None)]
    guide_svc.state_for(conn, USER)
    assert _count(conn, "audit_log") == 3  # a migrated state is not written again


def test_a_removed_current_step_moves_to_the_first_open_step(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    _store_v1(
        conn,
        USER,
        "in_progress",
        "make_it_yours",
        (("account", "done", None), ("accounts_tour", "done", None), ("salary", "done", None)),
    )
    state = guide_svc.state_for(conn, USER)
    assert state.current_step == "categories"
    assert state.steps == (("account", "done"), ("accounts_tour", "done"), ("pay", "done"))
    assert guide_svc.progress(conn, USER).done == 3
    guide_svc.next_step(conn, USER, NOW)  # the migrated run moves on without a crash
    assert guide_svc.state_for(conn, USER).current_step == "entry"


def test_a_v1_chapter_run_continues_on_the_whole_guide(conn: sqlite3.Connection) -> None:
    """3.9.0 chapter 3 held the budget; in version 2 the budget is in chapter 5."""
    _two_users(conn)
    _store_v1(conn, USER, "in_progress", "budget", (("categories", "done", None),), scope="3")
    state = guide_svc.state_for(conn, USER)
    assert (state.current_step, state.scope) == ("budget", None)
    after = guide_svc.next_step(conn, USER, NOW)
    assert after.current_step == "one_month"


def test_a_finished_v1_user_keeps_done_rows_under_the_new_keys(conn: sqlite3.Connection) -> None:
    _two_users(conn)
    _store_v1(
        conn,
        USER,
        "finished",
        None,
        (("make_it_yours", "done", None), ("recurring", "done", None), ("goal", "done", None)),
    )
    state = guide_svc.state_for(conn, USER)
    assert (state.status, state.current_step) == ("finished", None)
    assert state.steps == (("bill", "done"), ("goal", "done"))
    assert _rows(conn, USER) == [("bill", "done", None), ("goal", "done", None)]


def test_a_paused_user_on_an_unknown_key_resumes_at_the_first_open_step(
    conn: sqlite3.Connection,
) -> None:
    _two_users(conn)
    _store_v1(conn, USER, "paused", "gone", (("gone", "done", None), ("account", "done", None)))
    state = guide_svc.state_for(conn, USER)
    assert (state.status, state.current_step) == ("paused", "accounts_tour")
    prog = guide_svc.progress(conn, USER)
    assert prog.resume_step == 2
    assert prog.done == 1  # the unknown key's done row is dropped, not counted
    assert _rows(conn, USER) == [("account", "done", None)]
