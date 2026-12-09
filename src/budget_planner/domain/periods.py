"""Canonical budget period windows (ADR-0138, amends ADR-0041/0064/0085).

Pure: no clock, no I/O. A budget period is a half-open ``[start, end)`` window.
Without an income anchor the window is the calendar month, so ``end`` is the
first day of the next month (never the inclusive last day).
"""

from __future__ import annotations

import calendar
import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final, Literal

MONTHS_IN_YEAR = 12
_ONE_DAY = dt.timedelta(days=1)


@dataclass(frozen=True, slots=True)
class PeriodWindow:
    """Half-open period ``[start, end)``."""

    start: dt.date
    end: dt.date

    @property
    def last_day(self) -> dt.date:
        """Return the last day inside the window (``end - 1 day``)."""
        return self.end - _ONE_DAY

    @property
    def length_days(self) -> int:
        """Return the number of days in the window."""
        return (self.end - self.start).days


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    """Return ``(year, month)`` moved by ``delta`` months (negative = back)."""
    total = year * MONTHS_IN_YEAR + (month - 1) + delta
    return total // MONTHS_IN_YEAR, (total % MONTHS_IN_YEAR) + 1


def slot_index(anchor: dt.date, day: dt.date, step_months: int) -> int:
    """Index of the ``step_months``-month slot holding ``day`` (slot 0: ``anchor``'s)."""
    day_index = day.year * MONTHS_IN_YEAR + day.month
    months = day_index - (anchor.year * MONTHS_IN_YEAR + anchor.month)
    return months // step_months


def month_bounds(year: int, month: int) -> tuple[dt.date, dt.date]:
    """Return ``(first_day, last_day)`` of the calendar month, both inclusive."""
    return dt.date(year, month, 1), dt.date(year, month, calendar.monthrange(year, month)[1])


def next_month_start(year: int, month: int) -> dt.date:
    """Return the first day of the month after ``(year, month)`` (exclusive month end)."""
    return dt.date(*shift_month(year, month, 1), 1)


def clamp_day(year: int, month: int, day: int) -> dt.date:
    """Return ``date(year, month, day)`` with ``day`` clamped to the month length."""
    return dt.date(year, month, min(day, calendar.monthrange(year, month)[1]))


def fiscal_window(
    today: dt.date,
    *,
    period_start: dt.date | None = None,
    next_income: dt.date | None = None,
) -> PeriodWindow:
    """Return the period window containing ``today``.

    ``period_start`` defaults to the first of ``today``'s month and
    ``next_income`` (exclusive end) to the first of the next month.
    """
    start = period_start if period_start is not None else today.replace(day=1)
    end = next_income if next_income is not None else next_month_start(today.year, today.month)
    return PeriodWindow(start=start, end=end)


def _next_start(start: dt.date, ordered: list[dt.date]) -> dt.date:
    """Return the start of the period after the one beginning at ``start``."""
    return next(
        (b for b in ordered if b > start),
        clamp_day(*shift_month(start.year, start.month, 1), start.day),
    )


def period_from_boundaries(boundaries: Iterable[dt.date], today: dt.date) -> PeriodWindow:
    """Return the paycheck period containing ``today`` (ADR-0176 section 2).

    ``start`` is the latest boundary ``<= today``, else the first of ``today``'s month;
    ``end`` is the first boundary strictly after ``start``, else ``start`` plus one
    month (day clamped). No boundaries gives the calendar month.
    """
    ordered = sorted(set(boundaries))
    start = max((b for b in ordered if b <= today), default=today.replace(day=1))
    return PeriodWindow(start=start, end=_next_start(start, ordered))


def days_remaining(today: dt.date, end: dt.date) -> int:
    """Return days left in the period counting ``today``; floored at 1 (degenerate input guard)."""
    return max((end - today).days, 1)


def window_label_month(window: PeriodWindow) -> tuple[int, int]:
    """Return the ``(year, month)`` holding most of the window's days (tie: later month)."""
    counts: dict[tuple[int, int], int] = {}
    day = window.start
    while day < window.end:
        key = (day.year, day.month)
        counts[key] = counts.get(key, 0) + 1
        day += _ONE_DAY
    if not counts:
        return window.start.year, window.start.month
    return max(counts, key=lambda ym: (counts[ym], ym))


