"""Transaction repository — pure CRUD + rich filter support.

## User-scoping discipline (T-D16 / ADR-0061 §5)

Every function takes ``user_id`` as the first positional arg after ``conn``;
every SELECT / UPDATE / DELETE carries ``user_id = :user_id``; the
``tests/architecture/test_user_id_filter.py`` static test backstops the rule.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from budget_planner.domain.transactions import (
    NewTransaction,
    PatchTransaction,
    Transaction,
    TransactionFilter,
)
from budget_planner.repositories._shared import (
    FilterPart,
    OwnedTable,
    find_owned,
    in_parts,
    insert_owned,
    join_filter_parts,
    list_recently_deleted_owned,
    parse_dt,
    parse_dt_required,
    require_owned,
    soft_delete_owned,
    undelete_owned,
    update_owned,
)

_COLUMNS = (
    "id, user_id, operation_date, category_id, account_id, dest_account_id, "
    "amount, description, promoted_from_planned_id, "
    "promoted_from_recurring_rule_id, promoted_from_recurring_date, "
    "created_at, updated_at, deleted_at"
)


def _row_to_txn(row: sqlite3.Row) -> Transaction:
    return Transaction(
        id=row["id"],
        user_id=row["user_id"],
        operation_date=date.fromisoformat(row["operation_date"]),
        category_id=row["category_id"],
        account_id=row["account_id"],
        dest_account_id=row["dest_account_id"],
        amount=row["amount"],
        description=row["description"],
        promoted_from_planned_id=row["promoted_from_planned_id"],
        promoted_from_recurring_rule_id=row["promoted_from_recurring_rule_id"],
        promoted_from_recurring_date=(
            date.fromisoformat(row["promoted_from_recurring_date"])
            if row["promoted_from_recurring_date"] is not None
            else None
        ),
        created_at=parse_dt_required(row["created_at"]),
        updated_at=parse_dt_required(row["updated_at"]),
        deleted_at=parse_dt(row["deleted_at"]),
    )


_TRANSACTIONS: OwnedTable[Transaction] = OwnedTable(
    table="transactions",
    entity_type="transaction",
    columns=_COLUMNS,
    hydrate=_row_to_txn,
    order_by="operation_date DESC, id DESC",
)


def find_by_id(
    conn: sqlite3.Connection,
    user_id: int,
    txn_id: int,
    *,
    include_deleted: bool = False,
) -> Transaction | None:
    return find_owned(conn, _TRANSACTIONS, user_id, {"id": txn_id}, include_deleted=include_deleted)


# ADR-0136: the one predicate that hides soft-deleted accounts from derived reads.
_LIVE_ACCOUNT = (
    "t.account_id IN (SELECT a.id FROM accounts a "
    "WHERE a.user_id = t.user_id AND a.deleted_at IS NULL)"
)


def _txn_filter_clauses(
    filters: TransactionFilter,
    include_deleted: bool,
) -> tuple[list[str], list[object]]:
    return join_filter_parts(
        [
            *_txn_date_parts(filters),
            *in_parts("t.account_id", filters.account_ids),
            *in_parts("t.category_id", filters.category_ids),
            *in_parts("c.direction", (d.value for d in filters.directions or ())),
            *_txn_amount_text_parts(filters),
            *_txn_scope_parts(filters, include_deleted),
        ]
    )


def _txn_date_parts(filters: TransactionFilter) -> list[FilterPart]:
    parts: list[FilterPart] = []
    if filters.date_from is not None:
        parts.append(("t.operation_date >= ?", [filters.date_from.isoformat()]))
    if filters.date_to is not None:
        parts.append(("t.operation_date <= ?", [filters.date_to.isoformat()]))
    if filters.up_to_date is not None:
        parts.append(("t.operation_date <= ?", [filters.up_to_date.isoformat()]))
    return parts


def _txn_amount_text_parts(filters: TransactionFilter) -> list[FilterPart]:
    parts: list[FilterPart] = []
    if filters.amount_min is not None:
        parts.append(("t.amount >= ?", [filters.amount_min]))
    if filters.amount_max is not None:
        parts.append(("t.amount <= ?", [filters.amount_max]))
    if filters.description_contains is not None:
        parts.append(("t.description LIKE ?", [f"%{filters.description_contains}%"]))
    return parts


def _txn_scope_parts(filters: TransactionFilter, include_deleted: bool) -> list[FilterPart]:
    parts: list[FilterPart] = []
    if filters.account_or_dest is not None:
        parts.append(
            (
                "(t.account_id = ? OR t.dest_account_id = ?)",
                [filters.account_or_dest, filters.account_or_dest],
            )
        )
    if filters.live_accounts_only:
        parts.append((_LIVE_ACCOUNT, []))
    if not include_deleted:
        parts.append(("t.deleted_at IS NULL", []))
    return parts


def list_filtered(
    conn: sqlite3.Connection,
    user_id: int,
    filters: TransactionFilter,
    *,
    include_deleted: bool = False,
) -> list[Transaction]:
    cols = ", ".join(f"t.{c}" for c in _COLUMNS.split(", "))
    sql = (
        f"SELECT {cols} FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id"
    )
    clauses, params = _txn_filter_clauses(filters, include_deleted)
    clauses.insert(0, "t.user_id = ?")
    params.insert(0, user_id)
    sql += " WHERE " + " AND ".join(clauses)
    direction = "DESC" if filters.order_desc else "ASC"
    sql += f" ORDER BY t.operation_date {direction}, t.id {direction}"
    if filters.limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend([filters.limit, filters.offset])
    rows = conn.execute(sql, params).fetchall()
    return [_row_to_txn(r) for r in rows]


def count_filtered(
    conn: sqlite3.Connection,
    user_id: int,
    filters: TransactionFilter | None = None,
    *,
    include_deleted: bool = False,
) -> int:
    """``COUNT(*)`` of the user's rows matching ``filters`` (limit/offset ignored)."""
    clauses, params = _txn_filter_clauses(filters or TransactionFilter(), include_deleted)
    clauses.insert(0, "t.user_id = ?")
    params.insert(0, user_id)
    sql = (
        "SELECT COUNT(*) FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
        "WHERE " + " AND ".join(clauses)
    )
    return int(conn.execute(sql, params).fetchone()[0])


