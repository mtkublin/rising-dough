"""What's new: pending release notes, dismiss, start a tour, new-user baseline (ADR-0191 §2-3).

The running version, the parsed notes and the tour catalogue arrive as arguments (no
settings read, no web import). A ``dev`` / non-SemVer running version shows nothing and
writes nothing. A user without a ``whats_new_state`` row (created between the migration
and the deploy) is treated as seen = running and gets the row on first read.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from budget_planner import clock
from budget_planner.domain.release_notes import (
    NoteEntry,
    ReleaseNotes,
    TourOffer,
    Version,
    parse_app_version,
    pending,
    visible_tours,
)
from budget_planner.repositories import whats_new as whats_new_repo
from budget_planner.services import preferences as preferences_service

RECENT_LIMIT = 5
DEV_VERSION: Final = "dev"


class TourNotOfferedError(ValueError):
    """The tour is unknown or not offered to this user (admin-only, starter hidden, no page)."""


@dataclass(frozen=True, slots=True)
class EntryView:
    title: str
    body: str
    tours: tuple[TourOffer, ...]


@dataclass(frozen=True, slots=True)
class ReleaseView:
    label: str
    is_new: bool
    entries: tuple[EntryView, ...]


@dataclass(frozen=True, slots=True)
class PendingResult:
    """Releases newest first; ``entry_count`` = N, ``tour_entry_count`` = M (banner counts)."""

    releases: tuple[ReleaseView, ...]
    entry_count: int
    tour_entry_count: int


_EMPTY = PendingResult(releases=(), entry_count=0, tour_entry_count=0)


def _parse_seen(text: str | None) -> Version | None:
    return None if text is None else parse_app_version(f"v{text}")


def _label(version: Version) -> str:
    return ".".join(str(part) for part in version)


def baseline(conn: sqlite3.Connection, user_id: int, app_version: str) -> None:
    """Write the new user's row: ``seen_version`` = the running SemVer (NULL when not SemVer).

    Call inside the transaction that creates the user.
    """
    running = parse_app_version(app_version)
    version = None if running is None else _label(running)
    whats_new_repo.set_seen(conn, user_id, version, clock.utc_now())


def _seen_for(
    conn: sqlite3.Connection, user_id: int, running: Version, now: datetime
) -> Version | None:
    row = whats_new_repo.get_seen(conn, user_id)
    if row is None:
        whats_new_repo.set_seen(conn, user_id, _label(running), now)
        return running
    return _parse_seen(row.seen_version)


def _release_view(
    release: ReleaseNotes,
    catalogue: dict[str, TourOffer],
    *,
    is_new: bool,
    is_admin: bool,
    starter_shown: bool,
) -> ReleaseView:
    entries = tuple(
        EntryView(
            title=e.title,
            body=e.body,
            tours=visible_tours(e, catalogue, is_admin=is_admin, starter_shown=starter_shown),
        )
        for e in release.entries
    )
    return ReleaseView(label=release.label, is_new=is_new, entries=entries)


def _result(releases: Sequence[ReleaseView]) -> PendingResult:
    entries = [e for r in releases if r.is_new for e in r.entries]
    return PendingResult(
        releases=tuple(releases),
        entry_count=len(entries),
        tour_entry_count=sum(1 for e in entries if e.tours),
    )


def _earlier(
    notes: Sequence[ReleaseNotes],
    new: Sequence[ReleaseNotes],
    running: Version,
    shown: int,
) -> list[ReleaseNotes]:
    """Already-seen releases that fill the list up to :data:`RECENT_LIMIT` newest in all."""
    new_versions = {r.version for r in new}
    older = sorted(
        (r for r in notes if r.version <= running and r.version not in new_versions),
        key=lambda r: r.version,
        reverse=True,
    )
    return older[: max(RECENT_LIMIT - shown, 0)]


def _views(
    conn: sqlite3.Connection,
    user_id: int,
    notes: Sequence[ReleaseNotes],
    app_version: str,
    catalogue: tuple[TourOffer, ...],
    *,
    is_admin: bool,
    include_earlier: bool,
    now: datetime,
) -> PendingResult:
    running = parse_app_version(app_version)
    if running is None:
        return _EMPTY
    seen = _seen_for(conn, user_id, running, now)
    starter_shown = preferences_service.get_show_starter(conn, user_id)
    offers = {offer.tour_id: offer for offer in catalogue}
    with_notes = [r for r in notes if r.entries]
    new = pending(with_notes, seen, running)

    def view(release: ReleaseNotes, *, is_new: bool) -> ReleaseView:
        return _release_view(
            release, offers, is_new=is_new, is_admin=is_admin, starter_shown=starter_shown
        )

    views = [view(r, is_new=True) for r in new]
    if include_earlier:
        views += [view(r, is_new=False) for r in _earlier(with_notes, new, running, len(views))]
    return _result(views)


def pending_for(
    conn: sqlite3.Connection,
    user_id: int,
    notes: Sequence[ReleaseNotes],
    app_version: str,
    catalogue: tuple[TourOffer, ...],
    *,
    is_admin: bool,
    now: datetime,
) -> PendingResult:
    """Pending releases (newest first) with their offered tours, plus the banner counts.

    ``now`` stamps the row of a user who has none yet."""
    return _views(
        conn,
        user_id,
        notes,
        app_version,
        catalogue,
        is_admin=is_admin,
        include_earlier=False,
        now=now,
    )


def recent_for(
    conn: sqlite3.Connection,
    user_id: int,
    notes: Sequence[ReleaseNotes],
    app_version: str,
    catalogue: tuple[TourOffer, ...],
    *,
    is_admin: bool,
    now: datetime,
) -> PendingResult:
    """The ⋮ dialog list: pending releases flagged new, then earlier ones, five newest in all
    (every pending release when there are more than five; W1.10)."""
    return _views(
        conn,
        user_id,
        notes,
        app_version,
        catalogue,
        is_admin=is_admin,
        include_earlier=True,
        now=now,
    )


def mark_seen(conn: sqlite3.Connection, user_id: int, app_version: str, now: datetime) -> None:
    """Dismiss: ``seen_version`` = the running version. Nothing for a non-SemVer version."""
    running = parse_app_version(app_version)
    if running is None:
        return
    whats_new_repo.set_seen(conn, user_id, _label(running), now)


def start_tour(
    conn: sqlite3.Connection,
    user_id: int,
    tour_id: str,
    app_version: str,
    catalogue: tuple[TourOffer, ...],
    *,
    now: datetime,
    is_admin: bool,
) -> str:
    """Mark the notes seen and return the tour's page URL.

    Raises :class:`TourNotOfferedError` (database unchanged) for a tour the user is not offered.
    """
    probe = NoteEntry(title="", body="", tours=(tour_id,))
    offers = {offer.tour_id: offer for offer in catalogue}
    starter_shown = preferences_service.get_show_starter(conn, user_id)
    offered = visible_tours(probe, offers, is_admin=is_admin, starter_shown=starter_shown)
    if not offered or offered[0].url is None:
        raise TourNotOfferedError(tour_id)
    mark_seen(conn, user_id, app_version, now)
    return offered[0].url
