"""Recompute a recurring rule's ``next_due`` from kept skips and promotions (T-LU07, F3.6, D6).

``next_due`` is the earliest occurrence, searched from a floor, that is neither
promoted (or linked: both stamp the transaction's promotion columns) nor skipped.
The persisting orchestrators (skip, undo, promote) live in ``services/recurring.py``,
the only module allowed to import the audit-free ``_unaudited`` helpers.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import sqlite3

from budget_planner.domain.enums import OverrideState
from budget_planner.domain.errors import ConflictError
from budget_planner.domain.recurring import NewRecurringOverride, RecurringOverride, RecurringRule
from budget_planner.domain.recurring_schedule import cycle_slot, generate_occurrences
from budget_planner.repositories import (
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.services._promotion import ValidationError

_WINDOW = dt.timedelta(days=800)
# A promotion stamp sits at most one cycle slot (a year) from the occurrence of its slot.
SLOT_PAD = dt.timedelta(days=366)


class RecurringNotFoundError(LookupError):
    """Raised when the rule_id does not exist (or is soft-deleted)."""


class InactiveRecurringError(RuntimeError):
    """Raised when attempting to promote an inactive (deactivated) rule."""


class StaleOccurrenceError(ConflictError):
    """The occurrence a skip or promote acted on is not the rule's ``next_due`` (T-MT13)."""


def promoted_slot_txns(
    conn: sqlite3.Connection, user_id: int, rule: RecurringRule, start: dt.date, end: dt.date
) -> dict[int, int]:
    """``{cycle slot: txn_id}`` of the rule's promotions whose slot may reach ``[start, end)``.

    A promoted transaction belongs to its cycle slot whatever day it was stamped with, so
    a day-of-month edit never orphans it (F3.2, F3.8, T-MT46). The first transaction wins.
    """
    slots: dict[int, int] = {}
    for p in transactions_repo.list_promoted_occurrences(
        conn, user_id, start - SLOT_PAD, end + SLOT_PAD
    ):
        if p.rule_id == rule.id:
            slots.setdefault(cycle_slot(rule, p.occurrence_date), p.txn_id)
    return slots


def recompute_next_due(
    conn: sqlite3.Connection, user_id: int, rule: RecurringRule, *, floor: dt.date
) -> dt.date | None:
    """Earliest occurrence on or after ``floor`` neither promoted, linked nor skipped.

    ``None`` when the schedule ends (``end_date``) with every remaining occurrence handled.
    """
    schedule = dataclasses.replace(rule, active=True)
    start = max(floor, rule.start_date)
    while rule.end_date is None or start <= rule.end_date:
        end = start + _WINDOW
        slots = promoted_slot_txns(conn, user_id, rule, start, end)
        handled = {
            o.occurrence_date
            for o in recurring_repo.list_overrides_in_window(conn, user_id, start, end)
            if o.rule_id == rule.id and o.state is OverrideState.SKIPPED
        }
        for occ in generate_occurrences(schedule, start, end - dt.timedelta(days=1)):
            if (
                occ.occurrence_date not in handled
                and cycle_slot(rule, occ.occurrence_date) not in slots
            ):
                return occ.occurrence_date
        start = end
    return None


def override_on(
    conn: sqlite3.Connection, user_id: int, rule_id: int, d: dt.date
) -> RecurringOverride | None:
    """The override row kept for occurrence ``d`` (any state), if any."""
    overrides = recurring_repo.list_overrides_all(conn, user_id, rule_id)
    return next((o for o in overrides if o.occurrence_date == d), None)


def is_skipped(conn: sqlite3.Connection, user_id: int, rule_id: int, d: dt.date) -> bool:
    """Whether ``d`` carries a kept ``skipped`` override."""
    row = override_on(conn, user_id, rule_id, d)
    return row is not None and row.state is OverrideState.SKIPPED


def with_state(existing: RecurringOverride, state: OverrideState) -> NewRecurringOverride:
    """``existing`` re-stated, keeping its amount, description and date (skip / undo, F3.6)."""
    return NewRecurringOverride(
        rule_id=existing.rule_id,
        occurrence_date=existing.occurrence_date,
        state=state,
        amount_override=existing.amount_override,
        description_override=existing.description_override,
        date_override=existing.date_override,
    )


def has_kept_edit(row: RecurringOverride) -> bool:
    """Whether a skipped row still carries an override edit that undo must restore."""
    return (
        row.amount_override is not None
        or row.description_override is not None
        or row.date_override is not None
    )


def ensure_skippable(
    conn: sqlite3.Connection, user_id: int, rule: RecurringRule, d: dt.date
) -> bool:
    """422 for a non-occurrence or promoted date; else whether ``d`` is already skipped.

    The rule's own ``next_due`` always counts, even off-cadence (legacy or edited rules).
    """
    if d != rule.next_due and not generate_occurrences(rule, d, d):
        raise ValidationError(f"{d.isoformat()} is not an occurrence")
    if cycle_slot(rule, d) in promoted_slot_txns(conn, user_id, rule, d, d + dt.timedelta(days=1)):
        raise ValidationError(f"{d.isoformat()} is already promoted")
    return is_skipped(conn, user_id, rule.id, d)


def load_active_rule(conn: sqlite3.Connection, user_id: int, rule_id: int) -> RecurringRule:
    """Load a live, active rule or raise the matching not-found / inactive error."""
    rule = recurring_repo.find_rule(conn, user_id, rule_id)
    if rule is None:
        raise RecurringNotFoundError(rule_id)
    if not rule.active:
        raise InactiveRecurringError(rule_id)
    return rule


def require_due(rule: RecurringRule, expected_due: dt.date) -> dt.date:
    """``rule.next_due`` when it equals ``expected_due``, else ``StaleOccurrenceError``."""
    if rule.next_due != expected_due:
        raise StaleOccurrenceError(
            f"{expected_due} is already handled; next occurrence is {rule.next_due}"
        )
    return rule.next_due
