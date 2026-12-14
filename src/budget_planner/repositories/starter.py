"""Starter repositories: milestones, check-ins, UI state (requirements S1.3, S1.5, S1.6; ADR-0022).

Milestones and check-ins soft delete and audit; ``starter_state`` is UI bookkeeping only.
Built on the shared ``OwnedTable`` helpers; every statement is scoped by ``user_id``.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import date, datetime

from budget_planner import clock
from budget_planner.domain.starter_tuning import NOTHING_TO_LOG_WINDOW_DAYS
from budget_planner.domain.starter_types import (
    Milestone,
    StarterBadgeSnapshot,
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


# -- milestone detection reads (S1.5, S1.6) ----------------------------------------------------
# Read-only, user-scoped first-date queries for the 14 milestones. Milestone detection is the
# starter's concern, so they live here rather than widening the source repositories. Live rows
# only; a source row deleted later never revokes a persisted milestone (the milestone row stays).

_FIRST_SQL: tuple[tuple[Milestone, str], ...] = (
    (
        Milestone.FIRST_ACCOUNT,
        ("SELECT MIN(created_at) FROM accounts WHERE user_id = ? AND deleted_at IS NULL"),
    ),
    (
        Milestone.FIRST_CATEGORY,
        (
            "SELECT MIN(created_at) FROM categories "
            "WHERE user_id = ? AND is_system = 0 AND deleted_at IS NULL"
        ),
    ),
    (
        Milestone.FIRST_ENTRY,
        (
            "SELECT MIN(t.created_at) FROM transactions t "
            "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
            "WHERE t.user_id = ? AND t.deleted_at IS NULL AND c.direction <> 'adjustment'"
        ),
    ),
    (
        Milestone.FIRST_RECURRING_RULE,
        ("SELECT MIN(created_at) FROM recurring_rules WHERE user_id = ? AND deleted_at IS NULL"),
    ),
    (
        Milestone.FIRST_PLANNED_PAYMENT,
        (
            "SELECT MIN(created_at) FROM planned_transactions "
            "WHERE user_id = ? AND recurring_rule_id IS NULL AND deleted_at IS NULL"
        ),
    ),
    (
        Milestone.FIRST_BUDGET,
        (
            "SELECT MIN(created_at) FROM ("
            "SELECT created_at FROM budget_defaults WHERE user_id = ? AND deleted_at IS NULL "
            "UNION ALL SELECT created_at FROM budget_recurring_overrides "
            "WHERE user_id = ? AND deleted_at IS NULL "
            "UNION ALL SELECT created_at FROM budget_one_off_overrides "
            "WHERE user_id = ? AND deleted_at IS NULL)"
        ),
    ),
    (
        Milestone.FIRST_GOAL,
        ("SELECT MIN(created_at) FROM goals WHERE user_id = ? AND deleted_at IS NULL"),
    ),
    (
        Milestone.FIRST_ALLOCATION,
        ("SELECT MIN(created_at) FROM goal_allocations WHERE user_id = ? AND deleted_at IS NULL"),
    ),
    (
        Milestone.FIRST_PASSKEY,
        (
            "SELECT MIN(created_at) FROM webauthn_credentials "
            "WHERE user_id = ? AND deleted_at IS NULL"
        ),
    ),
    (
        Milestone.FIRST_GOAL_REACHED,
        ("SELECT MIN(first_reached_at) FROM goals WHERE user_id = ? AND deleted_at IS NULL"),
    ),
)
_FIRST_RECONCILIATION_SQL = (
    "SELECT MIN(s.taken_at) FROM account_snapshots s JOIN accounts a ON a.id = s.account_id "
    "WHERE a.user_id = ? AND a.deleted_at IS NULL AND s.note = ?"
)
# A "nothing to log" check-in counts only with a real ledger entry in [D - 13, D] (S1.3), so the
# milestone needs a live check-in with such an entry; the window length comes from the tuning.
_FIRST_NO_SPEND_SQL = (
    "SELECT MIN(k.created_at) FROM starter_checkins k "
    "WHERE k.user_id = ? AND k.deleted_at IS NULL "
    "AND EXISTS (SELECT 1 FROM transactions t "
    "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
    "WHERE t.user_id = k.user_id AND t.deleted_at IS NULL AND c.direction <> 'adjustment' "
    "AND t.operation_date BETWEEN date(k.day, '-' || ? || ' days') AND k.day)"
)


def get_first_source_dates(
    conn: sqlite3.Connection, user_id: int, reconcile_note: str
) -> dict[Milestone, datetime]:
    """Earliest creation instant of each source behind the 12 row-backed milestones.

    Milestones whose source has no live row are absent. ``reconcile_note`` is the snapshot note
    that marks a reconcile (owned by ``account_reconcile``).
    """
    out: dict[Milestone, datetime] = {}
    queries: list[tuple[Milestone, str, tuple[int | str, ...]]] = [
        (m, sql, (user_id,) * sql.count("?")) for m, sql in _FIRST_SQL
    ]
    queries.append(
        (Milestone.FIRST_RECONCILIATION, _FIRST_RECONCILIATION_SQL, (user_id, reconcile_note))
    )
    queries.append(
        (
            Milestone.FIRST_NO_SPEND_CHECKIN,
            _FIRST_NO_SPEND_SQL,
            (user_id, NOTHING_TO_LOG_WINDOW_DAYS - 1),
        )
    )
    for milestone, sql, params in queries:
        value = conn.execute(sql, params).fetchone()[0]
        if value is not None:
            out[milestone] = parse_dt_required(value)
    return out


def _since_text(since: date | None) -> str:
    """ISO text of the lower bound; no bound reads the whole history."""
    return (since or date.min).isoformat()


def list_ledger_days(
    conn: sqlite3.Connection, user_id: int, since: date | None = None
) -> frozenset[date]:
    """Operation dates of the caller's live ledger entries (``>= since``), adjustments excluded."""
    rows = conn.execute(
        "SELECT DISTINCT t.operation_date FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
        "WHERE t.user_id = ? AND t.deleted_at IS NULL AND c.direction <> 'adjustment' "
        "AND t.operation_date >= ?",
        (user_id, _since_text(since)),
    ).fetchall()
    return frozenset(date.fromisoformat(r[0]) for r in rows)


