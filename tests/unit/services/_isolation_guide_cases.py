"""Isolation cases for the guide state service (#333): one user's action never moves the other's."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from budget_planner.domain import guide as guide_domain
from budget_planner.repositories import guide as guide_repo
from budget_planner.services import guide
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_NOW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def _fresh(conn: sqlite3.Connection, user_id: int) -> None:
    """Start the user on chapter 2 so the user has a step row, and mark welcome seen."""
    guide.start(conn, user_id, _NOW, scope="all", done_steps=["account"])


def _other_untouched(conn: sqlite3.Connection) -> None:
    state = guide.state_for(conn, OTHER_ID)
    assert (state.status, state.current_step) == ("in_progress", "make_it_yours")
    assert state.steps == (("account", "done"),)


def _setup(conn: sqlite3.Connection) -> None:
    _fresh(conn, OWNER_ID)
    _fresh(conn, OTHER_ID)


@covers("guide.state_for")
def _case_state_for(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.pause(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).status == "paused"
    _other_untouched(conn)


@covers("guide.start")
def _case_start(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    state = guide.start(conn, OWNER_ID, _NOW, scope=3)
    assert state.current_step == "categories"
    _other_untouched(conn)


@covers("guide.next_step")
def _case_next_step(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.next_step(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).current_step == "account"
    _other_untouched(conn)


@covers("guide.back")
def _case_back(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.next_step(conn, OWNER_ID, _NOW)
    guide.back(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).current_step == "make_it_yours"
    _other_untouched(conn)


@covers("guide.skip")
def _case_skip(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.skip(conn, OWNER_ID, _NOW)
    assert guide_domain.step_status(guide.state_for(conn, OWNER_ID), "make_it_yours") == "skipped"
    _other_untouched(conn)


@covers("guide.pause")
def _case_pause(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.pause(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).status == "paused"
    _other_untouched(conn)


@covers("guide.resume")
def _case_resume(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.pause(conn, OWNER_ID, _NOW)
    guide.resume(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).status == "in_progress"
    _other_untouched(conn)


@covers("guide.stop")
def _case_stop(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.stop(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).status == "dismissed"
    _other_untouched(conn)


@covers("guide.finish")
def _case_finish(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.finish(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).status == "finished"
    _other_untouched(conn)


@covers("guide.mark_welcome_seen")
def _case_mark_welcome_seen(conn: sqlite3.Connection, world: World) -> None:
    del world
    conn.execute("UPDATE guide_state SET welcome_seen_at = NULL")  # pre-seeded rows count as seen
    _setup(conn)
    before = guide_repo.get_state(conn, OTHER_ID)
    guide.mark_welcome_seen(conn, OWNER_ID, _NOW)
    owner = guide_repo.get_state(conn, OWNER_ID)
    assert owner is not None and owner.welcome_seen_at == _NOW
    assert guide_repo.get_state(conn, OTHER_ID) == before
    assert before is not None and before.welcome_seen_at is None


@covers("guide.dismiss_reoffer")
def _case_dismiss_reoffer(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.dismiss_reoffer(conn, OWNER_ID)
    owner, other = guide_repo.get_state(conn, OWNER_ID), guide_repo.get_state(conn, OTHER_ID)
    assert owner is not None and owner.reoffer_dismissed_version == guide_domain.GUIDE_VERSION
    assert other is not None and other.reoffer_dismissed_version is None


@covers("guide.record_task")
def _case_record_task(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.record_task(conn, OWNER_ID, "salary", "t1")
    mine = guide_repo.get_step(conn, OWNER_ID, "salary")
    assert mine is not None and mine.tasks_json == '["t1"]'
    assert guide_repo.get_step(conn, OTHER_ID, "salary") is None