def sum_legs_by_direction(
    conn: sqlite3.Connection,
    user_id: int,
    account_id: int,
    *,
    up_to_date: date | None = None,
) -> list[tuple[str, bool, bool, int]]:
    """``SUM(amount)`` of live rows touching ``account_id``, grouped.

    Returns ``(category direction, is_source, is_dest, total)`` rows; the caller
    applies the sign rule (ADR-0008) via the canonical balance owner.
    """
    clauses = ["t.user_id = ?", "t.deleted_at IS NULL"]
    params: list[object] = [account_id, account_id, user_id]
    if up_to_date is not None:
        clauses.append("t.operation_date <= ?")
        params.append(up_to_date.isoformat())
    params.extend([account_id, account_id])
    sql = (
        "SELECT c.direction, t.account_id = ? AS is_source, "
        "t.dest_account_id = ? AS is_dest, SUM(t.amount) "
        "FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
        "WHERE " + " AND ".join(clauses) + " AND (t.account_id = ? OR t.dest_account_id = ?) "
        "GROUP BY c.direction, is_source, is_dest"
    )
    return [
        (str(r[0]), bool(r[1]), bool(r[2]), int(r[3])) for r in conn.execute(sql, params).fetchall()
    ]


def sum_legs_by_account(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    up_to_date: date | None = None,
) -> list[tuple[str, int, int | None, int]]:
    """One-query ``SUM(amount)`` of the user's live rows, grouped per account pair.

    Returns ``(category direction, account_id, dest_account_id, total)`` rows for
    every account at once (T-Q234); the balance owner applies the sign rule.
    """
    clauses = ["t.user_id = ?", "t.deleted_at IS NULL"]
    params: list[object] = [user_id]
    if up_to_date is not None:
        clauses.append("t.operation_date <= ?")
        params.append(up_to_date.isoformat())
    sql = (
        "SELECT c.direction, t.account_id, t.dest_account_id, SUM(t.amount) "
        "FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
        "WHERE " + " AND ".join(clauses) + " "
        "GROUP BY c.direction, t.account_id, t.dest_account_id"
    )
    return [
        (str(r[0]), int(r[1]), None if r[2] is None else int(r[2]), int(r[3]))
        for r in conn.execute(sql, params).fetchall()
    ]