def list_reconcile_rows(
    conn: sqlite3.Connection, user_id: int, reconcile_note: str, since: date | None = None
) -> list[tuple[date, int, int]]:
    """Each reconcile snapshot (day ``>= since``) as ``(day, typed balance, abs adjustment)``."""
    rows = conn.execute(
        "SELECT s.taken_at, s.balance, COALESCE(("
        "SELECT SUM(ABS(t.amount)) FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
        "WHERE t.user_id = ? AND t.account_id = s.account_id AND t.deleted_at IS NULL "
        "AND c.direction = 'adjustment' AND t.operation_date = substr(s.taken_at, 1, 10)), 0) "
        "FROM account_snapshots s JOIN accounts a ON a.id = s.account_id "
        "WHERE a.user_id = ? AND s.note = ? AND substr(s.taken_at, 1, 10) >= ? "
        "ORDER BY s.taken_at, s.id",
        (user_id, user_id, reconcile_note, _since_text(since)),
    ).fetchall()
    return [(parse_dt_required(r[0]).date(), r[1], r[2]) for r in rows]


def list_allocation_rows(
    conn: sqlite3.Connection, user_id: int, since: date | None = None
) -> list[tuple[date, str, int]]:
    """Live goal allocations (``op_date >= since``) as ``(op_date, account currency, amount)``."""
    rows = conn.execute(
        "SELECT g.op_date, a.currency, g.amount FROM goal_allocations g "
        "JOIN accounts a ON a.id = g.account_id "
        "WHERE g.user_id = ? AND a.user_id = g.user_id AND g.deleted_at IS NULL "
        "AND g.op_date >= ? ORDER BY g.op_date, g.id",
        (user_id, _since_text(since)),
    ).fetchall()
    return [(date.fromisoformat(r[0]), r[1], r[2]) for r in rows]


