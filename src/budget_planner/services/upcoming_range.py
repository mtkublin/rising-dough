"""Range model for Ledger > Upcoming (F3.12a, ADR-0176): current period, stepping, horizon.

Boundaries come from the income anchor (``income.anchor_boundaries``); the pure window
arithmetic is ``domain.periods``. Without an anchor the periods are calendar months.
"""

from __future__ import annotations

import datetime as dt
import sqlite3

from budget_planner.domain.periods import (
    UpcomingRange,
    all_range,
    current_range,
    step,
)
from budget_planner.services import forecast as forecast_svc, income as income_svc

_STEP_PERIODS_HORIZON = 31  # days per pay period; sizes the boundary expansion
_MAX_FOLLOW_STEPS = 24  # how far a saved entry may sit from the current period


def forecast_horizon_months() -> int:
    """Return the Plan > Forecast default horizon in months (12)."""
    return forecast_svc.normalize_horizon(None, ())


def current(
    conn: sqlite3.Connection, user_id: int, today: dt.date, count: int = 1
) -> UpcomingRange:
    """Return the range opened by default: ``count`` pay periods from the one holding today."""
    horizon = max(income_svc.DEFAULT_HORIZON_DAYS, _STEP_PERIODS_HORIZON * (count + 1))
    boundaries = income_svc.anchor_boundaries(conn, user_id, today, horizon_days=horizon)
    return current_range(boundaries, today, count)


def holding(conn: sqlite3.Connection, user_id: int, today: dt.date, day: dt.date) -> UpcomingRange:
    """Return the single pay period that holds ``day`` (past or future), by the same boundaries."""
    horizon = max(
        income_svc.DEFAULT_HORIZON_DAYS, abs((day - today).days) + 2 * _STEP_PERIODS_HORIZON
    )
    boundaries = income_svc.anchor_boundaries(conn, user_id, today, horizon_days=horizon)
    return current_range(boundaries, day, 1)


def stepped(
    conn: sqlite3.Connection, user_id: int, today: dt.date, shown: UpcomingRange, n: int
) -> UpcomingRange:
    """Return ``shown`` moved by ``n`` steps (negative = back)."""
    boundaries = income_svc.anchor_boundaries(conn, user_id, today)
    return step(shown, n, boundaries)


def cleared(today: dt.date) -> UpcomingRange:
    """Return the cleared range: today to the 12-month forecast horizon."""
    return all_range(today, forecast_horizon_months())


def containing(shown: UpcomingRange, day: dt.date, held: UpcomingRange) -> UpcomingRange:
    """Return ``shown`` when it holds ``day``, else ``held`` (the period that holds ``day``).

    Pure: the range Upcoming opens on after a planned entry dated ``day`` is saved.
    """
    return shown if shown.start <= day < shown.end else held


def following(
    conn: sqlite3.Connection, user_id: int, today: dt.date, shown: UpcomingRange, day: dt.date
) -> UpcomingRange:
    """Return the range to open after saving an entry dated ``day`` while ``shown`` is open."""
    if shown.start <= day < shown.end:
        return shown
    return containing(shown, day, holding(conn, user_id, today, day))


def steps_from_current(
    conn: sqlite3.Connection, user_id: int, today: dt.date, target: UpcomingRange
) -> int | None:
    """Return the ``step`` count that reaches single-period ``target`` from the current period."""
    base = current(conn, user_id, today)
    order: list[int] = [0, *range(1, _MAX_FOLLOW_STEPS + 1), *range(-1, -_MAX_FOLLOW_STEPS - 1, -1)]
    for n in order:
        if (stepped(conn, user_id, today, base, n) if n else base).start == target.start:
            return n
    return None
