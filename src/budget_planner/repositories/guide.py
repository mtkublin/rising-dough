"""Guide state repository (ADR-0192, requirements §19): ``guide_state`` and ``guide_steps``.

Writes are audited as ``guide_state`` and ``guide_step`` through :func:`_shared.mutate`
(ADR-0019, ADR-0022). Every statement carries ``user_id = ?`` (G7b); the guide tables are
bookkeeping rows (no soft delete), so upserts replace the whole row.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from budget_planner import clock
from budget_planner.repositories._shared import mutate, parse_dt, parse_dt_required

_STATE_COLS = (
    "user_id, status, current_step, scope, version, welcome_seen_at, "
    "reoffer_dismissed_version, started_at, finished_at"
)
_STEP_COLS = "id, user_id, step, status, done_at, reason, tasks_json"


@dataclass(frozen=True, slots=True)
class GuideStateRow:
    """One ``guide_state`` row. ``scope`` is ``'all'`` or a chapter number as text."""

    user_id: int
    status: str
    current_step: str | None
    scope: str
    version: int
    welcome_seen_at: datetime | None
    reoffer_dismissed_version: int | None
    started_at: datetime | None
    finished_at: datetime | None


@dataclass(frozen=True, slots=True)
class GuideStepRow:
    id: int
    user_id: int
    step: str
    status: str
    done_at: datetime | None
    reason: str | None
    tasks_json: str | None


def _to_state(row: sqlite3.Row) -> GuideStateRow:
    return GuideStateRow(
        user_id=row["user_id"],
        status=row["status"],
        current_step=row["current_step"],
        scope=row["scope"],
        version=row["version"],
        welcome_seen_at=parse_dt(row["welcome_seen_at"]),
        reoffer_dismissed_version=row["reoffer_dismissed_version"],
        started_at=parse_dt(row["started_at"]),
        finished_at=parse_dt(row["finished_at"]),
    )


def _to_step(row: sqlite3.Row) -> GuideStepRow:
    return GuideStepRow(
        id=row["id"],
        user_id=row["user_id"],
        step=row["step"],
        status=row["status"],
        done_at=parse_dt(row["done_at"]),
        reason=row["reason"],
        tasks_json=row["tasks_json"],
    )


def _iso_or_none(value: datetime | None) -> str | None:
    return clock.iso_utc(value) if value is not None else None


def get_state(conn: sqlite3.Connection, user_id: int) -> GuideStateRow | None:
    row = conn.execute(
        f"SELECT {_STATE_COLS} FROM guide_state WHERE user_id = ?", (user_id,)
    ).fetchone()
    return _to_state(row) if row is not None else None


def list_steps(conn: sqlite3.Connection, user_id: int) -> list[GuideStepRow]:
    rows = conn.execute(
        f"SELECT {_STEP_COLS} FROM guide_steps WHERE user_id = ? ORDER BY id ASC", (user_id,)
    ).fetchall()
    return [_to_step(r) for r in rows]


def get_step(conn: sqlite3.Connection, user_id: int, step: str) -> GuideStepRow | None:
    row = conn.execute(
        f"SELECT {_STEP_COLS} FROM guide_steps WHERE user_id = ? AND step = ?", (user_id, step)
    ).fetchone()
    return _to_step(row) if row is not None else None


def save_state(conn: sqlite3.Connection, user_id: int, values: GuideStateRow) -> GuideStateRow:
    """Create or replace the caller's ``guide_state`` row and audit it."""
    if values.user_id != user_id:
        raise ValueError("guide state row belongs to another user")
    prev = get_state(conn, user_id)

    def _write_state(c: sqlite3.Connection) -> tuple[int, GuideStateRow]:
        c.execute(
            "INSERT INTO guide_state (user_id, status, current_step, scope, version, "
            "welcome_seen_at, reoffer_dismissed_version, started_at, finished_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET status = excluded.status, "
            "current_step = excluded.current_step, scope = excluded.scope, "
            "version = excluded.version, welcome_seen_at = excluded.welcome_seen_at, "
            "reoffer_dismissed_version = excluded.reoffer_dismissed_version, "
            "started_at = excluded.started_at, finished_at = excluded.finished_at, "
            "updated_at = excluded.updated_at",
            (
                user_id,
                values.status,
                values.current_step,
                values.scope,
                values.version,
                _iso_or_none(values.welcome_seen_at),
                values.reoffer_dismissed_version,
                _iso_or_none(values.started_at),
                _iso_or_none(values.finished_at),
                clock.utc_now_iso(),
            ),
        )
        saved = get_state(c, user_id)
        if saved is None:
            raise LookupError(f"guide_state {user_id} vanished mid-mutation")
        return user_id, saved

    return mutate(
        conn,
        entity_type="guide_state",
        operation="create" if prev is None else "update",
        prev=prev,
        action=_write_state,
        user_id=user_id,
    )