def latest_activity_day_before(
    conn: sqlite3.Connection, user_id: int, reconcile_note: str, before: date
) -> date | None:
    """Newest day older than ``before`` on which the caller had a check-in, ledger entry,
    reconcile snapshot or allocation; ``None`` when there is none (gap detection, S1.3)."""
    cutoff = before.isoformat()
    queries = (
        (
            "SELECT MAX(t.operation_date) FROM transactions t "
            "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
            "WHERE t.user_id = ? AND t.deleted_at IS NULL AND c.direction <> 'adjustment' "
            "AND t.operation_date < ?",
            (user_id, cutoff),
        ),
        (
            "SELECT MAX(day) FROM starter_checkins "
            "WHERE user_id = ? AND deleted_at IS NULL AND day < ?",
            (user_id, cutoff),
        ),
        (
            "SELECT MAX(substr(s.taken_at, 1, 10)) FROM account_snapshots s "
            "JOIN accounts a ON a.id = s.account_id "
            "WHERE a.user_id = ? AND s.note = ? AND substr(s.taken_at, 1, 10) < ?",
            (user_id, reconcile_note, cutoff),
        ),
        (
            "SELECT MAX(op_date) FROM goal_allocations "
            "WHERE user_id = ? AND deleted_at IS NULL AND op_date < ?",
            (user_id, cutoff),
        ),
    )
    found = [
        v for sql, params in queries if (v := conn.execute(sql, params).fetchone()[0]) is not None
    ]
    return date.fromisoformat(max(found)) if found else None


_RECORDED_SQL = (
    "SELECT MAX(t.created_at) FROM transactions t "
    "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
    "WHERE t.user_id = ? AND t.deleted_at IS NULL AND c.direction <> 'adjustment' "
    "AND t.operation_date >= ?",
    "SELECT MAX(created_at) FROM starter_checkins "
    "WHERE user_id = ? AND deleted_at IS NULL AND day >= ?",
    "SELECT MAX(created_at) FROM goal_allocations "
    "WHERE user_id = ? AND deleted_at IS NULL AND op_date >= ?",
)
_RECORDED_SNAPSHOT_SQL = (
    "SELECT MAX(s.taken_at) FROM account_snapshots s JOIN accounts a ON a.id = s.account_id "
    "WHERE a.user_id = ? AND s.note = ? AND substr(s.taken_at, 1, 10) >= ?"
)
_RECORDED_MILESTONE_SQL = (
    "SELECT MAX(unlocked_at) FROM starter_milestones "
    "WHERE user_id = ? AND deleted_at IS NULL AND retro = 0",
    "SELECT MAX(first_reached_at) FROM goals WHERE user_id = ? AND deleted_at IS NULL",
)


def latest_recorded_at(
    conn: sqlite3.Connection,
    user_id: int,
    reconcile_note: str,
    *,
    entries_since: date,
    reconciles_since: date,
    allocations_since: date,
) -> datetime | None:
    """Newest recording instant of a feed source whose event can still be live (S1.8).

    Ledger entries, check-ins and allocations use ``created_at``; reconcile snapshots have no
    ``created_at`` and use ``taken_at``. The ``*_since`` bounds are the event dates that can
    still feed; ``None`` when nothing qualifies.
    """
    entries, checkins, allocations = _RECORDED_SQL
    rows = [
        conn.execute(entries, (user_id, entries_since.isoformat())).fetchone()[0],
        conn.execute(checkins, (user_id, entries_since.isoformat())).fetchone()[0],
        conn.execute(allocations, (user_id, allocations_since.isoformat())).fetchone()[0],
        conn.execute(
            _RECORDED_SNAPSHOT_SQL, (user_id, reconcile_note, reconciles_since.isoformat())
        ).fetchone()[0],
        *(conn.execute(sql, (user_id,)).fetchone()[0] for sql in _RECORDED_MILESTONE_SQL),
    ]
    found = [parse_dt_required(v) for v in rows if v is not None]
    return max(found) if found else None


# -- badge snapshot (#721) ---------------------------------------------------------------------
# The header badge state cached per user, valid while its fingerprint matches (ADR draft
# starter-badge-state-cache). Derived data, written through ``OwnedTable``, so audited.


def _to_badge_snapshot(row: sqlite3.Row) -> StarterBadgeSnapshot:
    return StarterBadgeSnapshot(
        user_id=row["user_id"],
        fingerprint=row["fingerprint"],
        state=row["state"],
        fed=bool(row["fed"]),
        created_at=parse_dt_required(row["created_at"]),
        updated_at=parse_dt_required(row["updated_at"]),
    )


