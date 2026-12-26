"""Unit: the range Upcoming opens on after a planned entry is saved (#773)."""

from __future__ import annotations

from datetime import date

from budget_planner.domain.periods import UpcomingRange
from budget_planner.services.upcoming_range import containing

NOV = UpcomingRange("period", date(2026, 11, 1), date(2026, 12, 1))
DEC = UpcomingRange("period", date(2026, 12, 1), date(2027, 1, 1))


def test_keeps_the_shown_range_when_it_holds_the_date() -> None:
    assert containing(NOV, date(2026, 11, 30), DEC) is NOV
    assert containing(NOV, date(2026, 11, 1), DEC) is NOV


def test_moves_to_the_holding_period_when_the_date_is_outside() -> None:
    assert containing(NOV, date(2026, 12, 1), DEC) is DEC  # end is exclusive
    assert containing(DEC, date(2026, 11, 30), NOV) is NOV
