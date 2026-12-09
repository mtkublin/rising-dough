"""Link an unpromoted occurrence to an existing transaction, and unlink it (T-LU11, F3.12k, D7).

"Paid by existing…": a planned item or a recurring occurrence is matched to a
transaction the user already entered. No transaction is created and its amount
wins. A recurring occurrence is linked by stamping the transaction's
``promoted_from_recurring_*`` columns (so ``next_due`` skips it, F3.6); a planned
item additionally gets ``promoted_to_txn_id``. Link and unlink each run in one
``db_transaction`` and are audited. A transaction created by promote is told
from a linked one by its ``create`` audit row (it carried the promotion columns
from the insert); such a row cannot be unlinked. A linked row is listed at the
transaction's date, keeping the occurrence's own date as its key (#549).
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass

from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.recurring_schedule import cycle_slot, generate_occurrences
from budget_planner.domain.transactions import Transaction
from budget_planner.repositories import (
    audit as audit_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services._promotion import ValidationError
from budget_planner.services.planned import PlannedNotFoundError
from budget_planner.services.recurring import (
    InactiveRecurringError,
    RecurringNotFoundError,
    refresh_next_due,
)
from budget_planner.services.recurring_skip import is_skipped, promoted_slot_txns

WINDOW_DAYS = 15


class TransactionNotFoundError(LookupError):
    """The transaction to link is missing, deleted or another user's (404)."""


@dataclass(frozen=True, slots=True)
class PlannedOccurrence:
    """An unpromoted planned item."""

    planned_id: int


@dataclass(frozen=True, slots=True)
class RuleOccurrence:
    """One canonical occurrence of a recurring rule."""

    rule_id: int
    occurrence_date: dt.date


Occurrence = PlannedOccurrence | RuleOccurrence


@dataclass(frozen=True, slots=True)
class _Target:
    account_id: int
    direction: str
    day: dt.date
    amount: int
    rule: RecurringRule | None


def _load_rule(conn: sqlite3.Connection, user_id: int, rule_id: int) -> RecurringRule:
    rule = recurring_repo.find_rule(conn, user_id, rule_id)
    if rule is None:
        raise RecurringNotFoundError(rule_id)
    if not rule.active:
        raise InactiveRecurringError(rule_id)
    return rule


def _direction(conn: sqlite3.Connection, user_id: int, category_id: int) -> str:
    category = categories_repo.find_by_id(conn, user_id, category_id, include_deleted=True)
    if category is None:
        raise LookupError(f"category {category_id} not found")
    return category.direction.value


def _promoted_txn_id(
    conn: sqlite3.Connection, user_id: int, rule: RecurringRule, occ: RuleOccurrence
) -> int | None:
    """The transaction promoted or linked for the occurrence's cycle slot, if any (T-MT46)."""
    day = occ.occurrence_date
    slots = promoted_slot_txns(conn, user_id, rule, day, day + dt.timedelta(days=1))
    return slots.get(cycle_slot(rule, day))


def _target(conn: sqlite3.Connection, user_id: int, occ: Occurrence) -> _Target:
    """Resolve a still-unlinked occurrence; 404 when it is not the caller's, 422 when handled."""
    if isinstance(occ, PlannedOccurrence):
        row = planned_repo.find_by_id(conn, user_id, occ.planned_id)
        if row is None:
            raise PlannedNotFoundError(occ.planned_id)
        if row.promoted_to_txn_id is not None:
            raise ValidationError("planned item is already promoted or linked")
        return _Target(
            row.account_id,
            _direction(conn, user_id, row.category_id),
            row.operation_date,
            row.amount,
            None,
        )
    rule = _load_rule(conn, user_id, occ.rule_id)
    day = occ.occurrence_date
    if not generate_occurrences(rule, day, day):
        raise ValidationError(f"{day.isoformat()} is not an occurrence")
    if _promoted_txn_id(conn, user_id, rule, occ) is not None:
        raise ValidationError(f"{day.isoformat()} is already promoted or linked")
    if is_skipped(conn, user_id, rule.id, day):
        raise ValidationError(f"{day.isoformat()} is skipped; undo the skip first")
    return _Target(
        rule.account_id,
        _direction(conn, user_id, rule.category_id),
        day,
        rule.default_amount,
        rule,
    )


