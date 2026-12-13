"""Starter feed-event builders and the healthy-week rule (requirements S1.1, S1.3, S1.4, S1.5).

Pure: plain dates and minor-unit ints in, ``FeedEvent`` out; no clock, no I/O. Amounts only gate
an event (net > 0, within 1 %, <= caps); no event carries or scales with an amount, and nothing
counts spending or transactions beyond one check-in per day. Weights come from ``starter_tuning``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from budget_planner.domain import starter_tuning as t
from budget_planner.domain.starter import FeedEvent, FeedKind

HEALTHY_WEEK_MIN_KINDS = 3
"""S1.5: a week is healthy with events of at least this many distinct kinds."""

_PERCENT_BASE = 100
_ACCURATE_RECONCILE_PERCENT = 1
"""S1.1: a reconcile is accurate when its delta is within 1 % of the true balance."""


@dataclass(frozen=True)
class AllocationEntry:
    """One goal allocation: its date and signed amount in base minor units at today's FX."""

    day: date
    base_minor: int


@dataclass(frozen=True)
class ReconcileEntry:
    """A reconcile: its date, the signed delta and the true (typed) balance, minor units."""

    day: date
    delta_minor: int
    true_balance_minor: int


@dataclass(frozen=True)
class CategoryCap:
    """One category's final budget, write-once baseline (None = no row) and spent, base minor."""

    final_minor: int
    baseline_minor: int | None
    spent_minor: int


def _week(day: date) -> tuple[int, int]:
    iso = day.isocalendar()
    return (iso.year, iso.week)


def saving_week_events(allocations: Iterable[AllocationEntry]) -> tuple[FeedEvent, ...]:
    """One event per ISO week whose net allocation sum is > 0, dated at the last allocation."""
    weeks: dict[tuple[int, int], list[AllocationEntry]] = {}
    for a in allocations:
        weeks.setdefault(_week(a.day), []).append(a)
    return tuple(
        FeedEvent(
            FeedKind.SAVING_WEEK,
            max(a.day for a in rows),
            t.SAVING_WEEK_POINTS,
            t.SAVING_WEEK_WINDOW_DAYS,
        )
        for _, rows in sorted(weeks.items())
        if sum(a.base_minor for a in rows) > 0
    )


def checkin_events(
    entry_days: Iterable[date], nothing_to_log_days: Iterable[date]
) -> tuple[FeedEvent, ...]:
    """One check-in per day: a real entry day, or nothing-to-log with a real entry in [D-13, D]."""
    real = frozenset(entry_days)
    window = t.NOTHING_TO_LOG_WINDOW_DAYS
    valid_empty = {
        d
        for d in nothing_to_log_days
        if any((d - timedelta(days=k)) in real for k in range(window))
    }
    return tuple(
        FeedEvent(FeedKind.CHECKIN, d, t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS)
        for d in sorted(real | valid_empty)
    )


def reconcile_events(reconciles: Iterable[ReconcileEntry]) -> tuple[FeedEvent, ...]:
    """Accurate reconciles (zero delta counts), at most one per ISO week across accounts.

    The view applies the same weekly cap; capping here too keeps the two idempotent.
    """
    seen: set[tuple[int, int]] = set()
    out: list[FeedEvent] = []
    for r in sorted(reconciles, key=lambda r: r.day):
        accurate = (
            abs(r.delta_minor) * _PERCENT_BASE
            <= abs(r.true_balance_minor) * _ACCURATE_RECONCILE_PERCENT
        )
        if not accurate or _week(r.day) in seen:
            continue
        seen.add(_week(r.day))
        out.append(
            FeedEvent(FeedKind.RECONCILE, r.day, t.RECONCILE_POINTS, t.RECONCILE_WINDOW_DAYS)
        )
    return tuple(out)


def checkin_coverage_ok(checkin_days: Iterable[date], start: date, end: date) -> bool:
    """Check-in days on >= COVERAGE_SHARE_PERCENT of the period's days (both ends inclusive)."""
    period_days = (end - start).days + 1
    covered = len({d for d in checkin_days if start <= d <= end})
    return covered * _PERCENT_BASE >= period_days * t.COVERAGE_SHARE_PERCENT


def _cap(c: CategoryCap) -> int:
    if c.baseline_minor is None:
        return c.final_minor
    if c.baseline_minor > 0:
        return min(c.baseline_minor, c.final_minor)
    return min(c.final_minor, c.spent_minor)


def within_budget_event(
    caps: Sequence[CategoryCap],
    total_expenses_minor: int,
    checkin_days: Iterable[date],
    start: date,
    end: date,
) -> FeedEvent | None:
    """Closed period within budget (S1.4), dated at the period end.

    Cap per category: no baseline = final, baseline > 0 = min(baseline, final), baseline 0 =
    min(final, spent). Met when total expenses (all categories) <= sum of caps, the total budget
    is > 0 and check-ins cover the period.
    """
    if sum(c.final_minor for c in caps) <= 0 or not checkin_coverage_ok(checkin_days, start, end):
        return None
    if total_expenses_minor > sum(_cap(c) for c in caps):
        return None
    return FeedEvent(FeedKind.BUDGET, end, t.BUDGET_POINTS, t.BUDGET_WINDOW_DAYS)


def networth_growth_event(
    start_minor: int, end_minor: int, checkin_days: Iterable[date], start: date, end: date
) -> FeedEvent | None:
    """Closed period with net worth up; both ends valued at period-end FX by the caller."""
    if end_minor <= start_minor or not checkin_coverage_ok(checkin_days, start, end):
        return None
    return FeedEvent(FeedKind.NETWORTH, end, t.NETWORTH_POINTS, t.NETWORTH_WINDOW_DAYS)


def setup_milestone_event(day: date) -> FeedEvent:
    return FeedEvent(FeedKind.SETUP, day, t.SETUP_POINTS, t.SETUP_WINDOW_DAYS)


def achievement_milestone_event(day: date) -> FeedEvent:
    return FeedEvent(FeedKind.ACHIEVEMENT, day, t.ACHIEVEMENT_POINTS, t.ACHIEVEMENT_WINDOW_DAYS)


def goal_reached_event(day: date, *, first: bool) -> FeedEvent:
    points = t.GOAL_FIRST_POINTS if first else t.GOAL_LATER_POINTS
    return FeedEvent(FeedKind.GOAL_REACHED, day, points, t.GOAL_WINDOW_DAYS)


def welcome_event(day: date) -> FeedEvent:
    return FeedEvent(FeedKind.WELCOME, day, t.WELCOME_POINTS, t.WELCOME_WINDOW_DAYS)


def healthy_week(events: Iterable[FeedEvent]) -> bool:
    """True when the given week's events hold >= 3 distinct kinds (S1.5); history only."""
    return len({e.kind for e in events}) >= HEALTHY_WEEK_MIN_KINDS


def healthy_weeks(events: Iterable[FeedEvent]) -> frozenset[tuple[int, int]]:
    """ISO (year, week) pairs that are healthy, from the full event history."""
    by_week: dict[tuple[int, int], list[FeedEvent]] = {}
    for e in events:
        by_week.setdefault(_week(e.day), []).append(e)
    return frozenset(w for w, evs in by_week.items() if healthy_week(evs))
