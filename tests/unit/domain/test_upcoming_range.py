"""Upcoming range model: period, periods, custom and all (F3.12a, ADR-0176). Half-open ends."""

from __future__ import annotations

import datetime as dt

import pytest

from budget_planner.domain.periods import (
    UpcomingRange,
    all_range,
    current_range,
    custom_range,
    step,
)

D = dt.date


def test_anchor_on_the_7th_current_period_and_label() -> None:
    boundaries = [D(2026, 9, 7), D(2026, 10, 7), D(2026, 11, 7), D(2026, 12, 7)]
    rng = current_range(boundaries, D(2026, 10, 20))
    assert (rng.kind, rng.start, rng.end) == ("period", D(2026, 10, 7), D(2026, 11, 7))
    assert rng.label == "oct \u00b7 07 oct \u2013 06 nov"
    nxt = step(rng, 1, boundaries)
    assert (nxt.start, nxt.end) == (D(2026, 11, 7), D(2026, 12, 7))
    prev = step(rng, -1, boundaries)
    assert (prev.start, prev.end) == (D(2026, 9, 7), D(2026, 10, 7))


def test_anchor_on_the_31st_in_a_short_month() -> None:
    boundaries = [D(2027, 1, 31), D(2027, 2, 28), D(2027, 3, 31)]
    rng = current_range(boundaries, D(2027, 2, 10))
    assert (rng.start, rng.end) == (D(2027, 1, 31), D(2027, 2, 28))
    assert rng.label == "feb \u00b7 31 jan \u2013 27 feb"
    second = step(rng, 1, boundaries)
    assert (second.start, second.end) == (D(2027, 2, 28), D(2027, 3, 31))
    third = step(second, 1, boundaries)
    assert (third.start, third.end) == (D(2027, 3, 31), D(2027, 4, 30))


def test_no_anchor_is_calendar_months() -> None:
    rng = current_range([], D(2026, 11, 15))
    assert (rng.start, rng.end) == (D(2026, 11, 1), D(2026, 12, 1))
    assert rng.label == "nov \u00b7 01 nov \u2013 30 nov"
    assert step(rng, -1, []).start == D(2026, 10, 1)
    forward = step(rng, 2, [])
    assert (forward.start, forward.end) == (D(2027, 1, 1), D(2027, 2, 1))


def test_three_period_range_steps_by_three_periods() -> None:
    boundaries = [D(2026, m, 7) for m in range(7, 13)] + [D(2027, m, 7) for m in range(1, 5)]
    rng = current_range(boundaries, D(2026, 10, 20), count=3)
    assert (rng.kind, rng.start, rng.end) == ("periods", D(2026, 10, 7), D(2027, 1, 7))
    assert rng.label == "07 oct \u2013 06 jan"
    nxt = step(rng, 1, boundaries)
    assert (nxt.kind, nxt.start, nxt.end) == ("periods", D(2027, 1, 7), D(2027, 4, 7))
    prev = step(rng, -1, boundaries)
    assert (prev.start, prev.end) == (D(2026, 7, 7), D(2026, 10, 7))


def test_ten_day_custom_range_steps_by_its_length() -> None:
    rng = custom_range(D(2026, 10, 1), D(2026, 10, 11))
    assert rng.label == "01 oct \u2013 10 oct"
    forward = step(rng, 1, [])
    assert (forward.start, forward.end) == (D(2026, 10, 11), D(2026, 10, 21))
    back = step(rng, -1, [])
    assert (back.start, back.end) == (D(2026, 9, 21), D(2026, 10, 1))
    assert back.kind == "custom"


def test_all_range_bounds_and_no_stepping() -> None:
    rng = all_range(D(2026, 12, 8), 12)
    assert (rng.kind, rng.start, rng.end) == ("all", D(2026, 12, 8), D(2027, 12, 8))
    assert step(rng, 1, []) == rng
    assert all_range(D(2028, 2, 29), 12).end == D(2029, 2, 28)


def test_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError, match="end must be after start"):
        custom_range(D(2026, 10, 1), D(2026, 10, 1))
    with pytest.raises(ValueError, match="count"):
        current_range([], D(2026, 10, 1), count=0)
    assert isinstance(all_range(D(2026, 1, 1), 12), UpcomingRange)