def sum_legs_by_day(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    since: date,
    until: date,
) -> list[tuple[date, str, int, int | None, int]]:
    """Like :func:`sum_legs_by_account` for ``since <= operation_date <= until``, per day."""
    sql = (
        "SELECT t.operation_date, c.direction, t.account_id, t.dest_account_id, SUM(t.amount) "
        "FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
        "WHERE t.user_id = ? AND t.deleted_at IS NULL "
        "AND t.operation_date >= ? AND t.operation_date <= ? "
        "GROUP BY t.operation_date, c.direction, t.account_id, t.dest_account_id"
    )
    rows = conn.execute(sql, (user_id, since.isoformat(), until.isoformat())).fetchall()
    return [
        (
            date.fromisoformat(str(r[0])),
            str(r[1]),
            int(r[2]),
            None if r[3] is None else int(r[3]),
            int(r[4]),
        )
        for r in rows
    ]


def _normalise_txn_patch(changes: dict[str, object]) -> dict[str, object]:
    norm: dict[str, object] = {}
    for key, value in changes.items():
        if key == "operation_date" and isinstance(value, date):
            norm[key] = value.isoformat()
        else:
            norm[key] = value
    return norm


def create(conn: sqlite3.Connection, user_id: int, data: NewTransaction) -> Transaction:
    # A rule keeps firing after its category is archived (F1.6a): its occurrence resolves the
    # category with archived rows included; accounts stay live-only.
    from_rule = data.promoted_from_recurring_rule_id is not None
    require_owned(
        conn,
        user_id,
        account_ids=(data.account_id, data.dest_account_id),
        category_ids=() if from_rule else (data.category_id,),
    )
    if from_rule:
        require_owned(conn, user_id, category_ids=(data.category_id,), include_deleted=True)
    return insert_owned(
        conn,
        _TRANSACTIONS,
        user_id,
        {
            "operation_date": data.operation_date.isoformat(),
            "category_id": data.category_id,
            "account_id": data.account_id,
            "dest_account_id": data.dest_account_id,
            "amount": data.amount,
            "description": data.description,
            "promoted_from_planned_id": data.promoted_from_planned_id,
            "promoted_from_recurring_rule_id": data.promoted_from_recurring_rule_id,
            "promoted_from_recurring_date": (
                data.promoted_from_recurring_date.isoformat()
                if data.promoted_from_recurring_date is not None
                else None
            ),
        },
    )


def update(
    conn: sqlite3.Connection,
    user_id: int,
    txn_id: int,
    data: PatchTransaction,
) -> Transaction:
    return update_owned(
        conn,
        _TRANSACTIONS,
        user_id,
        txn_id,
        _normalise_txn_patch(data.as_dict()),
        account_ids=(data.account_id, data.dest_account_id),
        category_ids=(data.category_id,),
    )


def soft_delete(conn: sqlite3.Connection, user_id: int, txn_id: int) -> None:
    soft_delete_owned(conn, _TRANSACTIONS, user_id, txn_id)


def list_recently_deleted(
    conn: sqlite3.Connection, user_id: int, *, days: int = 90, limit: int = 500
) -> list[Transaction]:
    """T-R70 — soft-deleted transactions within the last `days` days (ADR-0019)."""
    return list_recently_deleted_owned(conn, _TRANSACTIONS, user_id, days=days, limit=limit)


def undelete(conn: sqlite3.Connection, user_id: int, txn_id: int) -> Transaction:
    return undelete_owned(conn, _TRANSACTIONS, user_id, txn_id)


