"""Guide state service: applies the domain transitions and persists them (ADR-0192).

Each public action reads the caller's state, applies one `domain.guide` transition and writes
the result in one `db_transaction` (G8). `chapter_end` is transient and never persisted: the
transition's `paused` status and next-chapter `current_step` are what is stored. The clock
comes in as `now`; completion facts (`done_steps`) are the caller's input (#334).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Literal

from budget_planner import clock
from budget_planner.domain import guide
from budget_planner.domain.guide import GuideFacts
from budget_planner.domain.preferences import PREF_GUIDE_LATER, PREF_STARTER_WELCOMED
from budget_planner.repositories import guide as guide_repo, preferences as preferences_repo
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import guide_facts

_ALL = "all"


def _scope_from_text(text: str) -> int | None:
    return None if text == _ALL else int(text)


def _blank_row_or_blank(user_id: int) -> guide_repo.GuideStateRow:
    return guide_repo.GuideStateRow(
        user_id=user_id,
        status="not_started",
        current_step=None,
        scope=_ALL,
        version=guide.GUIDE_VERSION,
        welcome_seen_at=None,
        reoffer_dismissed_version=None,
        started_at=None,
        finished_at=None,
    )


def _row_or_blank(conn: sqlite3.Connection, user_id: int) -> guide_repo.GuideStateRow:
    return guide_repo.get_state(conn, user_id) or _blank_row_or_blank(user_id)


def _step_status(text: str) -> guide.StepStatus:
    if text == "done":
        return "done"
    if text == "skipped":
        return "skipped"
    if text == "unavailable":
        return "unavailable"
    return "todo"


def _parse_status(text: str) -> guide.GuideStatus:
    if text == "in_progress":
        return "in_progress"
    if text == "paused":
        return "paused"
    if text == "dismissed":
        return "dismissed"
    if text == "finished":
        return "finished"
    return "not_started"


def _steps_of(
    rows: Iterable[guide_repo.GuideStepRow],
) -> tuple[tuple[str, guide.StepStatus], ...]:
    by_key = {s.step: _step_status(s.status) for s in rows}
    # `todo` is the absence of a mark in the domain state
    return tuple((k, by_key[k]) for k in guide.STEP_KEYS if by_key.get(k, "todo") != "todo")


def _stored_steps(
    conn: sqlite3.Connection, user_id: int
) -> tuple[tuple[str, guide.StepStatus], ...]:
    return state_for(conn, user_id).steps


def _migrate(
    conn: sqlite3.Connection,
    user_id: int,
    row: guide_repo.GuideStateRow | None,
    rows: list[guide_repo.GuideStepRow],
) -> tuple[guide_repo.GuideStateRow | None, list[guide_repo.GuideStepRow]]:
    """Store the catalogue's key map for this user (GU1.7, version 1 -> 2), in one transaction.

    Renamed rows move to their new key, removed and unknown ones are deleted, and a current
    step on a removed key moves to the first open step (stored done plus done from data).
    Only this user's rows are read or written; `version` is left alone (the re-offer reads it).
    """
    current = row.current_step if row is not None else None
    scope = _scope_from_text(row.scope) if row is not None else None
    done = _done_for_removed(conn, user_id, current, rows)
    plan = guide.migrate_stored(current, scope, [r.step for r in rows], done)
    with db_transaction(conn):
        for key in plan.drops:
            guide_repo.delete_step(conn, user_id, key)
        for old, new in plan.renames:
            guide_repo.rename_step(conn, user_id, old, new)
        if row is not None and (plan.current_step, plan.scope) != (current, scope):
            scope_text = _ALL if plan.scope is None else str(plan.scope)
            row = guide_repo.save_state(
                conn, user_id, replace(row, current_step=plan.current_step, scope=scope_text)
            )
    return row, guide_repo.list_steps(conn, user_id)


def _done_for_removed(
    conn: sqlite3.Connection,
    user_id: int,
    current: str | None,
    rows: list[guide_repo.GuideStepRow],
) -> set[str]:
    """The done steps (stored, under their new keys, plus from data) that pick the first open
    step for a current step on a removed key; empty (no facts read) for any other state."""
    renames = dict(guide.STEP_RENAMES)
    if current is None or current in guide.STEP_KEYS or current in renames:
        return set()
    done = {renames.get(r.step, r.step) for r in rows if r.status == "done"}
    return done | set(guide.derived_done_steps(_facts(conn, user_id)))


def state_for(conn: sqlite3.Connection, user_id: int) -> guide.GuideState:
    """The caller's guide state; a user with no row is `not_started`.

    Stored keys of an older catalogue are migrated (and written) on the first read.
    """
    stored = guide_repo.get_state(conn, user_id)
    rows = guide_repo.list_steps(conn, user_id)
    if guide.needs_migration(
        stored.current_step if stored is not None else None,
        _scope_from_text(stored.scope) if stored is not None else None,
        (r.step for r in rows),
    ):
        stored, rows = _migrate(conn, user_id, stored, rows)
    row = stored or _blank_row_or_blank(user_id)
    return guide.GuideState(
        status=_parse_status(row.status),
        current_step=row.current_step,
        scope=_scope_from_text(row.scope),
        steps=_steps_of(rows),
        version=row.version,
        reoffer_dismissed_version=row.reoffer_dismissed_version or 0,
    )


def _persist(
    conn: sqlite3.Connection,
    user_id: int,
    after: guide.GuideState,
    now: datetime,
    *,
    started: bool = False,
) -> guide.GuideState:
    """Write the state row and every step row that changed. `chapter_end` is dropped."""
    with db_transaction(conn):
        _write_state_row(conn, user_id, after, now, started=started)
        _write_changed_steps(conn, user_id, after, now)
    return after


def _write_state_row(
    conn: sqlite3.Connection,
    user_id: int,
    after: guide.GuideState,
    now: datetime,
    *,
    started: bool,
) -> None:
    row = _row_or_blank(conn, user_id)
    finished_now = after.status == "finished" and row.status != "finished"
    guide_repo.save_state(
        conn,
        user_id,
        replace(
            row,
            status=after.status,
            current_step=after.current_step,
            scope=_ALL if after.scope is None else str(after.scope),
            version=guide.GUIDE_VERSION if started or finished_now else row.version,
            started_at=now if started else row.started_at,
            finished_at=now if finished_now else row.finished_at,
        ),
    )


def _write_changed_steps(
    conn: sqlite3.Connection, user_id: int, after: guide.GuideState, now: datetime
) -> None:
    stored = {s.step: s for s in guide_repo.list_steps(conn, user_id)}
    wanted = dict(after.steps)
    for key in guide.STEP_KEYS:
        new_status = wanted.get(key, "todo")
        old = stored.get(key)
        if new_status == (old.status if old is not None else "todo"):
            continue
        guide_repo.save_step(
            conn,
            user_id,
            key,
            status=new_status,
            done_at=now if new_status == "done" else None,
            reason=old.reason if old is not None else None,
            tasks_json=old.tasks_json if old is not None else None,
        )


def start(
    conn: sqlite3.Connection,
    user_id: int,
    now: datetime,
    *,
    scope: int | Literal["all"] | None = "all",
    done_steps: Iterable[str] = (),
) -> guide.GuideState:
    """Begin a run on the whole guide (`'all'`) or one chapter; stores `GUIDE_VERSION`.

    Every rule is evaluated against the user's data (plus `done_steps`), the newly true steps
    are stored done, and the run opens on the first step of the scope that is not done.
    """
    chapter = None if scope is None or scope == _ALL else int(scope)
    with db_transaction(conn):
        stored_done = {k for k, s in _stored_steps(conn, user_id) if s == "done"}
        derived = guide.derived_done_steps(_facts(conn, user_id))
        after = guide.start(
            chapter, stored_done | set(derived) | set(done_steps), guide.GUIDE_VERSION
        )
        return _persist(conn, user_id, after, now, started=True)


def start_over(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    """Begin the whole guide again: skipped steps go back to `todo`, a done step stays only
    while its rule is still true in the user's data (tour and explicit steps have no rule).
    """
    with db_transaction(conn):
        derived = guide.derived_done_steps(_facts(conn, user_id))
        after = guide.start(None, derived, guide.GUIDE_VERSION)
        return _persist(conn, user_id, after, now, started=True)


def reoffer_steps(conn: sqlite3.Connection, user_id: int) -> tuple[str, ...]:
    """The steps the Today re-offer would run: changed since the user's version, else none."""
    state = state_for(conn, user_id)
    row = guide_repo.get_state(conn, user_id)
    started = row is not None and row.started_at is not None
    if not guide.reoffer_due(state, guide.GUIDE_VERSION, guide.STEP_CHANGED_IN, started=started):
        return ()
    return guide.changed_steps(state.version, guide.GUIDE_VERSION, guide.STEP_CHANGED_IN)


