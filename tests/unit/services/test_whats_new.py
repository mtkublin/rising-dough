"""What's new service (#713): pending list, dismiss, start tour, missing row, dev version."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from budget_planner.domain.release_notes import NoteEntry, ReleaseNotes, TourOffer
from budget_planner.repositories import whats_new as repo
from budget_planner.services import preferences as preferences_service, whats_new as service
from budget_planner.services.whats_new import TourNotOfferedError

NOW = datetime(2027, 1, 2, 10, 0, tzinfo=UTC)
USER = 1
OTHER = 2

PLAIN = TourOffer(tour_id="today", url="/", admin_only=False, needs_starter=False)
ADMIN = TourOffer(tour_id="users", url="/settings/users", admin_only=True, needs_starter=False)
STARTER = TourOffer(tour_id="starter", url="/starter", admin_only=False, needs_starter=True)
NO_PAGE = TourOffer(tour_id="modal", url=None, admin_only=False, needs_starter=False)
CATALOGUE = (PLAIN, ADMIN, STARTER, NO_PAGE)


def _notes() -> tuple[ReleaseNotes, ...]:
    return (
        ReleaseNotes(
            version=(3, 11, 0),
            entries=(
                NoteEntry("A", "body a", ("today", "users")),
                NoteEntry("B", "body b"),
                NoteEntry("C", "body c", ("starter",)),
            ),
        ),
        ReleaseNotes(version=(3, 10, 1), entries=(NoteEntry("Old", "old body", ("today",)),)),
        ReleaseNotes(version=(3, 10, 0), entries=(NoteEntry("Older", "older body"),)),
        ReleaseNotes(version=(3, 9, 0), entries=()),
    )


def _user(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
        (user_id, f"u{user_id}", f"u{user_id}@example.test", "x"),
    )


def _seen(conn: sqlite3.Connection, user_id: int) -> str | None:
    row = repo.get_seen(conn, user_id)
    assert row is not None
    return row.seen_version


def _pending(conn: sqlite3.Connection, *, is_admin: bool) -> service.PendingResult:
    return service.pending_for(
        conn, USER, _notes(), "v3.11.0", CATALOGUE, is_admin=is_admin, now=NOW
    )


@pytest.fixture(autouse=True)
def _seen_3_10_1(conn: sqlite3.Connection) -> None:
    _user(conn, USER)
    _user(conn, OTHER)
    repo.set_seen(conn, USER, "3.10.1", NOW)
    repo.set_seen(conn, OTHER, "3.10.1", NOW)


def test_pending_for_member_seen_3_10_1_running_3_11_0(conn: sqlite3.Connection) -> None:
    result = _pending(conn, is_admin=False)
    assert [r.label for r in result.releases] == ["3.11.0"]
    entries = result.releases[0].entries
    assert [(e.title, [t.tour_id for t in e.tours]) for e in entries] == [
        ("A", ["today"]),
        ("B", []),
        ("C", ["starter"]),
    ]
    assert (result.entry_count, result.tour_entry_count) == (3, 2)


def test_pending_for_admin_sees_admin_tour_and_starter_flag_hides_starter(
    conn: sqlite3.Connection,
) -> None:
    preferences_service.set_starter_preferences(conn, USER, show=False, name="Pal")
    result = _pending(conn, is_admin=True)
    entries = result.releases[0].entries
    assert [t.tour_id for t in entries[0].tours] == ["today", "users"]
    assert entries[2].tours == ()
    assert (result.entry_count, result.tour_entry_count) == (3, 1)


def test_dev_version_is_empty_and_writes_nothing(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM whats_new_state WHERE user_id = ?", (USER,))
    result = service.pending_for(conn, USER, _notes(), "dev", CATALOGUE, is_admin=False, now=NOW)
    assert result == service.PendingResult((), 0, 0)
    recent = service.recent_for(conn, USER, _notes(), "dev", CATALOGUE, is_admin=False, now=NOW)
    assert recent.releases == ()
    assert repo.get_seen(conn, USER) is None
    service.mark_seen(conn, USER, "dev", NOW)
    assert repo.get_seen(conn, USER) is None


def test_missing_row_is_seen_running_and_written_on_first_read(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM whats_new_state WHERE user_id = ?", (USER,))
    result = _pending(conn, is_admin=False)
    assert result.releases == ()
    assert _seen(conn, USER) == "3.11.0"


def test_recent_for_flags_new_then_earlier(conn: sqlite3.Connection) -> None:
    result = service.recent_for(conn, USER, _notes(), "v3.11.0", CATALOGUE, is_admin=False, now=NOW)
    assert [(r.label, r.is_new) for r in result.releases] == [
        ("3.11.0", True),
        ("3.10.1", False),
        ("3.10.0", False),
    ]
    assert (result.entry_count, result.tour_entry_count) == (3, 2)


def test_recent_for_caps_earlier_at_five_newest_in_all(conn: sqlite3.Connection) -> None:
    many = tuple(
        ReleaseNotes(version=(3, minor, 0), entries=(NoteEntry("t", "b"),))
        for minor in range(1, 11)
    )
    repo.set_seen(conn, USER, "3.8.0", NOW)
    result = service.recent_for(conn, USER, many, "v3.10.0", CATALOGUE, is_admin=False, now=NOW)
    assert [r.label for r in result.releases] == ["3.10.0", "3.9.0", "3.8.0", "3.7.0", "3.6.0"]
    assert [r.is_new for r in result.releases] == [True, True, False, False, False]
    repo.set_seen(conn, USER, "3.2.0", NOW)
    every = service.recent_for(conn, USER, many, "v3.10.0", CATALOGUE, is_admin=False, now=NOW)
    assert [r.label for r in every.releases] == [f"3.{m}.0" for m in range(10, 2, -1)]
    assert all(r.is_new for r in every.releases)


def test_mark_seen_sets_running_with_audit_and_leaves_other_user(conn: sqlite3.Connection) -> None:
    service.mark_seen(conn, USER, "v3.11.0", NOW)
    assert _seen(conn, USER) == "3.11.0"
    assert _seen(conn, OTHER) == "3.10.1"
    last = conn.execute(
        "SELECT operation, user_id, new_json FROM audit_log "
        "WHERE entity_type = 'whats_new_state' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert (last["operation"], last["user_id"]) == ("update", USER)
    assert '"seen_version": "3.11.0"' in last["new_json"]
    assert _pending(conn, is_admin=False).releases == ()


def test_start_tour_returns_url_and_marks_seen(conn: sqlite3.Connection) -> None:
    url = service.start_tour(conn, USER, "today", "v3.11.0", CATALOGUE, now=NOW, is_admin=False)
    assert url == "/"
    assert _seen(conn, USER) == "3.11.0"


@pytest.mark.parametrize("tour_id", ["users", "nope", "modal"])
def test_start_tour_not_offered_raises_and_changes_nothing(
    conn: sqlite3.Connection, tour_id: str
) -> None:
    with pytest.raises(TourNotOfferedError):
        service.start_tour(conn, USER, tour_id, "v3.11.0", CATALOGUE, now=NOW, is_admin=False)
    assert _seen(conn, USER) == "3.10.1"


def test_start_tour_admin_only_is_offered_to_admin(conn: sqlite3.Connection) -> None:
    url = service.start_tour(conn, USER, "users", "v3.11.0", CATALOGUE, now=NOW, is_admin=True)
    assert url == "/settings/users"


@pytest.mark.parametrize(
    ("running", "stored"), [("v3.11.0", "3.11.0"), ("dev", None), ("sha-abc123", None)]
)
def test_baseline_writes_running_semver_or_null(
    conn: sqlite3.Connection, running: str, stored: str | None
) -> None:
    _user(conn, 9)
    service.baseline(conn, 9, running)
    assert _seen(conn, 9) == stored
