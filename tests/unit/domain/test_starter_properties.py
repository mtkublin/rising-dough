"""Starter properties over seeded random inputs (stdlib ``random``, fixed seeds; S1.1-S1.3, S1.9).

Health stays in 0-100; an event's contribution never grows with age; spending and extra entries on
a day never raise health; dormancy ignores the state signals.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from budget_planner.domain.starter import (
    FeedEvent,
    FeedKind,
    StarterState,
    StateSignals,
    starter_view,
)
from budget_planner.domain.starter_events import (
    CategoryCap,
    checkin_events,
    within_budget_event,
)

TODAY = date(2027, 6, 30)
SEEDS = range(25)
_WINDOWS = {
    FeedKind.SAVING_WEEK: (10, 14),
    FeedKind.CHECKIN: (5, 7),
    FeedKind.RECONCILE: (8, 30),
    FeedKind.BUDGET: (15, 30),
    FeedKind.NETWORTH: (12, 30),
    FeedKind.SETUP: (10, 14),
    FeedKind.ACHIEVEMENT: (30, 30),
    FeedKind.GOAL_REACHED: (40, 30),
    FeedKind.WELCOME: (10, 7),
}
_NO_SIGNALS = StateSignals(accounts_in_sync=False, nothing_overdue=False)
_ALL_SIGNALS = StateSignals(accounts_in_sync=True, nothing_overdue=True)


def _random_events(rng: random.Random, today: date, n: int) -> list[FeedEvent]:
    kinds = list(_WINDOWS)
    out = []
    for _ in range(n):
        kind = rng.choice(kinds)
        points, window = _WINDOWS[kind]
        out.append(FeedEvent(kind, today - timedelta(days=rng.randint(0, 60)), points, window))
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_health_is_always_between_0_and_100(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - seeded property test, not security
    events = _random_events(rng, TODAY, rng.randint(0, 120))
    for signals in (_NO_SIGNALS, _ALL_SIGNALS):
        view = starter_view(events, signals, TODAY)
        assert 0 <= view.health <= 100


@pytest.mark.parametrize("kind", list(_WINDOWS))
def test_an_events_contribution_never_increases_with_age(kind: FeedKind) -> None:
    points, window = _WINDOWS[kind]
    event = FeedEvent(kind, TODAY, points, window)
    healths = [
        starter_view([event], _NO_SIGNALS, TODAY + timedelta(days=age)).health
        for age in range(window + 5)
    ]
    assert healths[0] == points
    assert healths == sorted(healths, reverse=True)
    assert healths[window:] == [0] * 5


@pytest.mark.parametrize("seed", SEEDS)
def test_extra_entries_on_one_day_do_not_change_events_or_health(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - seeded property test, not security
    days = [TODAY - timedelta(days=rng.randint(0, 20)) for _ in range(rng.randint(1, 15))]
    many = days + [rng.choice(days) for _ in range(rng.randint(1, 40))]
    once = checkin_events(days, [])
    assert checkin_events(many, []) == once
    assert checkin_events(list(reversed(many)), []) == once
    assert starter_view(checkin_events(many, []), _ALL_SIGNALS, TODAY) == starter_view(
        once, _ALL_SIGNALS, TODAY
    )


@pytest.mark.parametrize("seed", SEEDS)
def test_spending_amount_never_changes_the_budget_event_or_health(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - seeded property test, not security
    start, end = date(2027, 5, 1), date(2027, 5, 31)
    checkins = [start + timedelta(days=i) for i in range(20)]
    caps = [CategoryCap(100_000, 100_000, 0)]
    baseline = within_budget_event(caps, 1, checkins, start, end)
    assert baseline == FeedEvent(FeedKind.BUDGET, end, 15, 30)
    spent = rng.randint(1, 100_000)  # anything within the cap earns the same event, no more
    assert within_budget_event(caps, spent, checkins, start, end) == baseline
    over = within_budget_event(caps, 100_000 + rng.randint(1, 100_000), checkins, start, end)
    assert over is None
    with_event = starter_view([baseline], _ALL_SIGNALS, TODAY).health
    without = starter_view([], _ALL_SIGNALS, TODAY).health
    assert with_event >= without


@pytest.mark.parametrize("seed", SEEDS)
def test_dormancy_ignores_state_signals(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - seeded property test, not security
    events = [
        FeedEvent(kind, TODAY - timedelta(days=rng.randint(14, 90)), *_WINDOWS[kind])
        for kind in rng.choices(list(_WINDOWS), k=rng.randint(0, 30))
    ]  # every event is 14+ days old: nothing recent
    states = {
        starter_view(events, signals, TODAY).state
        for signals in (
            _NO_SIGNALS,
            _ALL_SIGNALS,
            StateSignals(accounts_in_sync=True, nothing_overdue=False),
            StateSignals(accounts_in_sync=False, nothing_overdue=True),
        )
    }
    assert states == {StarterState.DORMANT}
