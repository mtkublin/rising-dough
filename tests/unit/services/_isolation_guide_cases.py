"""Isolation cases for the guide state service (#333): one user's action never moves the other's."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from unittest.mock import patch

from budget_planner.domain import guide as guide_domain
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import goals as goals_repo, guide as guide_repo
from budget_planner.services import (
    guide,
    guide_facts,
    guide_tasks,
    guide_tours,
    preferences as preferences_svc,
)
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, WORLD_TODAY, World

_NOW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
# the two-user world gives each user an account, own categories, an income and an expense rule,
# a budget, an entry and a planned row, but no goal
_DERIVED = ("account", "categories", "entry", "pay", "anchor", "bill", "planned", "budget")


def _fresh(conn: sqlite3.Connection, user_id: int) -> None:
    """Start the user on the whole guide so the user has step rows (step 1 is done)."""
    guide.start(conn, user_id, _NOW, scope="all", done_steps=["account"])


def _other_untouched(conn: sqlite3.Connection) -> None:
    state = guide.state_for(conn, OTHER_ID)
    assert (state.status, state.current_step) == ("in_progress", "accounts_tour")
    assert state.steps == tuple((k, "done") for k in _DERIVED)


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
    state = guide.start(conn, OWNER_ID, _NOW, scope=2)
    # chapter 2 (categories) is already true from the owner's data
    assert (state.status, state.current_step, state.chapter_end) == ("paused", "entry", True)
    _other_untouched(conn)


@covers("guide.next_step")
def _case_next_step(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.next_step(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).current_step == "categories"
    _other_untouched(conn)


@covers("guide.back")
def _case_back(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.next_step(conn, OWNER_ID, _NOW)
    guide.back(conn, OWNER_ID, _NOW)
    assert guide.state_for(conn, OWNER_ID).current_step == "accounts_tour"
    _other_untouched(conn)


@covers("guide.skip")
def _case_skip(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.skip(conn, OWNER_ID, _NOW)
    assert guide_domain.step_status(guide.state_for(conn, OWNER_ID), "accounts_tour") == "skipped"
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
    guide.record_task(conn, OWNER_ID, "ripple", "t1")
    mine = guide_repo.get_step(conn, OWNER_ID, "ripple")
    assert mine is not None and mine.tasks_json == '["t1"]'
    assert guide_repo.get_step(conn, OTHER_ID, "ripple") is None


@covers("guide.recorded_tasks")
def _case_recorded_tasks(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.record_task(conn, OWNER_ID, "one_month", "override")
    assert guide.recorded_tasks(conn, OWNER_ID, "one_month") == ("override",)
    assert guide.recorded_tasks(conn, OTHER_ID, "one_month") == ()


@covers("guide.refresh")
def _case_refresh(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    goals_repo.insert_goal(
        conn,
        OWNER_ID,
        NewGoal(kind=GoalKind.NET_WORTH, name="g", target_amount=1000, currency="PLN"),
    )
    state = guide.refresh(conn, OWNER_ID, _NOW)
    assert guide_domain.step_status(state, "goal") == "done"
    _other_untouched(conn)


@covers("guide.start_over")
def _case_start_over(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    state = guide.start_over(conn, OWNER_ID, _NOW)
    # only the owner's data-true rules stay done; the tour-less steps reset
    assert state.steps == tuple((k, "done") for k in _DERIVED)
    _other_untouched(conn)


@covers("guide.progress")
def _case_progress(conn: sqlite3.Connection, world: World) -> None:
    del world
    goals_repo.insert_goal(
        conn,
        OTHER_ID,
        NewGoal(kind=GoalKind.NET_WORTH, name="theirs", target_amount=1000, currency="PLN"),
    )
    mine, theirs = guide.progress(conn, OWNER_ID), guide.progress(conn, OTHER_ID)
    assert (mine.done, theirs.done, mine.total) == (len(_DERIVED), len(_DERIVED) + 1, 15)
    assert theirs.chapters[5].done == mine.chapters[5].done + 1  # chapter 6 holds the goal


@covers("guide_facts.build")
def _case_facts_build(conn: sqlite3.Connection, world: World) -> None:
    del world
    goals_repo.insert_goal(
        conn,
        OTHER_ID,
        NewGoal(kind=GoalKind.NET_WORTH, name="theirs", target_amount=1000, currency="PLN"),
    )
    mine, theirs = (
        guide_facts.build(conn, OWNER_ID, WORLD_TODAY),
        guide_facts.build(conn, OTHER_ID, WORLD_TODAY),
    )
    assert (mine.goals, theirs.goals) == (0, 1)
    assert (mine.accounts, mine.actual_entries, mine.planned_entries) == (1, 1, 1)


@covers("guide.running_step_done")
def _case_running_step_done(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.next_step(conn, OWNER_ID, _NOW)  # the owner is on `categories`, true from their data
    assert guide.running_step_done(conn, OWNER_ID) == "categories"
    guide.pause(conn, OWNER_ID, _NOW)
    assert guide.running_step_done(conn, OWNER_ID) is None  # no card, no hold-back
    _other_untouched(conn)


@covers("guide.mark_tour_seen")
def _case_mark_tour_seen(conn: sqlite3.Connection, world: World) -> None:
    del world
    guide.mark_tour_seen(conn, OWNER_ID, "paid-by")
    guide.mark_tour_seen(conn, OWNER_ID, "paid-by")  # a repeat changes nothing
    rows = conn.execute("SELECT user_id, tour_id FROM guide_tours_seen").fetchall()
    assert [tuple(r) for r in rows] == [(OWNER_ID, "paid-by")]
    assert guide_repo.get_tour_seen(conn, OTHER_ID, "paid-by") is None


@covers("guide.tour_seen")
def _case_tour_seen(conn: sqlite3.Connection, world: World) -> None:
    del world
    guide.mark_tour_seen(conn, OTHER_ID, "feedback")
    assert guide.tour_seen(conn, OTHER_ID, "feedback") is True
    assert guide.tour_seen(conn, OWNER_ID, "feedback") is False


@covers("guide_facts.anchor_period")
def _case_anchor_period(conn: sqlite3.Connection, world: World) -> None:
    del world
    mine = guide_facts.anchor_period(conn, OWNER_ID, WORLD_TODAY)
    assert mine is not None
    assert mine.start <= WORLD_TODAY < mine.end
    preferences_svc.set_income_anchor_category_id(conn, OTHER_ID, None)  # theirs changes, not mine
    assert guide_facts.anchor_period(conn, OWNER_ID, WORLD_TODAY) == mine
    theirs = guide_facts.anchor_period(conn, OTHER_ID, WORLD_TODAY)
    assert theirs is None or theirs.day != 0


@covers("guide_facts.anchor_preview")
def _case_anchor_preview(conn: sqlite3.Connection, world: World) -> None:
    del world
    mine = guide_facts.anchor_preview(conn, OWNER_ID, WORLD_TODAY)
    assert mine is not None
    assert mine.payday.start <= WORLD_TODAY < mine.payday.end
    preferences_svc.set_income_anchor_category_id(conn, OTHER_ID, None)  # theirs changes, not mine
    assert guide_facts.anchor_preview(conn, OWNER_ID, WORLD_TODAY) == mine


@covers("guide.running_step")
def _case_running_step(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    assert guide.running_step(conn, OWNER_ID) == "accounts_tour"
    guide.pause(conn, OWNER_ID, _NOW)
    assert guide.running_step(conn, OWNER_ID) is None
    assert guide.running_step(conn, OTHER_ID) == "accounts_tour"  # theirs keeps running


@covers("guide.focus_facts")
def _case_focus_facts(conn: sqlite3.Connection, world: World) -> None:
    _setup(conn)
    mine = guide.focus_facts(conn, OWNER_ID, WORLD_TODAY, ("accounts_tour",))
    theirs = guide.focus_facts(conn, OTHER_ID, WORLD_TODAY, ("accounts_tour",))
    assert mine is not None
    assert theirs is not None
    assert mine.focus_account_id == world.owner.account_id
    assert theirs.focus_account_id == world.other.account_id
    assert mine.focus_account_id != theirs.focus_account_id
    guide.pause(conn, OWNER_ID, _NOW)
    assert (
        guide.focus_facts(conn, OWNER_ID, WORLD_TODAY, ("accounts_tour",)) is None
    )  # no run, no focus
    assert guide.focus_facts(conn, OTHER_ID, WORLD_TODAY, ("accounts_tour",)) is not None


@covers("guide.tour_opened")
def _case_tour_opened(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.tour_opened(conn, OWNER_ID, _NOW, "ripple")  # the owner is not on that step
    assert guide_domain.step_status(guide.state_for(conn, OWNER_ID), "ripple") == "todo"
    guide.tour_opened(conn, OTHER_ID, _NOW, "ripple")
    assert guide_domain.step_status(guide.state_for(conn, OWNER_ID), "ripple") == "todo"
    _other_untouched(conn)


@covers("guide.defer_welcome")
def _case_defer_welcome(conn: sqlite3.Connection, world: World) -> None:
    del world
    conn.execute("UPDATE guide_state SET welcome_seen_at = NULL")  # pre-seeded rows count as seen
    _setup(conn)
    guide.defer_welcome(conn, OWNER_ID, _NOW)
    assert guide.is_deferred(conn, OWNER_ID) is True
    assert guide.is_deferred(conn, OTHER_ID) is False
    other = guide_repo.get_state(conn, OTHER_ID)
    assert other is not None and other.welcome_seen_at is None


@covers("guide.is_deferred")
def _case_is_deferred(conn: sqlite3.Connection, world: World) -> None:
    del world
    guide.defer_welcome(conn, OTHER_ID, _NOW)
    assert (guide.is_deferred(conn, OWNER_ID), guide.is_deferred(conn, OTHER_ID)) == (False, True)


@covers("guide.welcome_unseen")
def _case_welcome_unseen(conn: sqlite3.Connection, world: World) -> None:
    del world
    conn.execute("UPDATE guide_state SET welcome_seen_at = NULL WHERE user_id = ?", (OTHER_ID,))
    assert guide.welcome_unseen(conn, OWNER_ID) is False  # the pre-seeded row counts as seen
    assert guide.welcome_unseen(conn, OTHER_ID) is True


@covers("guide.dismiss_offer")
def _case_dismiss_offer(conn: sqlite3.Connection, world: World) -> None:
    del world
    guide.dismiss_offer(conn, OWNER_ID)
    assert guide.state_for(conn, OWNER_ID).status == "dismissed"
    assert guide.state_for(conn, OTHER_ID).status == "not_started"


def _both_finished_on_v1(conn: sqlite3.Connection) -> None:
    _setup(conn)
    conn.execute(
        "UPDATE guide_state SET status = 'finished', current_step = NULL, version = 1,"
        " started_at = '2026-01-02T00:00:00Z'"
    )


@covers("guide.reoffer_steps")
def _case_reoffer_steps(conn: sqlite3.Connection, world: World) -> None:
    del world
    _both_finished_on_v1(conn)
    conn.execute(
        "UPDATE guide_state SET reoffer_dismissed_version = 2 WHERE user_id = ?", (OTHER_ID,)
    )
    with (
        patch.object(guide_domain, "GUIDE_VERSION", 2),
        patch.object(guide_domain, "STEP_CHANGED_IN", (("goal", 2),)),
    ):
        assert guide.reoffer_steps(conn, OWNER_ID) == ("goal",)
        assert guide.reoffer_steps(conn, OTHER_ID) == ()


@covers("guide.start_changed")
def _case_start_changed(conn: sqlite3.Connection, world: World) -> None:
    del world
    _both_finished_on_v1(conn)
    changed = (("goal", 2),)
    with (
        patch.object(guide_domain, "GUIDE_VERSION", 2),
        patch.object(guide_domain, "STEP_CHANGED_IN", changed),
    ):
        state = guide.start_changed(conn, OWNER_ID, _NOW)
    assert (state.status, state.current_step, state.version) == ("in_progress", "goal", 2)
    other = guide.state_for(conn, OTHER_ID)
    assert (other.status, other.version) == ("finished", 1)


@covers("guide_tasks.record_task")
def _case_tasks_record_task(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide_tasks.record_task(conn, OWNER_ID, "planned", "promote")
    mine = guide_repo.get_step(conn, OWNER_ID, "planned")
    assert mine is not None and mine.tasks_json == '["promote"]'
    other = guide_repo.get_step(conn, OTHER_ID, "planned")
    assert other is None or other.tasks_json is None


@covers("guide_tasks.record_task_if_active")
def _case_tasks_record_task_if_active(conn: sqlite3.Connection, world: World) -> None:
    del world
    _setup(conn)
    guide.pause(conn, OTHER_ID, _NOW)
    guide_tasks.record_task_if_active(conn, OWNER_ID, "planned", "promote")
    guide_tasks.record_task_if_active(conn, OTHER_ID, "planned", "promote")
    mine = guide_repo.get_step(conn, OWNER_ID, "planned")
    assert mine is not None and mine.tasks_json == '["promote"]'
    other = guide_repo.get_step(conn, OTHER_ID, "planned")
    assert other is None or other.tasks_json is None


@covers("guide_tours.open_on_first_visit")
def _case_open_on_first_visit(conn: sqlite3.Connection, world: World) -> None:
    del world
    assert (
        guide_tours.open_on_first_visit(
            conn, OWNER_ID, "/accounts", blocked=False, ready=lambda: True
        )
        is True
    )
    assert (
        guide_tours.open_on_first_visit(
            conn, OWNER_ID, "/accounts", blocked=False, ready=lambda: True
        )
        is False
    )
    assert guide_repo.get_tour_seen(conn, OTHER_ID, "/accounts") is None
    assert (
        guide_tours.open_on_first_visit(
            conn, OTHER_ID, "/accounts", blocked=True, ready=lambda: True
        )
        is False
    )
    assert guide_repo.get_tour_seen(conn, OTHER_ID, "/accounts") is None


@covers("guide_tours.mark_seen")
def _case_tours_mark_seen(conn: sqlite3.Connection, world: World) -> None:
    del world
    guide_tours.mark_seen(conn, OWNER_ID, "/ledger")
    assert [r.tour_id for r in guide_repo.list_tours_seen(conn, OWNER_ID)] == ["/ledger"]
    assert guide_repo.list_tours_seen(conn, OTHER_ID) == []


@covers("guide_tours.seen_count")
def _case_seen_count(conn: sqlite3.Connection, world: World) -> None:
    del world
    guide_tours.mark_seen(conn, OWNER_ID, "/ledger")
    guide_tours.mark_seen(conn, OWNER_ID, "/today")
    assert guide_tours.seen_count(conn, OWNER_ID, {"/ledger", "/plan"}) == 1
    assert guide_tours.seen_count(conn, OTHER_ID, {"/ledger", "/today"}) == 0


@covers("guide_tours.reset")
def _case_tours_reset(conn: sqlite3.Connection, world: World) -> None:
    del world
    guide_tours.mark_seen(conn, OWNER_ID, "/ledger")
    guide_tours.mark_seen(conn, OTHER_ID, "/ledger")
    assert guide_tours.reset(conn, OWNER_ID) == 1
    assert guide_repo.list_tours_seen(conn, OWNER_ID) == []
    assert [r.tour_id for r in guide_repo.list_tours_seen(conn, OTHER_ID)] == ["/ledger"]


@covers("preferences.get_tours_auto")
def _case_get_tours_auto(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences_svc.set_tours_auto(conn, OTHER_ID, on=False)
    assert preferences_svc.get_tours_auto(conn, OTHER_ID) is False
    assert preferences_svc.get_tours_auto(conn, OWNER_ID) is True


@covers("preferences.set_tours_auto")
def _case_set_tours_auto(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences_svc.set_tours_auto(conn, OWNER_ID, on=False)
    assert preferences_svc.get_tours_auto(conn, OWNER_ID) is False
    assert preferences_svc.get_tours_auto(conn, OTHER_ID) is True