def count_referencing_account(conn: sqlite3.Connection, user_id: int, account_id: int) -> int:
    """Count live (not soft-deleted) rows using the account as source or destination (T-UR33)."""
    row = conn.execute(
        "SELECT COUNT(*) FROM transactions "
        "WHERE user_id = ? AND deleted_at IS NULL AND (account_id = ? OR dest_account_id = ?)",
        (user_id, account_id, account_id),
    ).fetchone()
    return int(row[0])


__all__ = [
    "PromotedOccurrence",
    "account_last_used",
    "category_usage",
    "count_filtered",
    "count_referencing_account",
    "create",
    "find_by_id",
    "list_filtered",
    "list_link_candidates",
    "list_promoted_occurrences",
    "list_recently_deleted",
    "operation_dates",
    "set_occurrence_link",
    "soft_delete",
    "sum_legs_by_account",
    "sum_legs_by_day",
    "sum_legs_by_direction",
    "undelete",
    "update",
]


def latest_operation_date_by_account(
    conn: sqlite3.Connection, user_id: int, category_id: int
) -> dict[int, date]:
    """Return ``{account_id: max(operation_date)}`` for live transactions in one category."""
    rows = conn.execute(
        """
        SELECT account_id, MAX(operation_date) AS d
        FROM transactions
        WHERE user_id = ? AND category_id = ? AND deleted_at IS NULL
        GROUP BY account_id
        """,
        (user_id, category_id),
    ).fetchall()
    return {row["account_id"]: date.fromisoformat(row["d"]) for row in rows if row["d"] is not None}


@dataclass(frozen=True)
class PromotedOccurrence:
    """A live transaction promoted from a recurring rule occurrence (T-LU06)."""

    rule_id: int
    occurrence_date: date
    txn_id: int


def list_promoted_occurrences(
    conn: sqlite3.Connection,
    user_id: int,
    start: date,
    end: date,
    *,
    dated: tuple[date, date] | None = None,
) -> list[PromotedOccurrence]:
    """Live transactions promoted from a rule, recurring date in ``[start, end)``.

    ``dated`` adds the ones whose own operation date is in that half-open range even when
    the stamp is outside ``[start, end)`` (a transaction re-dated away from its stamp).
    """
    lo, hi = dated or (start, start)  # an empty range when no re-dated transactions are wanted
    rows = conn.execute(
        """
        SELECT promoted_from_recurring_rule_id AS rule_id,
               promoted_from_recurring_date AS occurrence_date,
               id AS txn_id
        FROM transactions
        WHERE user_id = ? AND deleted_at IS NULL
          AND promoted_from_recurring_rule_id IS NOT NULL
          AND ((promoted_from_recurring_date >= ? AND promoted_from_recurring_date < ?)
               OR (operation_date >= ? AND operation_date < ?))
        ORDER BY promoted_from_recurring_date ASC, id ASC
        """,
        (
            user_id,
            start.isoformat(),
            end.isoformat(),
            lo.isoformat(),
            hi.isoformat(),
        ),
    ).fetchall()
    return [
        PromotedOccurrence(
            rule_id=r["rule_id"],
            occurrence_date=date.fromisoformat(r["occurrence_date"]),
            txn_id=r["txn_id"],
        )
        for r in rows
    ]


def operation_dates(
    conn: sqlite3.Connection, user_id: int, txn_ids: Sequence[int]
) -> dict[int, date]:
    """``{txn_id: operation_date}`` of the caller's live transactions among ``txn_ids``."""
    if not txn_ids:
        return {}
    marks = ", ".join("?" for _ in txn_ids)
    rows = conn.execute(
        f"SELECT id, operation_date FROM transactions "
        f"WHERE user_id = ? AND deleted_at IS NULL AND id IN ({marks})",
        (user_id, *txn_ids),
    ).fetchall()
    return {r["id"]: date.fromisoformat(r["operation_date"]) for r in rows}


