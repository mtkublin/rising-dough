"""Starter repositories: milestones, check-ins, UI state (requirements S1.3, S1.5, S1.6; ADR-0022).

Milestones and check-ins soft delete and audit; ``starter_state`` is UI bookkeeping only.
Every statement is scoped by ``user_id``.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime

from budget_planner import clock
from budget_planner.domain.starter_types import (
    Milestone,
    StarterCheckin,
    StarterMilestone,
    StarterStateRow,
)
from budget_planner.repositories._shared import mutate, parse_dt, parse_dt_required

_MILESTONE_COLUMNS = (
    "id, user_id, milestone, unlocked_at, retro, announced_at, created_at, updated_at, deleted_at"
)
_CHECKIN_COLUMNS = "id, user_id, day, created_at, deleted_at"
_STATE_COLUMNS = "user_id, launched_at, welcomed_at, last_seen_feed_at"


def _to_milestone(row: sqlite3.Row) -> StarterMilestone:
    return StarterMilestone(
        id=row["id"],
        user_id=row["user_id"],
        milestone=Milestone(row["milestone"]),
        unlocked_at=parse_dt_required(row["unlocked_at"]),
        retro=bool(row["retro"]),
        announced_at=parse_dt(row["announced_at"]),
        created_at=parse_dt_required(row["created_at"]),
        updated_at=parse_dt_required(row["updated_at"]),
        deleted_at=parse_dt(row["deleted_at"]),
    )


def _to_checkin(row: sqlite3.Row) -> StarterCheckin:
    return StarterCheckin(
        id=row["id"],
        user_id=row["user_id"],
        day=date.fromisoformat(row["day"]),
        created_at=parse_dt_required(row["created_at"]),
        deleted_at=parse_dt(row["deleted_at"]),
    )


def _to_state_row(row: sqlite3.Row) -> StarterStateRow:
    return StarterStateRow(
        user_id=row["user_id"],
        launched_at=parse_dt(row["launched_at"]),
        welcomed_at=parse_dt(row["welcomed_at"]),
        last_seen_feed_at=parse_dt(row["last_seen_feed_at"]),
    )


def _iso_or_none(value: datetime | None) -> str | None:
    return None if value is None else clock.iso_utc(value)


# -- milestones ------------------------------------------------------------------------------


def _find_milestone(
    conn: sqlite3.Connection, user_id: int, milestone: Milestone, *, include_deleted: bool
) -> StarterMilestone | None:
    live = "" if include_deleted else " AND deleted_at IS NULL"
    row = conn.execute(
        f"SELECT {_MILESTONE_COLUMNS} FROM starter_milestones "  # constants only
        f"WHERE user_id = ? AND milestone = ?{live}",
        (user_id, milestone.value),
    ).fetchone()
    return _to_milestone(row) if row is not None else None


def list_milestones(conn: sqlite3.Connection, user_id: int) -> list[StarterMilestone]:
    """The caller's live milestones, oldest unlock first."""
    rows = conn.execute(
        f"SELECT {_MILESTONE_COLUMNS} FROM starter_milestones "  # constants only
        "WHERE user_id = ? AND deleted_at IS NULL ORDER BY unlocked_at ASC, id ASC",
        (user_id,),
    ).fetchall()
    return [_to_milestone(r) for r in rows]


def insert_milestone_once(
    conn: sqlite3.Connection,
    user_id: int,
    milestone: Milestone,
    unlocked_at: datetime,
    *,
    retro: bool = False,
) -> StarterMilestone | None:
    """Persist a milestone once; ``None`` (no write, no audit) when the user already has it."""
    if _find_milestone(conn, user_id, milestone, include_deleted=True) is not None:
        return None

    def _insert_milestone_row(c: sqlite3.Connection) -> tuple[int, StarterMilestone]:
        stamp = clock.utc_now_iso()
        cursor = c.execute(
            "INSERT INTO starter_milestones "
            "(user_id, milestone, unlocked_at, retro, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, milestone.value, clock.iso_utc(unlocked_at), int(retro), stamp, stamp),
        )
        new_id = int(cursor.lastrowid or 0)
        created = _find_milestone(c, user_id, milestone, include_deleted=True)
        if created is None:
            raise LookupError(f"starter_milestone {new_id} vanished mid-mutation")
        return new_id, created

    return mutate(
        conn,
        entity_type="starter_milestone",
        operation="create",
        prev=None,
        action=_insert_milestone_row,
        user_id=user_id,
    )


def mark_announced(
    conn: sqlite3.Connection, user_id: int, milestone: Milestone, announced_at: datetime
) -> StarterMilestone | None:
    """Stamp ``announced_at`` once on a live milestone; ``None`` when missing or announced."""
    prev = _find_milestone(conn, user_id, milestone, include_deleted=False)
    if prev is None or prev.announced_at is not None:
        return None

    def _announce(c: sqlite3.Connection) -> tuple[int, StarterMilestone]:
        c.execute(
            "UPDATE starter_milestones SET announced_at = ?, updated_at = ? "
            "WHERE id = ? AND user_id = ?",
            (clock.iso_utc(announced_at), clock.utc_now_iso(), prev.id, user_id),
        )
        updated = _find_milestone(c, user_id, milestone, include_deleted=False)
        if updated is None:
            raise LookupError(f"starter_milestone {prev.id} vanished mid-mutation")
        return prev.id, updated

    return mutate(
        conn,
        entity_type="starter_milestone",
        operation="update",
        prev=prev,
        action=_announce,
        user_id=user_id,
    )


