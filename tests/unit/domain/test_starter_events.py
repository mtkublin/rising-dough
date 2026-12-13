"""Starter event builders and healthy week (requirements S1.1, S1.3, S1.4, S1.5)."""

from __future__ import annotations

from datetime import date, timedelta

from budget_planner.domain.starter import FeedEvent, FeedKind
from budget_planner.domain.starter_events import (
    AllocationEntry,
    CategoryCap,
    ReconcileEntry,
    checkin_events,
    goal_reached_event,
    healthy_week,
    healthy_weeks,
    networth_growth_event,
    reconcile_events,
    saving_week_events,
    welcome_event,
    within_budget_event,
)

D = date(2026, 3, 18)  # Wednesday
START, END = date(2026, 3, 1), date(2026, 3, 30)  # 30 days


def _days(n: int) -> list[date]:
    return [START + timedelta(days=i) for i in range(n)]


def test_two_reconciles_one_iso_week_two_accounts_make_one_event() -> None:
    out = reconcile_events(
        [
            ReconcileEntry(date(2026, 3, 16), 0, 100000),
            ReconcileEntry(date(2026, 3, 18), 500, 100000),
        ]
    )
    assert [e.day for e in out] == [date(2026, 3, 16)]
    assert (out[0].points, out[0].window_days) == (8, 30)


def test_reconcile_accuracy_boundary_and_zero_delta() -> None:
    assert len(reconcile_events([ReconcileEntry(D, 1000, 100000)])) == 1  # exactly 1 %
    assert reconcile_events([ReconcileEntry(D, 1001, 100000)]) == ()


def test_nothing_to_log_14_days_after_last_entry_gives_no_event_13_gives_one() -> None:
    entry = date(2026, 3, 1)
    assert checkin_events([entry], [entry + timedelta(days=14)]) == checkin_events([entry], [])
    out = checkin_events([entry], [entry + timedelta(days=13)])
    assert [e.day for e in out] == [entry, entry + timedelta(days=13)]


def test_nothing_to_log_without_any_entry_gives_nothing() -> None:
    assert checkin_events([], [D]) == ()


def test_one_entry_or_twenty_on_one_day_give_the_same_events() -> None:
    assert checkin_events([D], []) == checkin_events([D] * 20, [D])
    assert checkin_events([D] * 20, []) == (FeedEvent(FeedKind.CHECKIN, D, 5, 7),)


def test_within_budget_baseline_zero_caps_at_spent_300() -> None:
    caps = [CategoryCap(final_minor=500, baseline_minor=0, spent_minor=300)]
    days = _days(15)
    assert within_budget_event(caps, 300, days, START, END) is not None
    assert within_budget_event(caps, 301, days, START, END) is None


def test_within_budget_raise_does_not_count_and_total_budget_must_be_positive() -> None:
    raised = [CategoryCap(final_minor=900, baseline_minor=500, spent_minor=0)]
    assert within_budget_event(raised, 500, _days(15), START, END) is not None
    assert within_budget_event(raised, 501, _days(15), START, END) is None
    assert within_budget_event([CategoryCap(0, None, 0)], 0, _days(30), START, END) is None


def test_within_budget_coverage_49_vs_50_percent() -> None:
    caps = [CategoryCap(final_minor=500, baseline_minor=None, spent_minor=100)]
    assert within_budget_event(caps, 100, _days(14), START, END) is None  # 14/30 = 46 %
    assert within_budget_event(caps, 100, _days(15), START, END) == FeedEvent(
        FeedKind.BUDGET, END, 15, 30
    )


def test_networth_growth_needs_growth_and_coverage_49_vs_50_percent() -> None:
    s, e = date(2026, 1, 1), date(2026, 4, 10)  # 100 days
    assert (e - s).days + 1 == 100
    days = [s + timedelta(days=i) for i in range(50)]
    assert networth_growth_event(100, 101, days[:49], s, e) is None
    assert networth_growth_event(100, 101, days, s, e) == FeedEvent(FeedKind.NETWORTH, e, 12, 30)
    assert networth_growth_event(100, 100, days, s, e) is None


def test_saving_week_net_positive_dated_at_last_allocation() -> None:
    out = saving_week_events(
        [
            AllocationEntry(date(2026, 3, 16), 5000),
            AllocationEntry(date(2026, 3, 19), -2000),
            AllocationEntry(date(2026, 3, 23), -10),
        ]
    )
    assert out == (FeedEvent(FeedKind.SAVING_WEEK, date(2026, 3, 19), 10, 14),)


def test_goal_reached_first_and_later_points() -> None:
    assert goal_reached_event(D, first=True).points == 40
    assert goal_reached_event(D, first=False).points == 20


def test_healthy_week_needs_three_distinct_kinds() -> None:
    two = [FeedEvent(FeedKind.CHECKIN, D, 5, 7), FeedEvent(FeedKind.CHECKIN, D, 5, 7)]
    three = [
        FeedEvent(FeedKind.CHECKIN, D, 5, 7),
        FeedEvent(FeedKind.RECONCILE, D, 8, 30),
        FeedEvent(FeedKind.SAVING_WEEK, D, 10, 14),
    ]
    assert not healthy_week(two)
    assert not healthy_week(three[:2])
    assert healthy_week(three)
    assert healthy_weeks([*three, welcome_event(date(2026, 3, 30))]) == {(2026, 12)}
