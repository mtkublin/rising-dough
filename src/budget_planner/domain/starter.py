"""Starter health and state, a pure function of feed events and signals (requirements S1.1-S1.3).

``starter_view(events, signals, today)`` has no clock and no I/O: ``today`` comes in. Health is
``min(100, sum of live event points + true state signals)``; each event fades linearly to 0 over
its window from its date. Health is rounded half up to a whole number, and the state is derived
from that rounded health (what the user sees decides the state). The state replays daily over
the trailing 30 days so hysteresis knows the previous state.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from itertools import pairwise

from budget_planner.domain import starter_tuning as t

REPLAY_DAYS = 30
"""Daily evaluations that replay the previous state (S1.2)."""


class FeedKind(StrEnum):
    SAVING_WEEK = "saving_week"
    CHECKIN = "checkin"
    RECONCILE = "reconcile"
    BUDGET = "budget"
    NETWORTH = "networth"
    SETUP = "setup"
    ACHIEVEMENT = "achievement"
    GOAL_REACHED = "goal_reached"
    WELCOME = "welcome"


class StarterState(StrEnum):
    DORMANT = "dormant"
    SLEEPY = "sleepy"
    BUBBLY = "bubbly"
    RISING = "rising"
    OVERFLOWING = "overflowing"


_ORDER = tuple(StarterState)


def _rank(state: StarterState) -> int:
    return _ORDER.index(state)


_LIVE_GOAL_KINDS = frozenset({FeedKind.SAVING_WEEK, FeedKind.GOAL_REACHED})


@dataclass(frozen=True)
class FeedEvent:
    kind: FeedKind
    day: date
    points: int
    window_days: int


@dataclass(frozen=True)
class StateSignals:
    accounts_in_sync: bool
    nothing_overdue: bool


@dataclass(frozen=True)
class StarterView:
    health: int
    state: StarterState
    recent_feeds: tuple[FeedEvent, ...]


def _live(event: FeedEvent, day: date) -> bool:
    return 0 <= (day - event.day).days < event.window_days


def _cap_reconciles(events: tuple[FeedEvent, ...]) -> tuple[FeedEvent, ...]:
    """At most RECONCILE_WEEKLY_CAP reconcile events per ISO week, earliest first."""
    seen: dict[tuple[int, int], int] = {}
    kept: list[FeedEvent] = []
    for event in sorted(events, key=lambda e: e.day):
        if event.kind is FeedKind.RECONCILE:
            iso = event.day.isocalendar()
            week = (iso.year, iso.week)
            seen[week] = seen.get(week, 0) + 1
            if seen[week] > t.RECONCILE_WEEKLY_CAP:
                continue
        kept.append(event)
    return tuple(kept)


def _comeback_starts(
    events: tuple[FeedEvent, ...], day: date, before: date | None = None
) -> tuple[date, ...]:
    """First returning event date after every gap of >= COMEBACK_GAP_DAYS; welcome is ignored.

    ``before`` is the last activity day older than the events passed in (S1.3: gap detection
    reads all recorded days, not only those still feeding); ``None`` when there is none.
    """
    days = sorted(
        {e.day for e in events if e.kind is not FeedKind.WELCOME and e.day <= day}
        | ({before} if before is not None else set())
    )
    return tuple(b for a, b in pairwise(days) if (b - a).days >= t.COMEBACK_GAP_DAYS)


def _points(
    events: tuple[FeedEvent, ...], signals: StateSignals, day: date, comebacks: tuple[date, ...]
) -> float:
    total = 0.0
    for e in events:
        if not _live(e, day):
            continue
        faded = e.points * (1 - (day - e.day).days / e.window_days)
        boosted = any(0 <= (e.day - r).days < t.COMEBACK_WINDOW_DAYS for r in comebacks)
        total += faded * (t.COMEBACK_MULTIPLIER if boosted else 1.0)
    if signals.accounts_in_sync:
        total += t.ACCOUNTS_IN_SYNC_POINTS
    if signals.nothing_overdue:
        total += t.NOTHING_OVERDUE_POINTS
    return total


def _round_half_up(value: float) -> int:
    return int(value + 0.5)


def _state_for(
    health: int, prev: StarterState | None, *, dormant: bool, goal_live: bool
) -> StarterState:
    if dormant:
        return StarterState.DORMANT
    bands = [
        (StarterState.OVERFLOWING, t.OVERFLOWING_THRESHOLD),
        (StarterState.RISING, t.RISING_THRESHOLD),
        (StarterState.BUBBLY, t.BUBBLY_THRESHOLD),
    ]
    if not goal_live:
        bands = bands[1:]
    raw = next((s for s, v in bands if health >= v), StarterState.SLEEPY)
    if prev is None or prev is StarterState.DORMANT or _rank(raw) >= _rank(prev):
        return raw
    return next(
        (s for s, v in bands if health >= v - t.HYSTERESIS and _rank(s) <= _rank(prev)),
        StarterState.SLEEPY,
    )


def starter_view(
    events: tuple[FeedEvent, ...] | list[FeedEvent],
    signals: StateSignals,
    today: date,
    last_activity_before: date | None = None,
) -> StarterView:
    """Health, state (hysteresis replayed over the trailing 30 days) and the live feeds.

    ``last_activity_before``: the newest activity day older than every given event, so a return
    after a gap longer than the event window still counts as a comeback (S1.3).
    """
    capped = _cap_reconciles(tuple(events))
    prev: StarterState | None = None
    health = 0
    for back in range(REPLAY_DAYS - 1, -1, -1):
        day = today - timedelta(days=back)
        health = min(
            100,
            _round_half_up(
                _points(capped, signals, day, _comeback_starts(capped, day, last_activity_before))
            ),
        )
        dormant = not any(0 <= (day - e.day).days < t.DORMANT_AFTER_DAYS for e in capped)
        goal_live = any(e.kind in _LIVE_GOAL_KINDS and _live(e, day) for e in capped)
        prev = _state_for(health, prev, dormant=dormant, goal_live=goal_live)
    state = prev if prev is not None else StarterState.DORMANT
    recent = tuple(
        sorted((e for e in capped if _live(e, today)), key=lambda e: e.day, reverse=True)
    )
    return StarterView(health=health, state=state, recent_feeds=recent)