def save_step(
    conn: sqlite3.Connection,
    user_id: int,
    step: str,
    *,
    status: str,
    done_at: datetime | None,
    reason: str | None,
    tasks_json: str | None,
) -> GuideStepRow:
    """Create or replace the caller's ``guide_steps`` row for ``step`` and audit it."""
    prev = get_step(conn, user_id, step)

    def _write_step(c: sqlite3.Connection) -> tuple[int, GuideStepRow]:
        c.execute(
            "INSERT INTO guide_steps (user_id, step, status, done_at, reason, tasks_json) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(user_id, step) DO UPDATE SET status = excluded.status, "
            "done_at = excluded.done_at, reason = excluded.reason, "
            "tasks_json = excluded.tasks_json",
            (user_id, step, status, _iso_or_none(done_at), reason, tasks_json),
        )
        saved = get_step(c, user_id, step)
        if saved is None:
            raise LookupError(f"guide_step {step} vanished mid-mutation")
        return saved.id, saved

    return mutate(
        conn,
        entity_type="guide_step",
        operation="create" if prev is None else "update",
        prev=prev,
        action=_write_step,
        user_id=user_id,
    )


def rename_step(conn: sqlite3.Connection, user_id: int, old: str, new: str) -> GuideStepRow | None:
    """Move the caller's ``old`` step row to the key ``new`` (status, ``done_at`` and tasks kept)
    and audit it; ``None`` when the caller has no ``old`` row. A catalogue rename (GU1.7)."""
    prev = get_step(conn, user_id, old)
    if prev is None:
        return None

    def _rename(c: sqlite3.Connection) -> tuple[int, GuideStepRow]:
        c.execute(
            "UPDATE guide_steps SET step = ? WHERE user_id = ? AND step = ?", (new, user_id, old)
        )
        saved = get_step(c, user_id, new)
        if saved is None:
            raise LookupError(f"guide_step {new} vanished mid-mutation")
        return saved.id, saved

    return mutate(
        conn,
        entity_type="guide_step",
        operation="update",
        prev=prev,
        action=_rename,
        user_id=user_id,
    )


def delete_step(conn: sqlite3.Connection, user_id: int, step: str) -> None:
    """Delete the caller's ``step`` row and audit it (a key the catalogue dropped, GU1.7).

    Guide rows are bookkeeping, not user data (no soft delete); no row changes nothing.
    """
    prev = get_step(conn, user_id, step)
    if prev is None:
        return

    def _delete(c: sqlite3.Connection) -> tuple[int, None]:
        c.execute("DELETE FROM guide_steps WHERE user_id = ? AND step = ?", (user_id, step))
        return prev.id, None

    mutate(
        conn,
        entity_type="guide_step",
        operation="delete",
        prev=prev,
        action=_delete,
        user_id=user_id,
    )


@dataclass(frozen=True, slots=True)
class TourSeenRow:
    id: int
    user_id: int
    tour_id: str
    seen_at: datetime


def get_tour_seen(conn: sqlite3.Connection, user_id: int, tour_id: str) -> TourSeenRow | None:
    row = conn.execute(
        "SELECT id, user_id, tour_id, seen_at FROM guide_tours_seen "
        "WHERE user_id = ? AND tour_id = ?",
        (user_id, tour_id),
    ).fetchone()
    if row is None:
        return None
    return TourSeenRow(row["id"], row["user_id"], row["tour_id"], parse_dt_required(row["seen_at"]))


def mark_tour_seen(conn: sqlite3.Connection, user_id: int, tour_id: str) -> TourSeenRow:
    """Record the caller's tour as seen and audit it; a tour already seen changes nothing."""
    prev = get_tour_seen(conn, user_id, tour_id)
    if prev is not None:
        return prev

    def _write_seen(c: sqlite3.Connection) -> tuple[int, TourSeenRow]:
        c.execute(
            "INSERT INTO guide_tours_seen (user_id, tour_id, seen_at) VALUES (?, ?, ?)",
            (user_id, tour_id, clock.utc_now_iso()),
        )
        saved = get_tour_seen(c, user_id, tour_id)
        if saved is None:
            raise LookupError(f"guide_tours_seen {tour_id} vanished mid-mutation")
        return saved.id, saved

    return mutate(
        conn,
        entity_type="guide_tour_seen",
        operation="create",
        prev=None,
        action=_write_seen,
        user_id=user_id,
    )


def list_tours_seen(conn: sqlite3.Connection, user_id: int) -> list[TourSeenRow]:
    """The caller's seen-tour rows, oldest first."""
    rows = conn.execute(
        "SELECT id, user_id, tour_id, seen_at FROM guide_tours_seen WHERE user_id = ? "
        "ORDER BY id ASC",
        (user_id,),
    ).fetchall()
    return [
        TourSeenRow(r["id"], r["user_id"], r["tour_id"], parse_dt_required(r["seen_at"]))
        for r in rows
    ]


def delete_tours_seen(conn: sqlite3.Connection, user_id: int) -> int:
    """Delete every seen row of the caller (`reset tours`), audited each; returns the count."""
    rows = list_tours_seen(conn, user_id)
    for row in rows:

        def _drop(c: sqlite3.Connection, seen: TourSeenRow = row) -> tuple[int, None]:
            c.execute(
                "DELETE FROM guide_tours_seen WHERE id = ? AND user_id = ?", (seen.id, user_id)
            )
            return seen.id, None

        mutate(
            conn,
            entity_type="guide_tour_seen",
            operation="delete",
            prev=row,
            action=_drop,
            user_id=user_id,
        )
    return len(rows)
