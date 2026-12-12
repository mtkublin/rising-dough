"""Starter repositories: milestones, check-ins, UI state (requirements S1.3, S1.5, S1.6; ADR-0022).

Milestones and check-ins soft delete and audit; ``starter_state`` is UI bookkeeping only.
Built on the shared ``OwnedTable`` helpers; every statement is scoped by ``user_id``.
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
from budget_planner.repositories._shared import (
    OwnedTable,
    find_owned,
    insert_owned,
    list_owned,
    parse_dt,
    parse_dt_required,
    soft_delete_found,
    update_owned,
)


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


_MILESTONE: OwnedTable[StarterMilestone] = OwnedTable(
    table="starter_milestones",
    entity_type="starter_milestone",
    columns=(
        "id, user_id, milestone, unlocked_at, retro, announced_at, "
        "created_at, updated_at, deleted_at"
    ),
    hydrate=_to_milestone,
    order_by="unlocked_at ASC, id ASC",
)
_CHECKIN: OwnedTable[StarterCheckin] = OwnedTable(
    table="starter_checkins",
    entity_type="starter_checkin",
    columns="id, user_id, day, created_at, deleted_at",
    hydrate=_to_checkin,
    order_by="day ASC, id ASC",
    updated_at=False,
)
_STATE: OwnedTable[StarterStateRow] = OwnedTable(
    table="starter_state",
    entity_type="starter_state",
    columns="user_id, launched_at, welcomed_at, last_seen_feed_at",
    hydrate=_to_state_row,
    order_by="user_id ASC",
    id_column="user_id",
    created_at=False,
    updated_at=False,
    soft_deletes=False,
)


# -- milestones ------------------------------------------------------------------------------


def list_milestones(conn: sqlite3.Connection, user_id: int) -> list[StarterMilestone]:
    """The caller's live milestones, oldest unlock first."""
    return list_owned(conn, _MILESTONE, user_id)


def insert_milestone_once(
    conn: sqlite3.Connection,
    user_id: int,
    milestone: Milestone,
    unlocked_at: datetime,
    *,
    retro: bool = False,
) -> StarterMilestone | None:
    """Persist a milestone once; ``None`` (no write, no audit) when the user already has it."""
    key = {"milestone": milestone.value}
    if find_owned(conn, _MILESTONE, user_id, key, include_deleted=True) is not None:
        return None
    values = {**key, "unlocked_at": clock.iso_utc(unlocked_at), "retro": int(retro)}
    return insert_owned(conn, _MILESTONE, user_id, values)


def mark_announced(
    conn: sqlite3.Connection, user_id: int, milestone: Milestone, announced_at: datetime
) -> StarterMilestone | None:
    """Stamp ``announced_at`` once on a live milestone; ``None`` when missing or announced."""
    current = find_owned(conn, _MILESTONE, user_id, {"milestone": milestone.value})
    if current is None or current.announced_at is not None:
        return None
    return update_owned(
        conn, _MILESTONE, user_id, current.id, {"announced_at": clock.iso_utc(announced_at)}
    )


# -- check-ins -------------------------------------------------------------------------------


def list_checkins(conn: sqlite3.Connection, user_id: int, since: date) -> list[StarterCheckin]:
    """The caller's live check-ins with ``day >= since``, oldest day first."""
    return list_owned(conn, _CHECKIN, user_id, at_least={"day": since.isoformat()})


def insert_checkin(conn: sqlite3.Connection, user_id: int, day: date) -> StarterCheckin:
    """Record a check-in for ``day``; the existing live one (no write, no audit) when present."""
    key = {"day": day.isoformat()}
    existing = find_owned(conn, _CHECKIN, user_id, key)
    return existing if existing is not None else insert_owned(conn, _CHECKIN, user_id, key)


def soft_delete_checkin(conn: sqlite3.Connection, user_id: int, checkin_id: int) -> bool:
    """Undo the caller's live check-in; ``False`` (no-op) when missing, deleted or not theirs."""
    prev = find_owned(conn, _CHECKIN, user_id, {"id": checkin_id})
    if prev is None:
        return False
    soft_delete_found(conn, _CHECKIN, user_id, checkin_id, prev)
    return True


# -- state -----------------------------------------------------------------------------------


def get_state(conn: sqlite3.Connection, user_id: int) -> StarterStateRow | None:
    return find_owned(conn, _STATE, user_id, {})


def upsert_state(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    launched_at: datetime | None = None,
    welcomed_at: datetime | None = None,
    last_seen_feed_at: datetime | None = None,
) -> StarterStateRow:
    """Create the user's row or set the given fields; a ``None`` argument keeps the stored value."""
    given = {
        "launched_at": launched_at,
        "welcomed_at": welcomed_at,
        "last_seen_feed_at": last_seen_feed_at,
    }
    changes = {name: clock.iso_utc(value) for name, value in given.items() if value is not None}
    if find_owned(conn, _STATE, user_id, {}) is None:
        return insert_owned(conn, _STATE, user_id, changes)
    return update_owned(conn, _STATE, user_id, user_id, changes)