def following_windows(
    first: PeriodWindow, boundaries: Iterable[dt.date], count: int
) -> tuple[PeriodWindow, ...]:
    """Return ``count`` successive half-open windows beginning with ``first`` (ADR-0176).

    Each next window starts where the previous ends and ends at the first boundary
    strictly after its start, else one month later (day clamped). With no boundaries and a
    calendar-month ``first`` this yields consecutive calendar months, so each date falls in
    exactly one window.
    """
    ordered = sorted(set(boundaries))
    windows = [first]
    while len(windows) < count:
        start = windows[-1].end
        windows.append(PeriodWindow(start=start, end=_next_start(start, ordered)))
    return tuple(windows[: max(count, 0)])


# ---------------------------------------------------------------------------
# Upcoming range (F3.12a, ADR-0176): a half-open ``[start, end)`` window like PeriodWindow.
# ---------------------------------------------------------------------------
RangeKind = Literal["period", "periods", "custom", "all"]

MONTH_ABBR: Final[tuple[str, ...]] = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)


@dataclass(frozen=True, slots=True)
class UpcomingRange:
    """Range shown by Ledger > Upcoming; ``end`` is exclusive (as ``PeriodWindow``).

    ``count`` is the number of pay periods for kinds ``period`` (1) and ``periods`` (n).
    """

    kind: RangeKind
    start: dt.date
    end: dt.date
    count: int = 1

    @property
    def last_day(self) -> dt.date:
        """Return the last day inside the range (``end - 1 day``)."""
        return self.end - _ONE_DAY

    @property
    def label(self) -> str:
        """Return ``oct, 07 oct to 06 nov`` for one period, ``07 oct to 06 nov`` otherwise."""
        if self.kind == "all":
            return "all upcoming"
        span = f"{_day_month(self.start)} \u2013 {_day_month(self.last_day)}"
        if self.kind == "period":
            _, month = window_label_month(PeriodWindow(self.start, self.end))
            return f"{MONTH_ABBR[month - 1]} \u00b7 {span}"
        return span


def _day_month(day: dt.date) -> str:
    return f"{day.day:02d} {MONTH_ABBR[day.month - 1]}"


def _previous_start(start: dt.date, ordered: list[dt.date]) -> dt.date:
    """Return the start of the period before the one beginning at ``start``."""
    return max(
        (b for b in ordered if b < start),
        default=clamp_day(*shift_month(start.year, start.month, -1), start.day),
    )


def _shift_periods(start: dt.date, ordered: list[dt.date], count: int) -> dt.date:
    for _ in range(abs(count)):
        start = _next_start(start, ordered) if count > 0 else _previous_start(start, ordered)
    return start


def current_range(boundaries: Iterable[dt.date], today: dt.date, count: int = 1) -> UpcomingRange:
    """Return the range of ``count`` pay periods starting with the one containing ``today``."""
    if count < 1:
        raise ValueError("count must be >= 1")
    ordered = sorted(set(boundaries))
    first = period_from_boundaries(ordered, today)
    end = _shift_periods(first.start, ordered, count)
    return UpcomingRange("period" if count == 1 else "periods", first.start, end, count)


def custom_range(start: dt.date, end: dt.date) -> UpcomingRange:
    """Return a custom range ``[start, end)``; ``end`` must be after ``start``."""
    if end <= start:
        raise ValueError("end must be after start")
    return UpcomingRange("custom", start, end, 0)


def all_range(today: dt.date, horizon_months: int) -> UpcomingRange:
    """Return today to ``horizon_months`` ahead (day clamped), the cleared range."""
    end = clamp_day(*shift_month(today.year, today.month, horizon_months), today.day)
    return UpcomingRange("all", today, end, 0)


def step(current: UpcomingRange, n: int, boundaries: Iterable[dt.date]) -> UpcomingRange:
    """Move ``current`` by ``n`` steps (negative = back; ADR-0176, F3.12a).

    A period or periods range moves by ``n * count`` pay periods and keeps its count; a custom
    range moves by ``n`` times its own length in days; the all range does not move.
    """
    if current.kind == "all" or n == 0:
        return current
    if current.kind == "custom":
        shift = dt.timedelta(days=n * (current.end - current.start).days)
        return UpcomingRange("custom", current.start + shift, current.end + shift, 0)
    ordered = sorted(set(boundaries))
    start = _shift_periods(current.start, ordered, n * current.count)
    end = _shift_periods(start, ordered, current.count)
    return UpcomingRange(current.kind, start, end, current.count)
