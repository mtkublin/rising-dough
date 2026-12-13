"""Pay-period resolution and the Plan month picker (ADR-0176, ADR-0138, ADR-0064).

The one answer to "which period is it": :func:`current_period`, the successive
:func:`pay_period_windows` for the forecast, the fiscal month label and the Plan
page month picker. Split out of ``services.budget`` (T-MT24) so the pay-period
boundary logic has its own module; behaviour is unchanged.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

from budget_planner.domain.periods import (
    MONTHS_IN_YEAR,
    PeriodWindow,
    clamp_day,
    following_windows,
    period_from_boundaries,
    shift_month,
    window_label_month,
)
from budget_planner.repositories import recurring as recurring_repo
from budget_planner.services import income as income_svc, preferences as preferences_svc

_MAX_WINDOW_DAYS = 31  # a pay period is about one month; sizes the anchor-expansion horizon


def current_period(conn: sqlite3.Connection, user_id: int, today: date) -> PeriodWindow:
    """Return the paycheck period ``[start, end)`` containing ``today`` (ADR-0176, F4.6a).

    The one answer to "which period is it" (Today hero, Plan budget, forecast, days to
    next income). Boundaries are every pending or overdue occurrence of the income-anchor
    category at its planned date (the full expansion; skipped occurrences are dropped there)
    plus landed anchor income (``min(planned, landed)`` for a promoted occurrence). No anchor
    category gives the calendar month.
    """
    return period_from_boundaries(income_svc.anchor_boundaries(conn, user_id, today), today)


def pay_period_windows(
    conn: sqlite3.Connection, user_id: int, today: date, count: int
) -> tuple[PeriodWindow, ...]:
    """Return ``count`` successive pay-period windows from :func:`current_period` (ADR-0176).

    The forecast rows (F5.5): ``[payday n, payday n+1)`` from the anchor expansion, one month
    steps after the last known payday, calendar months without an anchor category.
    """
    horizon = max(income_svc.DEFAULT_HORIZON_DAYS, _MAX_WINDOW_DAYS * (count + 1))
    boundaries = income_svc.anchor_boundaries(conn, user_id, today, horizon_days=horizon)
    first = period_from_boundaries(boundaries, today)
    return following_windows(first, boundaries, count)


def closed_pay_periods(
    conn: sqlite3.Connection, user_id: int, today: date, since: date, *, limit: int
) -> tuple[PeriodWindow, ...]:
    """Return the closed pay-period windows from the one containing ``since`` (ADR-0176).

    Same boundaries as :func:`current_period`; a window is closed once its exclusive ``end``
    is ``<= today`` (its last day is past), so the open period is never returned. At most
    ``limit`` windows; no anchor category gives calendar months.
    """
    boundaries = income_svc.anchor_boundaries(conn, user_id, today)
    window = period_from_boundaries(boundaries, since)
    out: list[PeriodWindow] = []
    while window.end <= today and len(out) < limit:
        out.append(window)
        window = following_windows(window, boundaries, 2)[1]
    return tuple(out)


def resolve_anchor(
    conn: sqlite3.Connection,
    user_id: int,
    today: date,
    budgeted_total: int,
    fallback_end: date,
) -> tuple[str | None, date]:
    """Return (anchor_name, next_income_date) for the daily-spend math.

    ``next_income_date`` is the exclusive end of :func:`current_period` (ADR-0176).
    Zero-budget months and a missing anchor fall back to ``fallback_end``, the first day of
    the next month (half-open window). An anchor with no upcoming occurrence keeps the
    resolver's end, one month after the last payday (F4.6a), the same end the forecast's
    first row has, but names no income.
    """
    if budgeted_total == 0:
        return None, fallback_end
    anchor = preferences_svc.resolve_income_anchor_category(conn, user_id)
    if anchor is None:
        return None, fallback_end
    if income_svc.next_anchor_date(conn, user_id, anchor.id, after=today) is None:
        return None, current_period(conn, user_id, today).end  # no "next income" to name
    return anchor.name, current_period(conn, user_id, today).end


def fiscal_month_for(conn: sqlite3.Connection, user_id: int, today: date) -> tuple[int, int]:
    """Return the ``(year, month)`` label of the cycle containing ``today``.

    ADR-0176: the cycle is :func:`current_period`, labelled by the calendar month
    holding most of its days (tie: later month; ADR-0138).
    """
    return window_label_month(current_period(conn, user_id, today))


def resolve_period_start(conn: sqlite3.Connection, user_id: int, today: date) -> date:
    """Public period-start resolution for ``today``: ``current_period(...).start``."""
    return current_period(conn, user_id, today).start


@dataclass(frozen=True, slots=True)
class PickerMonth:
    """The month selected on the Plan page plus its neighbours (ADR-0064)."""

    year: int
    month: int
    fiscal_year: int
    fiscal_month: int
    prev_year: int
    prev_month: int
    next_year: int
    next_month: int

    @property
    def is_fiscal(self) -> bool:
        """Return True when the selection is the current fiscal cycle."""
        return (self.year, self.month) == (self.fiscal_year, self.fiscal_month)


def _parse_picker_month(
    year_raw: str | None, month_raw: str | None, fallback: tuple[int, int]
) -> tuple[int, int]:
    if not year_raw and not month_raw:
        return fallback
    try:
        year = int(year_raw) if year_raw else fallback[0]
        month = int(month_raw) if month_raw else fallback[1]
    except ValueError:
        return fallback
    if not 1 <= month <= MONTHS_IN_YEAR or not date.min.year <= year <= date.max.year:
        return fallback
    return year, month


def resolve_picker_month(
    conn: sqlite3.Connection,
    user_id: int,
    today: date,
    *,
    year_raw: str | None = None,
    month_raw: str | None = None,
) -> PickerMonth:
    """Resolve the Plan page month: raw ``?year=&month=`` override, else the fiscal cycle."""
    fiscal = fiscal_month_for(conn, user_id, today)
    year, month = _parse_picker_month(year_raw, month_raw, fiscal)
    prev_year, prev_month = shift_month(year, month, -1)
    next_year, next_month = shift_month(year, month, 1)
    return PickerMonth(
        year=year,
        month=month,
        fiscal_year=fiscal[0],
        fiscal_month=fiscal[1],
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
    )


def anchor_day_for_picker(conn: sqlite3.Connection, user_id: int) -> int:
    """Return the day of month the anchor income recurs on (1 when no monthly rule)."""
    anchor = preferences_svc.resolve_income_anchor_category(conn, user_id)
    if anchor is None:
        return 1
    for rule in recurring_repo.list_rules(conn, user_id, active_only=True):
        if rule.category_id == anchor.id and rule.day_of_month:
            return max(1, rule.day_of_month)
    return 1


def picked_month_window(
    conn: sqlite3.Connection, user_id: int, picked: PickerMonth
) -> PeriodWindow:
    """Return ``[anchor_day(month), anchor_day(month + 1))`` for a picked non-current month.

    The day is clamped per month (never capped at 28); no anchor (day 1) gives the calendar
    month. The one owner of the displayed window (F4.6, F4.6a, ADR-0138).
    """
    day = anchor_day_for_picker(conn, user_id)
    return PeriodWindow(
        start=clamp_day(picked.year, picked.month, day),
        end=clamp_day(picked.next_year, picked.next_month, day),
    )


__all__ = [
    "PickerMonth",
    "anchor_day_for_picker",
    "closed_pay_periods",
    "current_period",
    "fiscal_month_for",
    "pay_period_windows",
    "picked_month_window",
    "resolve_anchor",
    "resolve_period_start",
    "resolve_picker_month",
]
