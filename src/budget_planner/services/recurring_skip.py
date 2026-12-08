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
from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.recurring_schedule import generate_occurrences
from budget_planner.repositories import (
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.services._promotion import ValidationError

_WINDOW = dt.timedelta(days=800)


class RecurringNotFoundError(LookupError):
    """Raised when the rule_id does not exist (or is soft-deleted)."""


class InactiveRecurringError(RuntimeError):
    """Raised when attempting to promote an inactive (deactivated) rule."""


class StaleOccurrenceError(ConflictError):
    """The occurrence a skip or promote acted on is not the rule's ``next_due`` (T-MT13)."""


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
        handled = {
            p.occurrence_date
            for p in transactions_repo.list_promoted_occurrences(conn, user_id, start, end)
            if p.rule_id == rule.id
        } | {
            o.occurrence_date
            for o in recurring_repo.list_overrides_in_window(conn, user_id, start, end)
            if o.rule_id == rule.id and o.state is OverrideState.SKIPPED
        }
        for occ in generate_occurrences(schedule, start, end - dt.timedelta(days=1)):
            if occ.occurrence_date not in handled:
                return occ.occurrence_date
        start = end
    return None


def is_skipped(conn: sqlite3.Connection, user_id: int, rule_id: int, d: dt.date) -> bool:
    """Whether ``d`` carries a kept ``skipped`` override."""
    overrides = recurring_repo.list_overrides_all(conn, user_id, rule_id)
    return any(o.occurrence_date == d and o.state is OverrideState.SKIPPED for o in overrides)


def ensure_skippable(
    conn: sqlite3.Connection, user_id: int, rule: RecurringRule, d: dt.date
) -> bool:
    """422 for a non-occurrence or promoted date; else whether ``d`` is already skipped.

    The rule's own ``next_due`` always counts, even off-cadence (legacy or edited rules).
    """
    if d != rule.next_due and not generate_occurrences(rule, d, d):
        raise ValidationError(f"{d.isoformat()} is not an occurrence")
    promoted = transactions_repo.list_promoted_occurrences(
        conn, user_id, d, d + dt.timedelta(days=1)
    )
    if any(p.rule_id == rule.id for p in promoted):
        raise ValidationError(f"{d.isoformat()} is already promoted")
    return is_skipped(conn, user_id, rule.id, d)
