"""Isolation cases for the what's-new service (#713): one user's state never moves another's."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from budget_planner.domain.release_notes import NoteEntry, ReleaseNotes, TourOffer
from budget_planner.repositories import whats_new as repo
from budget_planner.services import whats_new
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

NOW = datetime(2027, 1, 2, 10, 0, tzinfo=UTC)
NOTES = (ReleaseNotes(version=(3, 11, 0), entries=(NoteEntry("A", "body", ("today",)),)),)
CATALOGUE = (TourOffer(tour_id="today", url="/", admin_only=False, needs_starter=False),)


def _seen(conn: sqlite3.Connection, user_id: int) -> str | None:
    row = repo.get_seen(conn, user_id)
    return None if row is None else row.seen_version


def _both_at_3_10_1(conn: sqlite3.Connection) -> None:
    repo.set_seen(conn, OWNER_ID, "3.10.1", NOW)
    repo.set_seen(conn, OTHER_ID, "3.10.1", NOW)


@covers("whats_new.mark_seen")
def _case_mark_seen(conn: sqlite3.Connection, world: World) -> None:
    del world
    _both_at_3_10_1(conn)
    whats_new.mark_seen(conn, OWNER_ID, "v3.11.0", NOW)
    assert (_seen(conn, OWNER_ID), _seen(conn, OTHER_ID)) == ("3.11.0", "3.10.1")


@covers("whats_new.start_tour")
def _case_start_tour(conn: sqlite3.Connection, world: World) -> None:
    del world
    _both_at_3_10_1(conn)
    url = whats_new.start_tour(
        conn, OWNER_ID, "today", "v3.11.0", CATALOGUE, now=NOW, is_admin=False
    )
    assert url == "/"
    assert (_seen(conn, OWNER_ID), _seen(conn, OTHER_ID)) == ("3.11.0", "3.10.1")


@covers("whats_new.pending_for")
def _case_pending_for(conn: sqlite3.Connection, world: World) -> None:
    del world
    repo.set_seen(conn, OTHER_ID, "3.10.1", NOW)
    repo.set_seen(conn, OWNER_ID, "3.11.0", NOW)
    mine = whats_new.pending_for(
        conn, OWNER_ID, NOTES, "v3.11.0", CATALOGUE, is_admin=False, now=NOW
    )
    theirs = whats_new.pending_for(
        conn, OTHER_ID, NOTES, "v3.11.0", CATALOGUE, is_admin=False, now=NOW
    )
    assert (mine.entry_count, theirs.entry_count) == (0, 1)


@covers("whats_new.recent_for")
def _case_recent_for(conn: sqlite3.Connection, world: World) -> None:
    del world
    repo.set_seen(conn, OTHER_ID, "3.10.1", NOW)
    repo.set_seen(conn, OWNER_ID, "3.11.0", NOW)
    mine = whats_new.recent_for(
        conn, OWNER_ID, NOTES, "v3.11.0", CATALOGUE, is_admin=False, now=NOW
    )
    theirs = whats_new.recent_for(
        conn, OTHER_ID, NOTES, "v3.11.0", CATALOGUE, is_admin=False, now=NOW
    )
    assert [r.is_new for r in mine.releases] == [False]
    assert [r.is_new for r in theirs.releases] == [True]


@covers("whats_new.baseline")
def _case_baseline(conn: sqlite3.Connection, world: World) -> None:
    del world
    whats_new.baseline(conn, OWNER_ID, "v3.11.0")
    assert (_seen(conn, OWNER_ID), repo.get_seen(conn, OTHER_ID)) == ("3.11.0", None)