_BADGE: OwnedTable[StarterBadgeSnapshot] = OwnedTable(
    table="starter_badge_snapshots",
    entity_type="starter_badge_snapshot",
    columns="user_id, fingerprint, state, fed, created_at, updated_at",
    hydrate=_to_badge_snapshot,
    order_by="user_id ASC",
    id_column="user_id",
    soft_deletes=False,
)


def get_badge_snapshot(conn: sqlite3.Connection, user_id: int) -> StarterBadgeSnapshot | None:
    return find_owned(conn, _BADGE, user_id, {})


def upsert_badge_snapshot(
    conn: sqlite3.Connection, user_id: int, *, fingerprint: str, state: str, fed: bool
) -> StarterBadgeSnapshot:
    """Create or replace the caller's snapshot (audited ``create`` / ``update``)."""
    values = {"fingerprint": fingerprint, "state": state, "fed": int(fed)}
    if find_owned(conn, _BADGE, user_id, {}) is None:
        return insert_owned(conn, _BADGE, user_id, values)
    return update_owned(conn, _BADGE, user_id, user_id, values)


def _stamped(table: str) -> str:
    """Row count, newest id, newest stamp and the stamps summed in epoch seconds (an in-place
    edit moves the sum even when the clock went back)."""
    return (
        "SELECT printf('%s/%s/%s/%s', COUNT(*), MAX(id), MAX(updated_at), "
        "SUM(CAST(strftime('%s', updated_at) AS INTEGER))) FROM " + table + " WHERE user_id = ?"
    )


# Every input of the starter evaluation (``services.starter._evaluate``) is here; a new input
# is added in the same change. Each part is one scalar subquery of a single statement.
_FINGERPRINT_PARTS = (
    *(
        _stamped(table)
        for table in (
            "accounts",
            "categories",
            "transactions",
            "planned_transactions",
            "recurring_rules",
            "budget_defaults",
            "budget_recurring_overrides",
            "budget_one_off_overrides",
            "goals",
            "goal_allocations",
            "starter_milestones",
            "user_preferences",
        )
    ),
    # check-ins: insert and soft delete only
    "SELECT printf('%s/%s/%s/%s', COUNT(*), MAX(id), MAX(deleted_at), COUNT(deleted_at)) "
    "FROM starter_checkins WHERE user_id = ?",
    # budget baselines are written once
    "SELECT printf('%s/%s', COUNT(*), MAX(id)) FROM budget_period_baselines WHERE user_id = ?",
    # reconcile snapshots: insert-only
    "SELECT printf('%s/%s', COUNT(*), MAX(s.id)) FROM account_snapshots s "
    "JOIN accounts a ON a.id = s.account_id WHERE a.user_id = ?",
    # recurring overrides: edited in place without a stamp, so their content
    "SELECT group_concat(x, ';') FROM (SELECT printf('%s/%s/%s/%s/%s', o.id, o.state, "
    "o.amount_override, o.date_override, o.promoted_to_txn_id) AS x "
    "FROM recurring_rule_overrides o JOIN recurring_rules r ON r.id = o.rule_id "
    "WHERE r.user_id = ? ORDER BY o.id)",
    "SELECT printf('%s/%s/%s', launched_at, welcomed_at, last_seen_feed_at) "
    "FROM starter_state WHERE user_id = ?",
    # FX rates are shared by every user (no user_id, read whole); a refetch stamps fetched_at
    "SELECT printf('%s/%s/%s/%s', COUNT(*), MAX(id), MAX(fetched_at), "
    "SUM(CAST(strftime('%s', fetched_at) AS INTEGER))) FROM fx_rates",
)
_FINGERPRINT_SQL = "SELECT " + ", ".join("(" + part + ")" for part in _FINGERPRINT_PARTS)


def source_fingerprint(conn: sqlite3.Connection, user_id: int) -> str:
    """Digest of the caller's starter inputs, one statement; any write to them changes it.

    Reads accounts, categories, entries, planned rows, recurring rules and overrides, budgets
    and baselines, goals and allocations, milestones, check-ins, preferences, the starter
    state, reconcile snapshots and FX rates.
    """
    params = (user_id,) * _FINGERPRINT_SQL.count("?")
    row = conn.execute(_FINGERPRINT_SQL, params).fetchone()
    text = "|".join("" if value is None else str(value) for value in tuple(row))
    return hashlib.sha256(text.encode()).hexdigest()