# -- check-ins -------------------------------------------------------------------------------


def _find_live_checkin(conn: sqlite3.Connection, user_id: int, day: date) -> StarterCheckin | None:
    row = conn.execute(
        f"SELECT {_CHECKIN_COLUMNS} FROM starter_checkins "  # constants only
        "WHERE user_id = ? AND day = ? AND deleted_at IS NULL",
        (user_id, day.isoformat()),
    ).fetchone()
    return _to_checkin(row) if row is not None else None


def list_checkins(conn: sqlite3.Connection, user_id: int, since: date) -> list[StarterCheckin]:
    """The caller's live check-ins with ``day >= since``, oldest day first."""
    rows = conn.execute(
        f"SELECT {_CHECKIN_COLUMNS} FROM starter_checkins "  # constants only
        "WHERE user_id = ? AND day >= ? AND deleted_at IS NULL ORDER BY day ASC, id ASC",
        (user_id, since.isoformat()),
    ).fetchall()
    return [_to_checkin(r) for r in rows]


def insert_checkin(conn: sqlite3.Connection, user_id: int, day: date) -> StarterCheckin:
    """Record a check-in for ``day``; the existing live one (no write, no audit) when present."""
    existing = _find_live_checkin(conn, user_id, day)
    if existing is not None:
        return existing

    def _insert_checkin_row(c: sqlite3.Connection) -> tuple[int, StarterCheckin]:
        cursor = c.execute(
            "INSERT INTO starter_checkins (user_id, day, created_at) VALUES (?, ?, ?)",
            (user_id, day.isoformat(), clock.utc_now_iso()),
        )
        new_id = int(cursor.lastrowid or 0)
        created = _find_live_checkin(c, user_id, day)
        if created is None:
            raise LookupError(f"starter_checkin {new_id} vanished mid-mutation")
        return new_id, created

    return mutate(
        conn,
        entity_type="starter_checkin",
        operation="create",
        prev=None,
        action=_insert_checkin_row,
        user_id=user_id,
    )


def soft_delete_checkin(conn: sqlite3.Connection, user_id: int, checkin_id: int) -> bool:
    """Undo the caller's live check-in; ``False`` (no-op) when missing, deleted or not theirs."""
    row = conn.execute(
        f"SELECT {_CHECKIN_COLUMNS} FROM starter_checkins "  # constants only
        "WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
        (checkin_id, user_id),
    ).fetchone()
    if row is None:
        return False

    def _delete(c: sqlite3.Connection) -> tuple[int, None]:
        c.execute(
            "UPDATE starter_checkins SET deleted_at = ? WHERE id = ? AND user_id = ?",
            (clock.utc_now_iso(), checkin_id, user_id),
        )
        return checkin_id, None

    mutate(
        conn,
        entity_type="starter_checkin",
        operation="delete",
        prev=_to_checkin(row),
        action=_delete,
        user_id=user_id,
    )
    return True


# -- state -----------------------------------------------------------------------------------


def get_state(conn: sqlite3.Connection, user_id: int) -> StarterStateRow | None:
    row = conn.execute(
        f"SELECT {_STATE_COLUMNS} FROM starter_state WHERE user_id = ?",  # constants
        (user_id,),
    ).fetchone()
    return _to_state_row(row) if row is not None else None


def upsert_state(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    launched_at: datetime | None = None,
    welcomed_at: datetime | None = None,
    last_seen_feed_at: datetime | None = None,
) -> StarterStateRow:
    """Create the user's row or set the given fields; a ``None`` argument keeps the stored value."""
    prev = get_state(conn, user_id)

    def _upsert(c: sqlite3.Connection) -> tuple[int, StarterStateRow]:
        c.execute(
            "INSERT INTO starter_state (user_id, launched_at, welcomed_at, last_seen_feed_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (user_id) DO UPDATE SET "
            "launched_at = COALESCE(excluded.launched_at, launched_at), "
            "welcomed_at = COALESCE(excluded.welcomed_at, welcomed_at), "
            "last_seen_feed_at = COALESCE(excluded.last_seen_feed_at, last_seen_feed_at)",
            (
                user_id,
                _iso_or_none(launched_at),
                _iso_or_none(welcomed_at),
                _iso_or_none(last_seen_feed_at),
            ),
        )
        stored = get_state(c, user_id)
        if stored is None:
            raise LookupError(f"starter_state {user_id} vanished mid-mutation")
        return user_id, stored

    return mutate(
        conn,
        entity_type="starter_state",
        operation="create" if prev is None else "update",
        prev=prev,
        action=_upsert,
        user_id=user_id,
    )
