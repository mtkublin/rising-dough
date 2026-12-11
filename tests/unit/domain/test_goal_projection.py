"""Exact-value tests for domain.goal_projection (G1.7).

Rounding rule: ratios round half-even to the nearest minor unit via ``money.round_div``;
required pace uses day-based months (days left * 48 / 1461, min 1).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from budget_planner.domain.goal_projection import (
    NetWorthVerdict,
    ProjectionStatus,
    envelope_status,
    eta,
    net_worth_verdict,
    required_per_month,
    trailing_pace,
)
from budget_planner.domain.goals import GoalAllocation

TODAY = date(2026, 11, 18)
_TS = datetime(2026, 1, 1, tzinfo=UTC)


def _alloc(op_date: date, amount: int, *, deleted: bool = False) -> GoalAllocation:
    return GoalAllocation(
        id=1,
        user_id=1,
        goal_id=1,
        account_id=1,
        op_date=op_date,
        amount=amount,
        created_at=_TS,
        updated_at=_TS,
        deleted_at=_TS if deleted else None,
    )


def test_laptop_required_per_month_and_behind() -> None:
    deadline = date(2027, 2, 28)
    remaining = 600_000 - 120_000
    # 102 days left (12 Nov + 31 + 31 + 28): 480000 * 1461 / (48 * 102) = 143235.29 -> 143235
    assert required_per_month(remaining, TODAY, deadline) == 143_235
    # 30 days or fewer: min 1 month, whole remainder due; past deadline too
    assert required_per_month(480_000, TODAY, date(2026, 12, 18)) == 480_000
    assert required_per_month(480_000, TODAY, date(2026, 11, 1)) == 480_000
    # 31 days: 480000 * 1461 / (48 * 31) = 471290.32 -> 471290
    assert required_per_month(480_000, TODAY, date(2026, 12, 19)) == 471_290
    assert required_per_month(0, TODAY, deadline) == 0
    assert envelope_status(remaining, 40_000, TODAY, deadline) is ProjectionStatus.BEHIND


def test_on_track_when_pace_meets_required() -> None:
    assert envelope_status(480_000, 143_235, TODAY, date(2027, 2, 28)) is ProjectionStatus.ON_TRACK


def test_emergency_eta_aug_2027() -> None:
    remaining = 2_000_000 - 1_450_000
    result = eta(remaining, 61_000, TODAY)
    assert result == date(2027, 8, 18)
    assert envelope_status(remaining, 61_000, TODAY, None) is ProjectionStatus.ESTIMATE


def test_zero_pace_is_no_recent_saving() -> None:
    assert eta(550_000, 0, TODAY) is None
    assert envelope_status(550_000, 0, TODAY, None) is ProjectionStatus.NO_RECENT_SAVING
    assert (
        envelope_status(550_000, -5, TODAY, date(2027, 2, 28)) is ProjectionStatus.NO_RECENT_SAVING
    )


def test_past_deadline_is_behind_with_required_equal_remaining() -> None:
    past = date(2026, 10, 1)
    assert required_per_month(480_000, TODAY, past) == 480_000
    assert envelope_status(480_000, 900_000, TODAY, past) is ProjectionStatus.BEHIND


def test_reached_when_nothing_remaining() -> None:
    assert envelope_status(0, 0, TODAY, None) is ProjectionStatus.REACHED
    assert envelope_status(-100, 0, TODAY, date(2026, 1, 1)) is ProjectionStatus.REACHED
    assert required_per_month(0, TODAY, date(2027, 2, 28)) == 0
    assert eta(0, 0, TODAY) == TODAY


def test_trailing_pace_window_and_signs() -> None:
    rows = [
        _alloc(date(2026, 9, 1), 100_000),  # 78 days ago: inside
        _alloc(date(2026, 10, 1), -30_000),
        _alloc(date(2026, 11, 18), 20_000),  # today: inside
        _alloc(date(2026, 8, 19), 999_999),  # exactly 91 days ago: outside
        _alloc(date(2026, 8, 20), 50_000),  # exactly 90 days ago: outside (start exclusive)
        _alloc(date(2026, 11, 1), 777_777, deleted=True),
        _alloc(date(2026, 11, 19), 888_888),  # future: outside
    ]
    # net 90000 over 90 days -> 90000 * 30 / 90 = 30000 a month
    assert trailing_pace(rows, TODAY) == 30_000
    assert trailing_pace([], TODAY) == 0


def test_net_worth_verdict() -> None:
    # 2027-01-02 is 45 days after TODAY: 1_000_000 * 1461 / (48 * 45) = 676388.89 -> 676389
    assert net_worth_verdict(9_000_000, 10_000_000, TODAY, date(2027, 1, 2)) == NetWorthVerdict(
        ProjectionStatus.BEHIND, 676_389
    )
    assert net_worth_verdict(10_000_000, 10_000_000, TODAY, date(2027, 1, 2)) == NetWorthVerdict(
        ProjectionStatus.ON_TRACK, 0
    )
    # 30 days or fewer, or a past deadline: the whole gap is due
    assert net_worth_verdict(9_999_999, 10_000_000, TODAY, date(2026, 12, 18)) == NetWorthVerdict(
        ProjectionStatus.BEHIND, 1
    )
    assert net_worth_verdict(9_000_000, 10_000_000, TODAY, date(2026, 11, 1)) == NetWorthVerdict(
        ProjectionStatus.BEHIND, 1_000_000
    )
