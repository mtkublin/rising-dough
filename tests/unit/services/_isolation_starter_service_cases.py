"""Isolation cases for ``services.starter`` (T-GS14): user B's data never unlocks user A's."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime

import pytest

from budget_planner.domain.errors import NotFoundError
from budget_planner.domain.periods import PeriodWindow
from budget_planner.domain.starter_events import welcome_event
from budget_planner.domain.starter_types import Milestone
from budget_planner.repositories import starter as starter_repo
from budget_planner.services import starter, starter_budget
from budget_planner.services.account_reconcile import RECONCILE_SNAPSHOT_NOTE
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import (
    OTHER_ID,
    OWNER_ID,
    WORLD_DAY,
    WORLD_TODAY,
    World,
    txn_amount,
)

_NOW = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
_CFG = {"base_currency": "PLN", "display_timezone": "Europe/Warsaw"}
_SEEDED = {
    Milestone.FIRST_ACCOUNT,
    Milestone.FIRST_CATEGORY,
    Milestone.FIRST_ENTRY,
    Milestone.FIRST_RECURRING_RULE,
    Milestone.FIRST_PLANNED_PAYMENT,
    Milestone.FIRST_BUDGET,
}


@covers("starter.sync_milestones")
def _case_sync(conn: sqlite3.Connection, world: World) -> None:
    del world
    mine = starter.sync_milestones(conn, OWNER_ID, _NOW, **_CFG)
    assert set(mine.unlocked) == _SEEDED
    conn.execute(
        "UPDATE budget_defaults SET deleted_at = '2026-12-01' WHERE user_id = ?", (OTHER_ID,)
    )
    theirs = starter.sync_milestones(conn, OTHER_ID, _NOW, **_CFG)
    assert Milestone.FIRST_BUDGET not in theirs.unlocked
    assert {m.milestone for m in starter_repo.list_milestones(conn, OWNER_ID)} == _SEEDED
    assert {m.user_id for m in starter_repo.list_milestones(conn, OTHER_ID)} == {OTHER_ID}


@covers("starter.welcome_feed")
def _case_welcome(conn: sqlite3.Connection, world: World) -> None:
    del world
    assert starter.welcome_feed(conn, OWNER_ID, "Europe/Warsaw") is None
    starter.sync_milestones(conn, OTHER_ID, _NOW, **_CFG)
    assert starter.welcome_feed(conn, OWNER_ID, "Europe/Warsaw") is None
    assert starter.welcome_feed(conn, OTHER_ID, "Europe/Warsaw") == welcome_event(
        date(2026, 12, 12)
    )


_VIEW_SETTINGS = type("_S", (), _CFG)()  # base_currency / display_timezone slice


@covers("starter.view")
def _case_view(conn: sqlite3.Connection, world: World) -> None:
    conn.execute(
        "INSERT INTO account_snapshots (account_id, taken_at, balance, note) VALUES (?, ?, 5, ?)",
        (world.other.account_id, "2026-11-11T10:00:00.000Z", RECONCILE_SNAPSHOT_NOTE),
    )

    def feeds(user_id: int) -> list[tuple[str, date | None]]:
        view = starter.view(conn, user_id, WORLD_TODAY, _VIEW_SETTINGS)
        return [(f.key, f.day) for f in view.feeds if not f.ongoing]

    assert feeds(OWNER_ID) == [("checkin", WORLD_DAY)]
    assert feeds(OTHER_ID) == [("reconcile", date(2026, 11, 11)), ("checkin", WORLD_DAY)]


@covers("starter.mark_seen")
def _case_mark_seen(conn: sqlite3.Connection, world: World) -> None:
    del world
    starter.mark_seen(conn, OWNER_ID, _NOW)
    owner_state = starter_repo.get_state(conn, OWNER_ID)
    assert owner_state is not None
    assert owner_state.last_seen_feed_at == _NOW
    assert starter_repo.get_state(conn, OTHER_ID) is None


_DAY = date(2026, 12, 10)


@covers("starter.check_in")
def _case_check_in(conn: sqlite3.Connection, world: World) -> None:
    del world
    starter.check_in(conn, OTHER_ID, _DAY, _DAY)
    assert starter.checkin_control(conn, OWNER_ID, _DAY).today_covered is False
    starter.check_in(conn, OWNER_ID, _DAY, _DAY)
    assert [c.user_id for c in starter_repo.list_checkins(conn, OWNER_ID, _DAY)] == [OWNER_ID]
    assert [c.user_id for c in starter_repo.list_checkins(conn, OTHER_ID, _DAY)] == [OTHER_ID]


@covers("starter.checkin_control")
def _case_checkin_control(conn: sqlite3.Connection, world: World) -> None:
    del world
    starter.check_in(conn, OTHER_ID, _DAY, _DAY)
    mine = starter.checkin_control(conn, OWNER_ID, _DAY)
    assert (mine.today_covered, mine.today_undo) == (False, False)
    theirs = starter.checkin_control(conn, OTHER_ID, _DAY)
    assert (theirs.today_covered, theirs.today_undo) == (True, True)


@covers("starter.undo_check_in")
def _case_undo_check_in(conn: sqlite3.Connection, world: World) -> None:
    del world
    starter.check_in(conn, OTHER_ID, _DAY, _DAY)
    with pytest.raises(NotFoundError):
        starter.undo_check_in(conn, OWNER_ID, _DAY, _DAY)
    assert [c.user_id for c in starter_repo.list_checkins(conn, OTHER_ID, _DAY)] == [OTHER_ID]


@covers("starter.badge")
def _case_badge(conn: sqlite3.Connection, world: World) -> None:
    del world
    mine = starter.badge(conn, OWNER_ID, _NOW, _VIEW_SETTINGS)
    assert mine.shown is True
    assert starter_repo.get_state(conn, OTHER_ID) is None  # only the caller's state was written
    assert {m.user_id for m in starter_repo.list_milestones(conn, OWNER_ID)} == {OWNER_ID}
    assert all(m.announced_at == _NOW for m in starter_repo.list_milestones(conn, OWNER_ID))
    assert starter_repo.list_milestones(conn, OTHER_ID) == []


@covers("starter.drawer")
def _case_drawer(conn: sqlite3.Connection, world: World) -> None:
    del world
    theirs = starter.drawer(conn, OTHER_ID, _NOW, _VIEW_SETTINGS)
    assert theirs is not None
    unlocked = {r.milestone for r in (*theirs.setup, *theirs.achievements) if r.day is not None}
    assert Milestone.FIRST_ACCOUNT in unlocked
    state = starter_repo.get_state(conn, OTHER_ID)
    assert state is not None and state.last_seen_feed_at == _NOW
    assert starter_repo.get_state(conn, OWNER_ID) is None


@covers("starter.overview")
def _case_overview(conn: sqlite3.Connection, world: World) -> None:
    conn.execute(
        "INSERT INTO account_snapshots (account_id, taken_at, balance, note) VALUES (?, ?, 5, ?)",
        (world.other.account_id, "2026-11-11T10:00:00.000Z", RECONCILE_SNAPSHOT_NOTE),
    )
    now = datetime(2026, 11, 12, 9, 0, tzinfo=UTC)  # WORLD_TODAY

    def feeds(user_id: int) -> list[tuple[str, date | None]]:
        shown = starter.overview(conn, user_id, now, _VIEW_SETTINGS)
        assert shown is not None
        return [(f.key, f.day) for f in shown.feeds if not f.ongoing]

    assert feeds(OWNER_ID) == [("checkin", WORLD_DAY)]
    assert feeds(OTHER_ID) == [("reconcile", date(2026, 11, 11)), ("checkin", WORLD_DAY)]


@covers("starter.no_spend_days")
def _case_no_spend_days(conn: sqlite3.Connection, world: World) -> None:
    del world
    quiet = date(2026, 10, 1)  # no ledger entry of either user
    starter.check_in(conn, OTHER_ID, quiet, WORLD_TODAY)
    starter.check_in(conn, OTHER_ID, WORLD_DAY, WORLD_TODAY)  # covered by an entry: not no-spend
    assert starter.no_spend_days(conn, OWNER_ID, quiet) == frozenset()
    assert starter.no_spend_days(conn, OTHER_ID, quiet) == frozenset({quiet})


@covers("starter.badge_state")
def _case_badge_state(conn: sqlite3.Connection, world: World) -> None:
    conn.execute(
        "INSERT INTO account_snapshots (account_id, taken_at, balance, note) VALUES (?, ?, 5, ?)",
        (world.other.account_id, "2026-11-11T10:00:00.000Z", RECONCILE_SNAPSHOT_NOTE),
    )
    now = datetime(2026, 11, 12, 9, 0, tzinfo=UTC)  # WORLD_TODAY
    seen = datetime(2100, 1, 1, tzinfo=UTC)  # after every recorded write
    starter.mark_seen(conn, OWNER_ID, seen)
    mine = starter.badge_state(conn, OWNER_ID, now, _VIEW_SETTINGS)
    theirs = starter.badge_state(conn, OTHER_ID, now, _VIEW_SETTINGS)
    assert (mine.shown, mine.fed, mine.announce) == (True, False, ())
    assert (theirs.shown, theirs.fed, theirs.announce) == (True, True, ())
    assert starter_repo.get_state(conn, OTHER_ID) is None  # reads only: nothing written for B
    mine_snap = starter_repo.get_badge_snapshot(conn, OWNER_ID)
    theirs_snap = starter_repo.get_badge_snapshot(conn, OTHER_ID)
    assert mine_snap is not None
    assert theirs_snap is not None
    assert (mine_snap.user_id, mine_snap.fed) == (OWNER_ID, False)
    assert (theirs_snap.user_id, theirs_snap.fed) == (OTHER_ID, True)


@covers("starter.badge_fingerprint")
def _case_badge_fingerprint(conn: sqlite3.Connection, world: World) -> None:
    del world
    mine = starter.badge_fingerprint(conn, OWNER_ID, WORLD_TODAY, _VIEW_SETTINGS)
    theirs = starter.badge_fingerprint(conn, OTHER_ID, WORLD_TODAY, _VIEW_SETTINGS)
    starter_repo.insert_checkin(conn, OTHER_ID, _DAY)
    assert starter.badge_fingerprint(conn, OWNER_ID, WORLD_TODAY, _VIEW_SETTINGS) == mine
    assert starter.badge_fingerprint(conn, OTHER_ID, WORLD_TODAY, _VIEW_SETTINGS) != theirs
    assert mine != theirs


@covers("starter_budget.budget_data")
def _case_budget_data(conn: sqlite3.Connection, world: World) -> None:
    mine = starter_budget.budget_data(conn, OWNER_ID, "Europe/Warsaw")
    theirs = starter_budget.budget_data(conn, OTHER_ID, "Europe/Warsaw")
    mine_ids = {c.id for c in mine.categories}
    theirs_ids = {c.id for c in theirs.categories}
    assert world.owner.category_id in mine_ids
    assert world.other.category_id in theirs_ids
    assert mine_ids.isdisjoint(theirs_ids)


@covers("starter_budget.spent_by_window")
def _case_spent_by_window(conn: sqlite3.Connection, world: World) -> None:
    window = PeriodWindow(date(2026, 11, 1), date(2026, 12, 1))

    def spent(user_id: int) -> list[dict[int, int]]:
        return starter_budget.spent_by_window(conn, user_id, [window], lambda txn: txn.amount)

    assert spent(OWNER_ID) == [{world.owner.category_id: txn_amount(OWNER_ID)}]
    assert spent(OTHER_ID) == [{world.other.category_id: txn_amount(OTHER_ID)}]
