"""Income-anchor lookup service (T-119, ADR-0038).

Composes planned one-off income + active recurring rules — without
depending on the virtual-recurring union that lived inside
``services.planned.list_planned`` prior to T-119. Overrides on
``rule.next_due`` are honoured via ``recurring_repo.list_overrides``.

Pure w.r.t. DB snapshot; caller injects ``after`` so the budget
service can keep deterministic tests (ADR-0007).
"""

from __future__ import annotations

import datetime as dt
import sqlite3

from budget_planner.domain.enums import Direction
from budget_planner.domain.transactions import TransactionFilter
from budget_planner.repositories import transactions as transactions_repo
from budget_planner.services import preferences as preferences_svc, recurring as recurring_svc
from budget_planner.services.recurring_formula import DATES_ONLY

DEFAULT_HORIZON_DAYS = 400


def anchor_occurrence_dates(
    conn: sqlite3.Connection,
    user_id: int,
    category_id: int,
    *,
    today: dt.date,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> tuple[dt.date, ...]:
    """Sorted effective dates of every unlanded ``category_id`` occurrence up to the horizon.

    The full expansion (ADR-0176 section 4): unpromoted planned rows plus every occurrence
    of every active rule from its ``next_due`` on, overrides applied, skipped and linked
    occurrences dropped. Overdue items (before ``today``) are included. This is the single
    place a skipped payday leaves the boundary list (ADR-0176, provisional skip rule).
    """
    if horizon_days < 1:
        raise ValueError("horizon_days must be >= 1")
    pending = recurring_svc.pending_occurrences(
        conn,
        user_id,
        fx=DATES_ONLY,
        start=None,
        end=today + dt.timedelta(days=horizon_days + 1),
        today=today,
        include_overdue=True,
        category_ids=(category_id,),
    )
    return tuple(sorted({p.due_date for p in pending}))


def landed_boundary_dates(
    conn: sqlite3.Connection, user_id: int, category_id: int
) -> tuple[dt.date, ...]:
    """Sorted period-boundary dates of the landed income in ``category_id`` (ADR-0176 section 1).

    A promoted rule occurrence is ``min(planned date, landed date)`` (early salary starts
    when it lands, late salary keeps its planned date); any other landed income is its
    own operation date.
    """
    rows = transactions_repo.list_filtered(
        conn,
        user_id,
        TransactionFilter(
            live_accounts_only=True, category_ids=(category_id,), directions=(Direction.INCOME,)
        ),
    )
    return tuple(
        sorted(
            {
                min(row.operation_date, row.promoted_from_recurring_date)
                if row.promoted_from_recurring_date is not None
                else row.operation_date
                for row in rows
            }
        )
    )


def anchor_boundaries(
    conn: sqlite3.Connection,
    user_id: int,
    today: dt.date,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> tuple[dt.date, ...]:
    """Landed + expanded income-anchor dates; empty without an anchor category."""
    anchor = preferences_svc.resolve_income_anchor_category(conn, user_id)
    if anchor is None:
        return ()
    return (
        *landed_boundary_dates(conn, user_id, anchor.id),
        *anchor_occurrence_dates(conn, user_id, anchor.id, today=today, horizon_days=horizon_days),
    )


def next_anchor_date(
    conn: sqlite3.Connection,
    user_id: int,
    category_id: int,
    after: dt.date,
    *,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> dt.date | None:
    """Earliest anchor occurrence strictly after ``after`` within ``horizon_days``.

    Built on :func:`anchor_occurrence_dates`, so a pending occurrence on ``after`` never
    hides the following one and another rule's far ``next_due`` cannot win. ``None`` when
    nothing matches inside the horizon.
    """
    dates = anchor_occurrence_dates(
        conn, user_id, category_id, today=after, horizon_days=horizon_days
    )
    return next((d for d in dates if d > after), None)


__all__ = [
    "anchor_boundaries",
    "anchor_occurrence_dates",
    "landed_boundary_dates",
    "next_anchor_date",
]