def _eligible(
    conn: sqlite3.Connection,
    user_id: int,
    target: _Target,
    *,
    search: str | None = None,
    txn_id: int | None = None,
) -> list[Transaction]:
    return transactions_repo.list_link_candidates(
        conn,
        user_id,
        account_id=target.account_id,
        direction=target.direction,
        around=target.day,
        amount=target.amount,
        days=WINDOW_DAYS,
        search=search,
        txn_id=txn_id,
    )


def candidates(
    conn: sqlite3.Connection, user_id: int, occ: Occurrence, *, search: str | None = None
) -> list[Transaction]:
    """Transactions the occurrence may be paid by, closest amount then date first."""
    return _eligible(conn, user_id, _target(conn, user_id, occ), search=search)


def link(conn: sqlite3.Connection, user_id: int, occ: Occurrence, txn_id: int) -> Transaction:
    """Pay ``occ`` by the existing transaction ``txn_id`` (404 foreign, 422 ineligible)."""
    with db_transaction(conn):
        if transactions_repo.find_by_id(conn, user_id, txn_id) is None:
            raise TransactionNotFoundError(txn_id)
        target = _target(conn, user_id, occ)
        if not _eligible(conn, user_id, target, txn_id=txn_id):
            raise ValidationError(
                "transaction cannot be linked: it is already linked or does not match "
                f"the occurrence (same account, same direction, within {WINDOW_DAYS} days)"
            )
        if isinstance(occ, PlannedOccurrence):
            txn = transactions_repo.set_occurrence_link(
                conn, user_id, txn_id, planned_id=occ.planned_id
            )
            planned_repo.stamp_promotion(conn, user_id, occ.planned_id, txn_id)
            return txn
        txn = transactions_repo.set_occurrence_link(
            conn, user_id, txn_id, rule_id=occ.rule_id, rule_date=occ.occurrence_date
        )
        rule = target.rule
        if rule is not None:
            refresh_next_due(conn, user_id, rule, floor=rule.next_due)
        return txn


def _created_by_promote(conn: sqlite3.Connection, user_id: int, txn_id: int) -> bool:
    """Whether the transaction came from promote; fails closed without a ``create`` audit row."""
    for entry in audit_repo.list_entries(conn, user_id, "transaction", txn_id):
        if entry.operation.value != "create":
            continue
        new = json.loads(entry.new_json) if entry.new_json else {}
        return (
            new.get("promoted_from_planned_id") is not None
            or new.get("promoted_from_recurring_rule_id") is not None
        )
    return True  # legacy row with no create audit: cannot prove it was linked


def linked_transactions(
    conn: sqlite3.Connection, user_id: int, txn_ids: Iterable[int]
) -> dict[int, Transaction]:
    """The given transactions that stand for an occurrence by a link (not by promote).

    Read-only, for the Upcoming view: a row paid by a linked transaction shows its
    description and date and offers ``unlink``; a promoted one does neither.
    """
    linked: dict[int, Transaction] = {}
    for txn_id in txn_ids:
        txn = transactions_repo.find_by_id(conn, user_id, txn_id)
        if txn is not None and not _created_by_promote(conn, user_id, txn_id):
            linked[txn_id] = txn
    return linked


def unlink(conn: sqlite3.Connection, user_id: int, occ: Occurrence) -> Transaction:
    """Return a linked occurrence to pending; 422 when it is not linked or was promoted."""
    with db_transaction(conn):
        rule: RecurringRule | None = None
        if isinstance(occ, PlannedOccurrence):
            row = planned_repo.find_by_id(conn, user_id, occ.planned_id)
            if row is None:
                raise PlannedNotFoundError(occ.planned_id)
            txn_id = row.promoted_to_txn_id
        else:
            rule = _load_rule(conn, user_id, occ.rule_id)
            txn_id = _promoted_txn_id(conn, user_id, rule, occ)
        if txn_id is None:
            raise ValidationError("occurrence is not linked to a transaction")
        if _created_by_promote(conn, user_id, txn_id):
            raise ValidationError("the transaction was created by promote; it cannot be unlinked")
        txn = transactions_repo.set_occurrence_link(conn, user_id, txn_id)
        if isinstance(occ, PlannedOccurrence):
            planned_repo.clear_promotion(conn, user_id, occ.planned_id, txn_ids=frozenset({txn_id}))
        elif rule is not None:
            refresh_next_due(conn, user_id, rule, floor=min(rule.next_due, occ.occurrence_date))
        return txn


__all__ = [
    "Occurrence",
    "PlannedOccurrence",
    "RuleOccurrence",
    "TransactionNotFoundError",
    "candidates",
    "link",
    "linked_transactions",
    "unlink",
]
