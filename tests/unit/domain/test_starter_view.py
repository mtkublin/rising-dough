"""starter_view: exact health and state values (requirements S1.1-S1.3, ADR-0128)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from budget_planner.domain import starter_tuning as t
from budget_planner.domain.starter import (
    FeedEvent,
    FeedKind,
    StarterState,
    StateSignals,
    starter_view,
)

TODAY = date(2027, 1, 20)
NONE = StateSignals(accounts_in_sync=False, nothing_overdue=False)
BOTH = StateSignals(accounts_in_sync=True, nothing_overdue=True)


def checkin(days_ago: int) -> FeedEvent:
    return FeedEvent(
        FeedKind.CHECKIN, TODAY - timedelta(days=days_ago), t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS
    )


def big(kind: FeedKind, points: int, days_ago: int = 0, window: int = 100000) -> FeedEvent:
    """A near-flat event: its fade over one day is below 0.5 point."""
    return FeedEvent(kind, TODAY - timedelta(days=days_ago), points, window)


def test_tuning_values_match_requirements() -> None:
    assert (t.SAVING_WEEK_POINTS, t.SAVING_WEEK_WINDOW_DAYS) == (10, 14)
    assert (t.CHECKIN_POINTS, t.CHECKIN_WINDOW_DAYS) == (5, 7)
    assert (t.RECONCILE_POINTS, t.RECONCILE_WINDOW_DAYS, t.RECONCILE_WEEKLY_CAP) == (8, 30, 1)
    assert (t.ACCOUNTS_IN_SYNC_POINTS, t.NOTHING_OVERDUE_POINTS) == (8, 8)
    assert (t.BUDGET_POINTS, t.BUDGET_WINDOW_DAYS) == (15, 30)
    assert (t.NETWORTH_POINTS, t.NETWORTH_WINDOW_DAYS) == (12, 30)
    assert (t.SETUP_POINTS, t.SETUP_WINDOW_DAYS) == (10, 14)
    assert (t.ACHIEVEMENT_POINTS, t.ACHIEVEMENT_WINDOW_DAYS) == (30, 30)
    assert (t.GOAL_FIRST_POINTS, t.GOAL_LATER_POINTS, t.GOAL_WINDOW_DAYS) == (40, 20, 30)
    assert (t.WELCOME_POINTS, t.WELCOME_WINDOW_DAYS) == (10, 7)
    assert t.COVERAGE_SHARE_PERCENT == 50
    assert (t.BUBBLY_THRESHOLD, t.RISING_THRESHOLD, t.OVERFLOWING_THRESHOLD) == (25, 58, 89)
    assert (t.HYSTERESIS, t.DORMANT_AFTER_DAYS) == (11, 14)
    assert (t.COMEBACK_MULTIPLIER, t.COMEBACK_GAP_DAYS, t.COMEBACK_WINDOW_DAYS) == (1.75, 7, 7)
    assert t.NOTHING_TO_LOG_WINDOW_DAYS == 14


def test_one_checkin_today_is_health_5() -> None:
    view = starter_view([checkin(0)], NONE, TODAY)
    assert view.health == 5
    assert view.state is StarterState.SLEEPY
    assert view.recent_feeds == (checkin(0),)


def test_checkin_three_days_ago_fades_to_3() -> None:
    # 5 * (7 - 3) / 7 = 2.857, rounded half up
    view = starter_view([checkin(3)], NONE, TODAY)
    assert view.health == 3


def test_checkin_past_window_is_gone() -> None:
    view = starter_view([checkin(7)], NONE, TODAY)
    assert view.health == 0
    assert view.recent_feeds == ()


def test_state_signals_add_constants() -> None:
    assert starter_view([checkin(0)], BOTH, TODAY).health == 21
    assert starter_view([checkin(0)], StateSignals(True, False), TODAY).health == 13


def test_fifteen_days_without_events_is_dormant() -> None:
    view = starter_view([checkin(15)], BOTH, TODAY)
    assert view.state is StarterState.DORMANT
    assert view.health == 16


def test_signals_alone_stay_dormant() -> None:
    assert starter_view([], BOTH, TODAY).state is StarterState.DORMANT


def test_any_event_ends_dormancy() -> None:
    # the check-in itself has faded; it only keeps the starter awake, signals alone are 16
    view = starter_view([checkin(13)], BOTH, TODAY)
    assert (view.health, view.state) == (16, StarterState.SLEEPY)


def test_health_is_capped_at_100() -> None:
    view = starter_view([big(FeedKind.ACHIEVEMENT, 200)], BOTH, TODAY)
    assert view.health == 100


def test_health_90_without_goal_feed_is_rising() -> None:
    view = starter_view([big(FeedKind.ACHIEVEMENT, 90)], NONE, TODAY)
    assert view.health == 90
    assert view.state is StarterState.RISING


@pytest.mark.parametrize("kind", [FeedKind.SAVING_WEEK, FeedKind.GOAL_REACHED])
def test_health_90_with_goal_feed_is_overflowing(kind: FeedKind) -> None:
    view = starter_view([big(kind, 90)], NONE, TODAY)
    assert view.health == 90
    assert view.state is StarterState.OVERFLOWING


def test_thresholds() -> None:
    def state(points: int) -> StarterState:
        return starter_view([big(FeedKind.ACHIEVEMENT, points)], NONE, TODAY).state

    assert state(24) is StarterState.SLEEPY
    assert state(25) is StarterState.BUBBLY
    assert state(57) is StarterState.BUBBLY
    assert state(58) is StarterState.RISING
    assert state(88) is StarterState.RISING


def test_overflowing_threshold_with_goal_feed() -> None:
    def state(points: int) -> StarterState:
        return starter_view([big(FeedKind.SAVING_WEEK, points)], NONE, TODAY).state

    assert state(88) is StarterState.RISING
    assert state(89) is StarterState.OVERFLOWING


def _drop_from_rising(main_points: int) -> StarterState:
    # yesterday: main + 10 = rising; today the one-day booster is gone and main is what is left
    events = [
        big(FeedKind.ACHIEVEMENT, main_points, days_ago=1),
        FeedEvent(FeedKind.SETUP, TODAY - timedelta(days=1), 10 + 58 - main_points, 1),
    ]
    view = starter_view(events, NONE, TODAY)
    assert view.health == main_points
    return view.state


def test_hysteresis_keeps_rising_at_50() -> None:
    assert _drop_from_rising(50) is StarterState.RISING


def test_hysteresis_keeps_rising_at_47() -> None:
    assert _drop_from_rising(47) is StarterState.RISING


def test_drop_from_rising_at_46_is_bubbly() -> None:
    assert _drop_from_rising(46) is StarterState.BUBBLY


def test_comeback_after_ten_day_gap_counts_one_and_three_quarters() -> None:
    # 5 * 1.75 = 8.75, rounded half up; the old check-in is long gone
    assert starter_view([checkin(10), checkin(0)], NONE, TODAY).health == 9


def test_gap_of_six_days_has_no_bonus() -> None:
    # 5 + 5 * (7 - 6) / 7 = 5.71
    assert starter_view([checkin(6), checkin(0)], NONE, TODAY).health == 6


def test_comeback_runs_seven_days_from_first_returning_event() -> None:
    returning = TODAY - timedelta(days=6)
    events = [checkin(16), checkin(6)]
    # the returning check-in is boosted: 5 * 1.75 = 8.75
    assert starter_view(events, NONE, returning).health == 9
    later = [checkin(16), checkin(6), checkin(0)]
    # return at TODAY-6; check-in today is within 7 days: boosted 8.75, return event faded:
    # 8.75 * 1/7 = 1.25 -> 10.0
    assert starter_view(later, NONE, TODAY).health == 10
    # an event dated 7 days after the return is no longer boosted
    # (check-in at return+3 is boosted: 8.75 * 3/7 = 3.75; today unboosted: 5 -> 8.75)
    after = [checkin(17), checkin(7), checkin(4), checkin(0)]
    assert starter_view(after, NONE, TODAY).health == 9


def test_welcome_is_ignored_for_gap_detection() -> None:
    welcome = FeedEvent(FeedKind.WELCOME, TODAY - timedelta(days=3), 10, 7)
    # check-in today boosted 8.75 + welcome unboosted 10 * 4/7 = 5.71 -> 14.46
    assert starter_view([checkin(20), welcome, checkin(0)], NONE, TODAY).health == 14


def test_reconcile_cap_one_per_iso_week() -> None:
    # 2027-01-20 is a Wednesday: Monday and Tuesday are the same ISO week
    monday = FeedEvent(FeedKind.RECONCILE, date(2027, 1, 18), 8, 30)
    tuesday = FeedEvent(FeedKind.RECONCILE, date(2027, 1, 19), 8, 30)
    view = starter_view([tuesday, monday], NONE, TODAY)
    assert view.health == 7  # Monday only: 8 * 28/30 = 7.47
    assert view.recent_feeds == (monday,)


def test_recent_feeds_newest_first() -> None:
    view = starter_view([checkin(3), checkin(0), checkin(1)], NONE, TODAY)
    assert [e.day for e in view.recent_feeds] == [
        TODAY,
        TODAY - timedelta(days=1),
        TODAY - timedelta(days=3),
    ]


def test_input_events_are_not_mutated() -> None:
    events = [checkin(3), checkin(0)]
    starter_view(events, NONE, TODAY)
    assert events == [checkin(3), checkin(0)]