def list_link_candidates(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    account_id: int,
    direction: str,
    around: date,
    amount: int,
    days: int = 15,
    search: str | None = None,
    txn_id: int | None = None,
) -> list[Transaction]:
    """Live unlinked transactions a manual link may pick (F3.12k, D7).

    Same account and category direction, ``operation_date`` within ``days`` of
    ``around``, not stamped as promoted/linked (no ``promoted_from_*`` and no
    planned row pointing at it), closest amount first then closest date.
    ``txn_id`` narrows the read to one row (the link-time eligibility check).
    """
    cols = ", ".join(f"t.{c}" for c in _COLUMNS.split(", "))
    sql = (
        f"SELECT {cols} FROM transactions t "
        "JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id "
        "WHERE t.user_id = ? AND t.deleted_at IS NULL AND t.account_id = ? "
        "AND c.direction = ? "
        "AND t.promoted_from_planned_id IS NULL "
        "AND t.promoted_from_recurring_rule_id IS NULL "
        "AND t.id NOT IN (SELECT p.promoted_to_txn_id FROM planned_transactions p "
        "WHERE p.user_id = t.user_id AND p.promoted_to_txn_id IS NOT NULL) "
        "AND t.operation_date >= ? AND t.operation_date <= ?"
    )
    params: list[object] = [
        user_id,
        account_id,
        direction,
        (around - timedelta(days=days)).isoformat(),
        (around + timedelta(days=days)).isoformat(),
    ]
    if txn_id is not None:
        sql += " AND t.id = ?"
        params.append(txn_id)
    if search:
        sql += " AND t.description LIKE ?"
        params.append(f"%{search}%")
    sql += (
        " ORDER BY ABS(t.amount - ?) ASC, "
        "ABS(julianday(t.operation_date) - julianday(?)) ASC, t.id ASC"
    )
    params.extend([amount, around.isoformat()])
    return [_row_to_txn(r) for r in conn.execute(sql, params).fetchall()]


def set_occurrence_link(
    conn: sqlite3.Connection,
    user_id: int,
    txn_id: int,
    *,
    planned_id: int | None = None,
    rule_id: int | None = None,
    rule_date: date | None = None,
) -> Transaction:
    """Stamp (or, with all ``None``, clear) the promotion columns of a transaction; audited."""
    return update_owned(
        conn,
        _TRANSACTIONS,
        user_id,
        txn_id,
        {
            "promoted_from_planned_id": planned_id,
            "promoted_from_recurring_rule_id": rule_id,
            "promoted_from_recurring_date": rule_date.isoformat() if rule_date else None,
        },
    )


def category_usage(
    conn: sqlite3.Connection, user_id: int, *, since: date | None = None, until: date | None = None
) -> list[tuple[int, int, date]]:
    """Return ``(category_id, live entry count, latest operation_date)`` per used category.

    One grouped read over live transactions (T-UR34g); categories with no live
    transaction are absent. ``since`` / ``until`` keep only entries dated inside that
    inclusive window (R1: the picker's recent-chips window).
    """
    since_iso = since.isoformat() if since is not None else None
    until_iso = until.isoformat() if until is not None else None
    rows = conn.execute(
        """
        SELECT category_id, COUNT(*) AS n, MAX(operation_date) AS d
        FROM transactions
        WHERE user_id = ? AND deleted_at IS NULL
          AND (? IS NULL OR operation_date >= ?)
          AND (? IS NULL OR operation_date <= ?)
        GROUP BY category_id
        """,
        (user_id, since_iso, since_iso, until_iso, until_iso),
    ).fetchall()
    return [(row["category_id"], row["n"], date.fromisoformat(row["d"])) for row in rows]


def account_last_used(conn: sqlite3.Connection, user_id: int) -> dict[int, date]:
    """Return ``{account_id: latest operation_date}`` of live, non-adjustment transactions.

    Reconciliation entries (direction ``adjustment``) are no use of the account: they are left
    out. Accounts with no such transaction are absent (T-UR00b, the new-entry account order).
    """
    rows = conn.execute(
        """
        SELECT t.account_id AS account_id, MAX(t.operation_date) AS d
        FROM transactions t
        JOIN categories c ON c.id = t.category_id AND c.user_id = ?
        WHERE t.user_id = ? AND t.deleted_at IS NULL AND c.direction != 'adjustment'
        GROUP BY t.account_id
        """,
        (user_id, user_id),
    ).fetchall()
    return {row["account_id"]: date.fromisoformat(row["d"]) for row in rows}
