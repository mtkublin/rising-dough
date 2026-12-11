"""Pure goal projection: required pace, trailing pace, ETA, status (requirements G1.7).

No clock, no I/O: ``today`` is an argument (ADR-0140). Amounts are minor units; ratios round
half-even via ``domain.money.round_div``. Month arithmetic is ``domain.periods`` only.
Required pace uses day-based months (days left / (365.25 / 12), min 1); ``months_left`` stays
the whole calendar-month count used to index the net-worth forecast series.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from typing import Final

from budget_planner.domain.goals import GoalAllocation
from budget_planner.domain.money import round_div
from budget_planner.domain.periods import clamp_day, shift_month, slot_index

DEFAULT_PACE_DAYS: Final = 90
_DAYS_PER_MONTH: Final = 30
# Day-based month = 365.25 / 12 days = 1461 / 48 days (exact integer ratio, no float).
_MONTH_DAYS_NUM: Final = 1461
_MONTH_DAYS_DEN: Final = 48


class ProjectionStatus(StrEnum):
    """Projection verdict for a goal."""

    ON_TRACK = "on_track"
    BEHIND = "behind"
    REACHED = "reached"
    NO_RECENT_SAVING = "no_recent_saving"
    ESTIMATE = "estimate"


@dataclass(frozen=True, slots=True)
class NetWorthVerdict:
    """Net-worth goal verdict: ``monthly_gap`` is the shortfall per month left (0 if met)."""

    status: ProjectionStatus
    monthly_gap: int


def months_left(today: date, deadline: date) -> int:
    """Whole calendar months from ``today``'s month to the deadline month; 0 if past or same."""
    return max(slot_index(today, deadline, 1), 0)


def required_per_month(remaining: int, today: date, deadline: date) -> int:
    """Amount to save per month to reach the deadline.

    Months left = ``days_left / (365.25 / 12)``, at least 1, so
    ``required = remaining * 1461 / (48 * days_left)`` rounded half-even
    (``round_div``). With 30 days or fewer left (or a past deadline) the whole remainder is
    due now. Non-positive ``remaining`` gives 0.
    """
    if remaining <= 0:
        return 0
    return _per_day_month(remaining, today, deadline)


def _per_day_month(amount: int, today: date, deadline: date) -> int:
    """``amount`` spread over the day-based months left (min 1), half-even."""
    days_left = (deadline - today).days
    if days_left * _MONTH_DAYS_DEN <= _MONTH_DAYS_NUM:
        return amount
    return round_div(amount * _MONTH_DAYS_NUM, _MONTH_DAYS_DEN * days_left)


def trailing_pace(
    allocations: Iterable[GoalAllocation], today: date, days: int = DEFAULT_PACE_DAYS
) -> int:
    """Net allocation per month over the ``days`` ending ``today`` (live rows, signed sum).

    Window is ``(today - days, today]``; monthly pace = net * 30 / days, rounded half-even.
    """
    start = today - timedelta(days=days)
    net = sum(a.amount for a in allocations if a.deleted_at is None and start < a.op_date <= today)
    return round_div(net * _DAYS_PER_MONTH, days)


def eta(remaining: int, pace: int, today: date) -> date | None:
    """Estimated month of reaching the goal (day clamped from ``today``); None when pace <= 0.

    Months needed = ``remaining / pace`` rounded half-even. Reached (remaining <= 0) is today.
    """
    if remaining <= 0:
        return today
    if pace <= 0:
        return None
    return clamp_day(*shift_month(today.year, today.month, round_div(remaining, pace)), today.day)


def envelope_status(
    remaining: int, pace: int, today: date, deadline: date | None
) -> ProjectionStatus:
    """Envelope verdict.

    reached when nothing remains; with a deadline: ``on_track`` if ``pace`` meets the
    required per month, else ``behind`` (past deadline is always ``behind``); without a
    deadline: ``no_recent_saving`` when pace <= 0, else ``estimate``.
    """
    if remaining <= 0:
        return ProjectionStatus.REACHED
    if deadline is None:
        return ProjectionStatus.ESTIMATE if pace > 0 else ProjectionStatus.NO_RECENT_SAVING
    if deadline < today:
        return ProjectionStatus.BEHIND
    if pace <= 0:
        return ProjectionStatus.NO_RECENT_SAVING
    if pace >= required_per_month(remaining, today, deadline):
        return ProjectionStatus.ON_TRACK
    return ProjectionStatus.BEHIND


def net_worth_verdict(projected: int, target: int, today: date, deadline: date) -> NetWorthVerdict:
    """Projected vs target at the deadline: status and monthly gap over day-based months."""
    if projected >= target:
        return NetWorthVerdict(ProjectionStatus.ON_TRACK, 0)
    return NetWorthVerdict(
        ProjectionStatus.BEHIND, _per_day_month(target - projected, today, deadline)
    )