def start_changed(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    """`show me what's new`: a run over the changed steps only; every other step counts as done."""
    changed = reoffer_steps(conn, user_id)
    if not changed:
        return start(conn, user_id, now)  # nothing is due: a plain run of the whole guide
    unchanged = [key for key in guide.STEP_KEYS if key not in changed]
    return start(conn, user_id, now, done_steps=unchanged)


def refresh(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    """Mark every step whose rule is now true as done (with `done_at` = `now`); never un-ticks.

    Only the step rows change: the run's status and current step stay as they are. A step that
    is already done keeps its `done_at`; a skipped step whose rule holds becomes done.
    """
    with db_transaction(conn):
        before = state_for(conn, user_id)
        after = before
        for key in guide.derived_done_steps(_facts(conn, user_id)):
            if guide.step_status(after, key) != "done":
                after = guide.mark_done(after, key)
        if after.steps != before.steps:
            _write_changed_steps(conn, user_id, after, now)
        return after


def focus_facts(
    conn: sqlite3.Connection, user_id: int, today: date, steps: Collection[str]
) -> GuideFacts | None:
    """The facts a page marks its focus row by (#779), only while the run is on one of the
    page's `steps`; any other time `None` and no facts are built."""
    return guide_facts.build(conn, user_id, today) if running_step(conn, user_id) in steps else None


def _facts(conn: sqlite3.Connection, user_id: int) -> GuideFacts:
    """Facts for the derived done rules, which never read the date the budget ring uses."""
    return guide_facts.build(conn, user_id, clock.utc_now().date())


def running_step(conn: sqlite3.Connection, user_id: int) -> str | None:
    """The step the running guide is on; `None` unless a run is in progress."""
    state = state_for(conn, user_id)
    return state.current_step if state.status == "in_progress" else None


def tour_opened(conn: sqlite3.Connection, user_id: int, now: datetime, step: str) -> None:
    """Record a tour step as done because its page was opened; only while the run is on it.

    Any other page, step or run status changes nothing (one read of the state row).
    """
    row = guide_repo.get_state(conn, user_id)
    if row is None or row.status != "in_progress" or row.current_step != step:
        return
    with db_transaction(conn):
        before = state_for(conn, user_id)
        after = guide.mark_done(before, step)
        if after.steps != before.steps:
            _write_changed_steps(conn, user_id, after, now)


def _apply(
    conn: sqlite3.Connection,
    user_id: int,
    now: datetime,
    transition: Callable[[guide.GuideState], guide.GuideState],
) -> guide.GuideState:
    with db_transaction(conn):
        return _persist(conn, user_id, transition(state_for(conn, user_id)), now)


def next_step(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    return _apply(conn, user_id, now, guide.next)


def back(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    return _apply(conn, user_id, now, guide.back)


def skip(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    return _apply(conn, user_id, now, guide.skip)


def pause(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    return _apply(conn, user_id, now, guide.pause)


def resume(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    return _apply(conn, user_id, now, guide.resume)


def stop(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    """Dismiss the run; accounts, entries and every other setup row stay as they are."""
    return _apply(conn, user_id, now, guide.stop)


def finish(conn: sqlite3.Connection, user_id: int, now: datetime) -> guide.GuideState:
    """End the whole run from its last step; stores `GUIDE_VERSION` and `finished_at`."""
    return _apply(conn, user_id, now, guide.finish)


def mark_welcome_seen(conn: sqlite3.Connection, user_id: int, now: datetime) -> None:
    """The one welcome was answered: `welcome_seen_at` and `starter_welcomed` together (#781)."""
    with db_transaction(conn):
        preferences_repo.upsert(conn, user_id, PREF_STARTER_WELCOMED, "true")
        row = _row_or_blank(conn, user_id)
        if row.welcome_seen_at is None:
            guide_repo.save_state(conn, user_id, replace(row, welcome_seen_at=now))


def defer_welcome(conn: sqlite3.Connection, user_id: int, now: datetime) -> None:
    """The welcome's `later` (also its ✕, Esc and backdrop): seen, and the offer waits on Today.

    The marker is what tells this user from one who existed at the migration (that user also has
    `welcome_seen_at` set, but was never offered the guide).
    """
    with db_transaction(conn):
        mark_welcome_seen(conn, user_id, now)
        preferences_repo.upsert(conn, user_id, PREF_GUIDE_LATER, "true")


def is_deferred(conn: sqlite3.Connection, user_id: int) -> bool:
    """Whether the user answered the welcome with `later` (the `later` notice may show)."""
    return preferences_repo.get(conn, user_id, PREF_GUIDE_LATER) is not None


def welcome_unseen(conn: sqlite3.Connection, user_id: int) -> bool:
    """A new user the guide welcome is still due for: no row or `welcome_seen_at` null."""
    row = guide_repo.get_state(conn, user_id)
    return (row is None or row.welcome_seen_at is None) and (
        row is None or row.status == "not_started"
    )


def dismiss_offer(conn: sqlite3.Connection, user_id: int) -> guide.GuideState:
    """`not now` on the `later` notice: the offer is dismissed; nothing else changes."""
    with db_transaction(conn):
        row = _row_or_blank(conn, user_id)
        if row.status == "not_started":
            guide_repo.save_state(conn, user_id, replace(row, status="dismissed"))
        return state_for(conn, user_id)


def dismiss_reoffer(conn: sqlite3.Connection, user_id: int) -> None:
    """Stop offering the guide again for `GUIDE_VERSION` (UG7)."""
    with db_transaction(conn):
        row = _row_or_blank(conn, user_id)
        guide_repo.save_state(
            conn, user_id, replace(row, reoffer_dismissed_version=guide.GUIDE_VERSION)
        )


def tour_seen(conn: sqlite3.Connection, user_id: int, tour_id: str) -> bool:
    """Whether the user has finished this tour with `got it` (an overlay's first open, #599)."""
    return guide_repo.get_tour_seen(conn, user_id, tour_id) is not None


def mark_tour_seen(conn: sqlite3.Connection, user_id: int, tour_id: str) -> None:
    """`got it` on a tour: remember it for this user; marking it again changes nothing."""
    guide_repo.mark_tour_seen(conn, user_id, tour_id)


def record_task(conn: sqlite3.Connection, user_id: int, step: str, task: str) -> None:
    """Tick a sub-task of `step`; ticking it again changes nothing.

    A step the catalogue removed (the theme task of the former step 1, now in the welcome)
    records nothing, so an old page never fails on it.
    """
    if step in guide.REMOVED_STEPS:
        return
    if step not in guide.STEP_KEYS:
        raise ValueError(f"unknown guide step: {step}")
    with db_transaction(conn):
        old = guide_repo.get_step(conn, user_id, step)
        tasks: list[str] = json.loads(old.tasks_json) if old and old.tasks_json else []
        if task in tasks:
            return
        guide_repo.save_step(
            conn,
            user_id,
            step,
            status=old.status if old is not None else "todo",
            done_at=old.done_at if old is not None else None,
            reason=old.reason if old is not None else None,
            tasks_json=json.dumps([*tasks, task]),
        )


def running_step_done(conn: sqlite3.Connection, user_id: int) -> str | None:
    """The step the card is on while its rule holds (stored done or true now); else `None`.

    The starter hook (#349): a milestone fed by that step is announced by the card's fed line,
    so the badge refetch holds its toast back. Reads only; the guide never writes the starter.
    """
    state = state_for(conn, user_id)
    key = state.current_step
    if key is None or guide.display_status(state) not in ("in_progress", "chapter_done"):
        return None
    if guide.step_status(state, key) == "done":
        return key
    if key in guide.derived_done_steps(_facts(conn, user_id)):
        return key
    return None


@dataclass(frozen=True)
class ChapterProgress:
    number: int
    name: str
    done: int
    total: int
    complete: bool


def recorded_tasks(conn: sqlite3.Connection, user_id: int, step: str) -> tuple[str, ...]:
    """The sub-tasks of `step` ticked so far (`record_task`), in tick order."""
    old = guide_repo.get_step(conn, user_id, step)
    return tuple(json.loads(old.tasks_json)) if old and old.tasks_json else ()


@dataclass(frozen=True)
class GuideProgress:
    """What Settings → preferences shows of the guide: counts per chapter and the resume point."""

    done: int
    total: int
    chapters: tuple[ChapterProgress, ...]
    resume_step: int | None  # 1-based position of the paused run's step in the whole guide
    started: bool = True  # False for a user who never started the guide (offer `start`)


def progress(conn: sqlite3.Connection, user_id: int) -> GuideProgress:
    """Done counts of the caller's guide: stored done steps plus those their data already shows."""
    state = state_for(conn, user_id)
    done = {k for k, s in state.steps if s == "done"}
    done |= set(guide.derived_done_steps(_facts(conn, user_id)))
    chapters = tuple(
        ChapterProgress(
            c.number,
            c.name,
            sum(1 for s in guide.STEPS if s.chapter == c.number and s.key in done),
            sum(1 for s in guide.STEPS if s.chapter == c.number),
            all(s.key in done for s in guide.STEPS if s.chapter == c.number),
        )
        for c in guide.CHAPTERS
    )
    current = state.current_step
    resume = guide.STEP_KEYS.index(current) + 1 if state.status == "paused" and current else None
    return GuideProgress(
        len(done), len(guide.STEPS), chapters, resume, state.status != "not_started"
    )
