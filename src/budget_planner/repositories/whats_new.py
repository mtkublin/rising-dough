"""What's-new state repository (ADR-0191, #713): ``whats_new_state``, one row per user.

Writes are audited as ``whats_new_state`` through :func:`_shared.mutate` (ADR-0019,
ADR-0022). Every statement carries ``user_id = ?`` (G7b); the table is a bookkeeping row
(no soft delete), so an upsert replaces the whole row.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from budget_planner import clock
from budget_planner.repositories._shared import mutate, parse_dt


@dataclass(frozen=True, slots=True)
class WhatsNewRow:
    """The last release the user has seen notes for; ``seen_version`` is ``X.Y.Z`` or ``None``."""

    user_id: int
    seen_version: str | None
    seen_at: datetime | None


def get_seen(conn: sqlite3.Connection, user_id: int) -> WhatsNewRow | None:
    """The caller's row, or ``None`` when none exists yet."""
    row = conn.execute(
        "SELECT user_id, seen_version, seen_at FROM whats_new_state WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        return None
    return WhatsNewRow(
        user_id=row["user_id"],
        seen_version=row["seen_version"],
        seen_at=parse_dt(row["seen_at"]),
    )


def set_seen(
    conn: sqlite3.Connection, user_id: int, version: str | None, now: datetime
) -> WhatsNewRow:
    """Create or replace the caller's row with ``version`` seen at ``now`` and audit it."""
    prev = get_seen(conn, user_id)

    def _write(c: sqlite3.Connection) -> tuple[int, WhatsNewRow]:
        stamp = clock.iso_utc(now)
        c.execute(
            "INSERT INTO whats_new_state (user_id, seen_version, seen_at, updated_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET seen_version = excluded.seen_version, "
            "seen_at = excluded.seen_at, updated_at = excluded.updated_at",
            (user_id, version, stamp, stamp),
        )
        saved = get_seen(c, user_id)
        if saved is None:
            raise LookupError(f"whats_new_state {user_id} vanished mid-mutation")
        return user_id, saved

    return mutate(
        conn,
        entity_type="whats_new_state",
        operation="create" if prev is None else "update",
        prev=prev,
        action=_write,
        user_id=user_id,
    )
