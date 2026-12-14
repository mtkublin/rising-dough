"""Starter service: milestone sync and the launch of the starter (requirements S1.5, S1.6).

``sync_milestones`` runs at render and is idempotent: a milestone whose condition holds in the
current data and is not yet persisted is written once, never revoked. On a user's first compute
(no ``starter_state`` row) every already-satisfied milestone unlocks retroactively (``retro``,
original dates, 0 points), the state row is created with ``launched_at`` and ``welcomed_at``
(the one welcome feed, S1.6). "First period within budget" runs over closed fiscal (pay)
periods from ``pay_periods.closed_pay_periods``.

``view`` assembles health, state and the recent feeds from stored data (S1.1, S1.2, S1.8, S1.9):
at most the last ``VIEW_LOOKBACK_DAYS`` days of events plus the closed periods that reach into
that window, whether or not the starter is shown.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from budget_planner.clock import HasDisplayTimezone
from budget_planner.domain import starter_events as events, starter_tuning as t
from budget_planner.domain.accounts import Account
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.periods import PeriodWindow
from budget_planner.domain.starter import (
    FeedEvent,
    FeedKind,
    StarterState,
    StarterView,
    StateSignals,
    starter_view,
)
from budget_planner.domain.starter_types import Milestone, StarterStateRow
from budget_planner.repositories import (
    accounts as accounts_repo,
    goals as goals_repo,
    starter as starter_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import (
    account_reconcile,
    accounts as accounts_svc,
    balance as balance_svc,
    budget as budget_svc,
    fortune as fortune_svc,
    fx as fx_svc,
    pay_periods,
    preferences as preferences_svc,
    recurring as recurring_svc,
    starter_budget,
)
from budget_planner.services.recurring_formula import DATES_ONLY

HEALTHY_WEEK_RUN = 4
"""S1.5: consecutive healthy ISO weeks that unlock ``four_healthy_weeks``."""

_MAX_BUDGET_PERIODS = 36
_ALL_TIME = date(2000, 1, 1)
_WEEK_DAYS = 7

VIEW_LOOKBACK_DAYS = 45
"""S1.2: the view reads at most this many days of events (the longest fade is 30)."""
_VIEW_MAX_PERIODS = 6
_IN_SYNC_DAYS = 30
_OVERDUE_GRACE_DAYS = 3
_ACHIEVEMENTS = frozenset(
    {
        Milestone.FIRST_PERIOD_WITHIN_BUDGET,
        Milestone.FIRST_NO_SPEND_CHECKIN,
        Milestone.FOUR_HEALTHY_WEEKS,
    }
)
_PERIOD_KINDS = frozenset({FeedKind.BUDGET, FeedKind.NETWORTH})
_SETUP = frozenset(Milestone) - _ACHIEVEMENTS - {Milestone.FIRST_GOAL_REACHED}


@dataclass(frozen=True, slots=True)
class _Ctx:
    """The read context shared by the history steps."""

    conn: sqlite3.Connection
    user_id: int
    today: date
    base_currency: str
    display_timezone: str


@dataclass(frozen=True, slots=True)
class SyncResult:
    """Milestones written by one sync (empty on a repeat call) and whether it was the launch."""

    unlocked: tuple[Milestone, ...]
    launched: bool


def _local_day(instant: datetime, tz: str) -> date:
    return instant.astimezone(ZoneInfo(tz)).date()


def _midnight_utc(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=UTC)


def _allocation_events(
    conn: sqlite3.Connection,
    user_id: int,
    today: date,
    base_currency: str,
    since: date | None = None,
) -> tuple[FeedEvent, ...]:
    """Saving-week events; allocations valued at today's FX, rows without a rate skipped."""
    converter = fx_svc.converter_for(conn, fx_svc.BaseCurrency(base_currency), today)
    entries = [
        events.AllocationEntry(day, converter.to_base(amount, ccy))
        for day, ccy, amount in starter_repo.list_allocation_rows(conn, user_id, since)
        if converter.has_rate(ccy)
    ]
    return events.saving_week_events(entries)


def _budget_events(
    ctx: _Ctx, first_budget: datetime, covered: frozenset[date]
) -> tuple[FeedEvent, ...]:
    """Within-budget events for the closed fiscal periods since the first budget (S1.4).

    Periods are the pay periods of ``pay_periods`` (the owner of "which period is it"); the
    baseline and budget key of a period is its fiscal month label, the same ``(year, month)``
    the budget writes use.
    """
    to_base = budget_svc.txn_base_amounts(
        ctx.conn,
        ctx.user_id,
        today=ctx.today,
        base_currency=ctx.base_currency,
        skip_unconvertible=True,
    )
    since = _local_day(first_budget, ctx.display_timezone)
    windows = pay_periods.closed_pay_periods(
        ctx.conn, ctx.user_id, ctx.today, since, limit=_MAX_BUDGET_PERIODS
    )
    data = starter_budget.budget_data(ctx.conn, ctx.user_id, ctx.display_timezone)
    spent = starter_budget.spent_by_window(ctx.conn, ctx.user_id, windows, to_base)
    found = (
        starter_budget.window_budget_event(data, w, sp, covered)
        for w, sp in zip(windows, spent, strict=True)
    )
    return tuple(e for e in found if e is not None)


def four_healthy_weeks_end(history: Iterable[FeedEvent]) -> date | None:
    """Date of the last event in the 4th week of the first run of 4 consecutive healthy weeks."""
    history = tuple(history)
    weeks = sorted(events.healthy_weeks(history))
    mondays = [date.fromisocalendar(y, w, 1) for y, w in weeks]
    run = 1
    for i in range(1, len(mondays)):
        run = run + 1 if mondays[i] - mondays[i - 1] == timedelta(days=_WEEK_DAYS) else 1
        if run >= HEALTHY_WEEK_RUN:
            year, week = weeks[i]
            return max(e.day for e in history if e.day.isocalendar()[:2] == (year, week))
    return None


def _history_found(ctx: _Ctx, found: Mapping[Milestone, datetime]) -> dict[Milestone, datetime]:
    """The two history-derived milestones (first period within budget, four healthy weeks)."""
    entry_days = starter_repo.list_ledger_days(ctx.conn, ctx.user_id)
    checkin_days = frozenset(
        c.day for c in starter_repo.list_checkins(ctx.conn, ctx.user_id, _ALL_TIME)
    )
    budget_events: tuple[FeedEvent, ...] = ()
    if Milestone.FIRST_BUDGET in found:
        budget_events = _budget_events(
            ctx, found[Milestone.FIRST_BUDGET], entry_days | checkin_days
        )
    reconciles = events.reconcile_events(
        events.ReconcileEntry(day, delta, balance)
        for day, balance, delta in starter_repo.list_reconcile_rows(
            ctx.conn, ctx.user_id, account_reconcile.RECONCILE_SNAPSHOT_NOTE
        )
    )
    reached = found.get(Milestone.FIRST_GOAL_REACHED)
    goal_events = (
        (events.goal_reached_event(_local_day(reached, ctx.display_timezone), first=True),)
        if reached is not None
        else ()
    )
    history = (
        *_allocation_events(ctx.conn, ctx.user_id, ctx.today, ctx.base_currency),
        *events.checkin_events(entry_days, checkin_days),
        *reconciles,
        *budget_events,
        *goal_events,
    )
    healthy_end = four_healthy_weeks_end(history)
    return {
        **(
            {Milestone.FIRST_PERIOD_WITHIN_BUDGET: _midnight_utc(budget_events[0].day)}
            if budget_events
            else {}
        ),
        **(
            {Milestone.FOUR_HEALTHY_WEEKS: _midnight_utc(healthy_end)}
            if healthy_end is not None
            else {}
        ),
    }


def sync_milestones(
    conn: sqlite3.Connection,
    user_id: int,
    now: datetime,
    *,
    base_currency: str,
    display_timezone: str,
) -> SyncResult:
    """Write every satisfied, not yet persisted milestone once; never revokes (S1.5, S1.6).

    First compute for the user (no ``starter_state``): unlocks with ``retro`` at the original
    dates and creates the state row (``launched_at``, ``welcomed_at``). Later computes unlock
    at ``now``. ``now`` comes from the caller (single clock rule).
    """
    persisted = {row.milestone for row in starter_repo.list_milestones(conn, user_id)}
    state = starter_repo.get_state(conn, user_id)
    launch = state is None or state.launched_at is None
    found = starter_repo.get_first_source_dates(
        conn, user_id, account_reconcile.RECONCILE_SNAPSHOT_NOTE
    )
    ctx = _Ctx(conn, user_id, _local_day(now, display_timezone), base_currency, display_timezone)
    found = {**found, **_history_found(ctx, found)}
    unlocked: list[Milestone] = []
    with db_transaction(conn):
        for milestone in Milestone:
            if milestone in persisted or milestone not in found:
                continue
            at = found[milestone] if launch else now
            row = starter_repo.insert_milestone_once(conn, user_id, milestone, at, retro=launch)
            if row is not None:
                unlocked.append(milestone)
        if launch:
            starter_repo.upsert_state(conn, user_id, launched_at=now, welcomed_at=now)
    return SyncResult(unlocked=tuple(unlocked), launched=launch)


def welcome_feed(conn: sqlite3.Connection, user_id: int, display_timezone: str) -> FeedEvent | None:
    """The one welcome feed event (S1.6), dated at the launch day; ``None`` before launch."""
    state = starter_repo.get_state(conn, user_id)
    if state is None or state.welcomed_at is None:
        return None
    return events.welcome_event(_local_day(state.welcomed_at, display_timezone))


# -- the view (S1.1, S1.2, S1.8, S1.9) -------------------------------------------------------


class ViewSettings(fx_svc.HasBaseCurrency, HasDisplayTimezone, Protocol):
    """The slice of ``Settings`` the view needs."""


@dataclass(frozen=True, slots=True)
class FeedItem:
    """One row of the recent feeds: ``key`` names its copy-deck string (COPY-DECK, feeds)."""

    key: str
    day: date | None
    ongoing: bool


@dataclass(frozen=True, slots=True)
class StarterOverview:
    """What the starter surfaces render; computed whether or not the starter is shown (S1.9)."""

    health: int
    state: StarterState
    name: str
    feeds: tuple[FeedItem, ...]
    has_unseen_feed: bool


def _accounts_in_sync(ctx: _Ctx, accounts: Sequence[Account]) -> bool:
    """Every live non-liability account was checked within 30 days; false with none (S1.1)."""
    liability = {a.id: a.is_liability for a in accounts}
    checked = {
        r.account_id: r.last_checked_at
        for r in accounts_svc.last_checked(ctx.conn, ctx.user_id)
        if not liability[r.account_id]
    }
    return bool(checked) and all(
        when is not None
        and (ctx.today - _local_day(when, ctx.display_timezone)).days <= _IN_SYNC_DAYS
        for when in checked.values()
    )


def _nothing_overdue(ctx: _Ctx) -> bool:
    """No unpromoted planned row and no active rule occurrence older than today - 3 days."""
    cutoff = ctx.today - timedelta(days=_OVERDUE_GRACE_DAYS)
    pending = recurring_svc.pending_occurrences(
        ctx.conn,
        ctx.user_id,
        fx=DATES_ONLY,
        start=None,
        end=ctx.today,
        today=ctx.today,
        include_overdue=True,
    )
    return all(item.due_date >= cutoff for item in pending)


def _networth_event(
    ctx: _Ctx, window: PeriodWindow, covered: frozenset[date], accounts: Sequence[Account]
) -> FeedEvent | None:
    """Net worth up over a closed period, both ends at the period-end FX rates (S1.1)."""
    converter = fx_svc.converter_for(
        ctx.conn, fx_svc.BaseCurrency(ctx.base_currency), window.last_day
    )

    def net(as_of: date) -> int:
        balances = balance_svc.derive_balances(ctx.conn, ctx.user_id, accounts, as_of_date=as_of)
        return fortune_svc.compute_fortune(
            ctx.conn,
            ctx.user_id,
            converter,
            skip_unconvertible=True,
            loaded=(accounts, balances),
        ).net_base

    return events.networth_growth_event(
        net(window.start - timedelta(days=1)),
        net(window.last_day),
        covered,
        window.start,
        window.last_day,
    )


def _period_events(
    ctx: _Ctx, since: date, covered: frozenset[date], accounts: Sequence[Account]
) -> tuple[FeedEvent, ...]:
    """Within-budget and net-worth events of the closed periods that reach into the window."""
    windows = pay_periods.closed_pay_periods(
        ctx.conn, ctx.user_id, ctx.today, since, limit=_VIEW_MAX_PERIODS
    )
    if not windows:
        return ()
    if windows[0].start < since:  # coverage needs the whole period, not only the window
        covered = covered | starter_repo.list_ledger_days(ctx.conn, ctx.user_id, windows[0].start)
        covered = covered | frozenset(
            c.day for c in starter_repo.list_checkins(ctx.conn, ctx.user_id, windows[0].start)
        )
    to_base = budget_svc.txn_base_amounts(
        ctx.conn,
        ctx.user_id,
        today=ctx.today,
        base_currency=ctx.base_currency,
        skip_unconvertible=True,
    )
    data = starter_budget.budget_data(ctx.conn, ctx.user_id, ctx.display_timezone)
    found = [
        e
        for w, sp in zip(
            windows,
            starter_budget.spent_by_window(ctx.conn, ctx.user_id, windows, to_base),
            strict=True,
        )
        for e in (
            starter_budget.window_budget_event(data, w, sp, covered),
            _networth_event(ctx, w, covered, accounts),
        )
        if e is not None
    ]
    return tuple(found)


def _goal_events(ctx: _Ctx, since: date, launched_at: datetime | None) -> tuple[FeedEvent, ...]:
    """Goal-reached events from ``goals.first_reached_at``; goals before launch are retro."""
    reached = sorted(
        g.first_reached_at
        for g in goals_repo.list_goals(ctx.conn, ctx.user_id, include_archived=True)
        if g.first_reached_at is not None
    )
    out = []
    for i, at in enumerate(reached):
        day = _local_day(at, ctx.display_timezone)
        if launched_at is None or at < launched_at or day < since:
            continue
        out.append(events.goal_reached_event(day, first=i == 0))
    return tuple(out)


def _milestone_events(ctx: _Ctx, since: date) -> tuple[FeedEvent, ...]:
    """Setup and achievement events of milestones unlocked inside the window; retro give none."""
    out = []
    for row in starter_repo.list_milestones(ctx.conn, ctx.user_id):
        day = _local_day(row.unlocked_at, ctx.display_timezone)
        if row.retro or day < since:
            continue
        if row.milestone in _SETUP:
            out.append(events.setup_milestone_event(day))
        elif row.milestone in _ACHIEVEMENTS:
            out.append(events.achievement_milestone_event(day))
    return tuple(out)


def _view_events(
    ctx: _Ctx, since: date, state: StarterStateRow | None, accounts: Sequence[Account]
) -> list[FeedEvent]:
    ledger = starter_repo.list_ledger_days(ctx.conn, ctx.user_id, since)
    checkins = frozenset(c.day for c in starter_repo.list_checkins(ctx.conn, ctx.user_id, since))
    reconciles = events.reconcile_events(
        events.ReconcileEntry(day, delta, balance)
        for day, balance, delta in starter_repo.list_reconcile_rows(
            ctx.conn, ctx.user_id, account_reconcile.RECONCILE_SNAPSHOT_NOTE, since
        )
    )
    welcome = welcome_feed(ctx.conn, ctx.user_id, ctx.display_timezone)
    return [
        *_allocation_events(ctx.conn, ctx.user_id, ctx.today, ctx.base_currency, since),
        *events.checkin_events(ledger, checkins),
        *reconciles,
        *_period_events(ctx, since, ledger | checkins, accounts),
        *_goal_events(ctx, since, state.launched_at if state is not None else None),
        *_milestone_events(ctx, since),
        *([welcome] if welcome is not None else []),
    ]


def _feed_items(recent: tuple[FeedEvent, ...], signals: StateSignals) -> tuple[FeedItem, ...]:
    """Ongoing signals on top, then the live events newest first (COPY-DECK, recent feeds)."""
    ongoing = [
        FeedItem(key, None, ongoing=True)
        for key, on in (
            ("accounts_in_sync", signals.accounts_in_sync),
            ("nothing_overdue", signals.nothing_overdue),
        )
        if on
    ]
    return (*ongoing, *(FeedItem(e.kind.value, e.day, ongoing=False) for e in recent))


@dataclass(frozen=True, slots=True)
class _Evaluation:
    """The one state computation behind ``view`` and ``badge_state`` (no second state machine)."""

    ctx: _Ctx
    row: StarterStateRow | None
    signals: StateSignals
    result: StarterView


def _evaluate(
    conn: sqlite3.Connection, user_id: int, today: date, settings: ViewSettings
) -> _Evaluation:
    ctx = _Ctx(conn, user_id, today, settings.base_currency, settings.display_timezone)
    row = starter_repo.get_state(conn, user_id)
    accounts = accounts_repo.list_all(conn, user_id)
    signals = StateSignals(
        accounts_in_sync=_accounts_in_sync(ctx, accounts), nothing_overdue=_nothing_overdue(ctx)
    )
    since = today - timedelta(days=VIEW_LOOKBACK_DAYS)
    result = starter_view(
        _view_events(ctx, since, row, accounts),
        signals,
        today,
        starter_repo.latest_activity_day_before(
            conn, user_id, account_reconcile.RECONCILE_SNAPSHOT_NOTE, since
        ),
    )
    return _Evaluation(ctx, row, signals, result)


def view(
    conn: sqlite3.Connection, user_id: int, today: date, settings: ViewSettings
) -> StarterOverview:
    """Health, state, name, recent feeds and the unseen-feed flag (S1.1, S1.8, S1.9).

    Reads events from ``today - VIEW_LOOKBACK_DAYS`` on only. ``today`` is the caller's local
    day; nothing here reads the clock or the ``show_starter`` preference (a hidden starter keeps
    computing). Callers must run ``sync_milestones`` first; ``view`` writes nothing.
    """
    ev = _evaluate(conn, user_id, today, settings)
    return StarterOverview(
        health=ev.result.health,
        state=ev.result.state,
        name=preferences_svc.get_starter_name(conn, user_id),
        feeds=_feed_items(ev.result.recent_feeds, ev.signals),
        has_unseen_feed=_has_unseen(ev.ctx, ev.row, ev.result.recent_feeds),
    )


def badge_state(
    conn: sqlite3.Connection, user_id: int, now: datetime, settings: ViewSettings
) -> BadgeView:
    """The header badge of a full-page render without the feed rows (state, fed, name; D-BADGE).

    Same ``_evaluate`` as ``view`` (state and unseen flag cannot drift); builds no feed items.
    The result is kept in the user's badge snapshot while ``badge_fingerprint`` is unchanged
    (#721): a warm render reads 4 statements. Announces nothing and writes only the snapshot;
    a hidden starter is the hidden badge (S1.9).
    """
    if not preferences_svc.get_show_starter(conn, user_id):
        return BadgeView(False, StarterState.DORMANT, "", False, ())
    state, fed = _snapshot_badge(
        conn, user_id, _local_day(now, settings.display_timezone), settings
    )
    return BadgeView(True, state, preferences_svc.get_starter_name(conn, user_id), fed, ())


def badge_fingerprint(
    conn: sqlite3.Connection, user_id: int, today: date, settings: ViewSettings
) -> str:
    """The badge snapshot key: the local day and settings (the evaluation's time and settings
    inputs) plus the digest of the user's starter source rows."""
    digest = starter_repo.source_fingerprint(conn, user_id)
    return f"{today.isoformat()}|{settings.base_currency}|{settings.display_timezone}|{digest}"


def _snapshot_badge(
    conn: sqlite3.Connection, user_id: int, today: date, settings: ViewSettings
) -> tuple[StarterState, bool]:
    """State and fed flag from the snapshot, or evaluated and stored when the key moved.

    The key is read before the evaluation: a write landing during it leaves a key that no
    longer matches, so the next render evaluates again.
    """
    key = badge_fingerprint(conn, user_id, today, settings)
    snapshot = starter_repo.get_badge_snapshot(conn, user_id)
    if snapshot is not None and snapshot.fingerprint == key:
        return StarterState(snapshot.state), snapshot.fed
    ev = _evaluate(conn, user_id, today, settings)
    fed = _has_unseen(ev.ctx, ev.row, ev.result.recent_feeds)
    with db_transaction(conn):
        starter_repo.upsert_badge_snapshot(
            conn, user_id, fingerprint=key, state=ev.result.state.value, fed=fed
        )
    return ev.result.state, fed


def _has_unseen(ctx: _Ctx, state: StarterStateRow | None, recent: tuple[FeedEvent, ...]) -> bool:
    """A live feed recorded after ``last_seen_feed_at`` (S1.8), by recording instant.

    Sources with a recording time (entries, check-ins, allocations, milestones, goals; snapshots
    use ``taken_at``) are compared as instants. Period events (budget, net worth) have none and
    compare their period-end day with the local day of the last look; the welcome compares
    ``welcomed_at``. Nothing seen yet: any live feed is unseen.
    """
    seen = state.last_seen_feed_at if state is not None else None
    if state is None or seen is None:
        return bool(recent)
    if _unseen_undated(ctx, state, seen, recent):
        return True
    recorded = starter_repo.latest_recorded_at(
        ctx.conn,
        ctx.user_id,
        account_reconcile.RECONCILE_SNAPSHOT_NOTE,
        entries_since=ctx.today - timedelta(days=t.CHECKIN_WINDOW_DAYS),
        reconciles_since=ctx.today - timedelta(days=t.RECONCILE_WINDOW_DAYS),
        allocations_since=ctx.today - timedelta(days=t.SAVING_WEEK_WINDOW_DAYS),
    )
    return recorded is not None and recorded > seen


def _unseen_undated(
    ctx: _Ctx, state: StarterStateRow, seen: datetime, recent: tuple[FeedEvent, ...]
) -> bool:
    """Period events (day compare) and the welcome (``welcomed_at``) newer than the last look."""
    seen_day = _local_day(seen, ctx.display_timezone)
    if any(e.kind in _PERIOD_KINDS and e.day > seen_day for e in recent):
        return True
    welcomed = state.welcomed_at
    return (
        welcomed is not None and welcomed > seen and any(e.kind is FeedKind.WELCOME for e in recent)
    )


def mark_seen(conn: sqlite3.Connection, user_id: int, now: datetime) -> None:
    """Record that the user has seen the feeds up to ``now`` (``last_seen_feed_at``, S1.8)."""
    starter_repo.upsert_state(conn, user_id, last_seen_feed_at=now)


# -- check-ins (requirements S1.3) ---------------------------------------------------------------
# One contiguous block: the check-in write path and the control state it answers with.


@dataclass(frozen=True, slots=True)
class CheckinControl:
    """What the Today check-in line shows (design spec starter-checkin-undo).

    ``today_covered``: a live manual check-in or a ledger entry exists for today.
    ``yesterday_covered``: yesterday has a check-in or an entry: "nothing on <weekday>?" hides.
    ``today_undo``: today's cover is a manual check-in, so ``undo`` is offered (a ledger-covered
    day has nothing to undo). ``earlier`` is the earlier day just checked in from the card.
    """

    today: date
    today_covered: bool
    today_undo: bool
    earlier: date | None
    earlier_weekday: str
    yesterday: date
    yesterday_weekday: str
    yesterday_covered: bool
    name: str


def _weekday(day: date) -> str:
    return day.strftime("%A").lower()


def no_spend_days(conn: sqlite3.Connection, user_id: int, since: date) -> frozenset[date]:
    """Days since ``since`` covered by a manual check-in and no ledger entry (no-spend days)."""
    manual = frozenset(c.day for c in starter_repo.list_checkins(conn, user_id, since))
    return manual - starter_repo.list_ledger_days(conn, user_id, since)


def checkin_control(
    conn: sqlite3.Connection, user_id: int, today: date, acted: date | None = None
) -> CheckinControl:
    """The control state for ``today``; ``acted`` shows an earlier day while checked in."""
    yesterday = today - timedelta(days=1)
    since = min(yesterday, acted) if acted is not None else yesterday
    manual = {c.day for c in starter_repo.list_checkins(conn, user_id, since)}
    today_manual = today in manual
    today_covered = today_manual or today in starter_repo.list_ledger_days(conn, user_id)
    earlier = acted if acted is not None and acted < today and acted in manual else None
    yesterday_covered = yesterday in manual or yesterday in starter_repo.list_ledger_days(
        conn, user_id, yesterday
    )
    return CheckinControl(
        today=today,
        today_covered=today_covered,
        today_undo=today_manual,
        earlier=earlier,
        earlier_weekday=_weekday(earlier) if earlier is not None else "",
        yesterday=yesterday,
        yesterday_weekday=_weekday(yesterday),
        yesterday_covered=yesterday_covered,
        name=preferences_svc.get_starter_name(conn, user_id),
    )


def check_in(conn: sqlite3.Connection, user_id: int, day: date, today: date) -> CheckinControl:
    """Record a check-in for ``day`` (any ``day <= today``); a repeat is a no-op (S1.3)."""
    if day > today:
        raise ValidationError(fields={"day": "A check-in cannot be in the future."})
    starter_repo.insert_checkin(conn, user_id, day)
    return checkin_control(conn, user_id, today, day)


def undo_check_in(conn: sqlite3.Connection, user_id: int, day: date, today: date) -> CheckinControl:
    """Soft delete the live manual check-in of ``day``; ``NotFoundError`` when there is none."""
    live = [c for c in starter_repo.list_checkins(conn, user_id, day) if c.day == day]
    if not live:
        raise NotFoundError(entity="check-in", entity_id=day.isoformat())
    starter_repo.soft_delete_checkin(conn, user_id, live[0].id)
    return checkin_control(conn, user_id, today)


# -- badge and drawer (requirements S1.8, S1.9) --------------------------------------------------
# One contiguous block: the two read-mostly surfaces that sync milestones first.


@dataclass(frozen=True, slots=True)
class BadgeView:
    """The header badge: hidden (``shown`` False), else state, name, fed flag, toasts to show."""

    shown: bool
    state: StarterState
    name: str
    fed: bool
    announce: tuple[Milestone, ...]


@dataclass(frozen=True, slots=True)
class DrawerFeed:
    """One drawer feed row: ``days_ago`` is ``None`` for an ongoing signal."""

    key: str
    day: date | None
    days_ago: int | None


@dataclass(frozen=True, slots=True)
class MilestoneRow:
    """One milestone of the drawer; ``day`` is its local unlock day, ``None`` while to try."""

    milestone: Milestone
    day: date | None


@dataclass(frozen=True, slots=True)
class DrawerView:
    """The starter drawer: state, recent feeds, setup milestones and achievements (S1.8)."""

    state: StarterState
    name: str
    feeds: tuple[DrawerFeed, ...]
    setup: tuple[MilestoneRow, ...]
    achievements: tuple[MilestoneRow, ...]


def badge(
    conn: sqlite3.Connection, user_id: int, now: datetime, settings: ViewSettings
) -> BadgeView:
    """Sync milestones, then the badge: ``fed`` when a feed is newer than the last look (S1.8).

    Milestones never announced come back once in ``announce`` and get ``announced_at`` in the
    same transaction; retroactive (launch) unlocks are stamped without a toast (S1.6). A hidden
    starter still syncs (S1.9) but announces nothing.
    """
    with db_transaction(conn):
        sync_milestones(
            conn,
            user_id,
            now,
            base_currency=settings.base_currency,
            display_timezone=settings.display_timezone,
        )
        if not preferences_svc.get_show_starter(conn, user_id):
            return BadgeView(False, StarterState.DORMANT, "", False, ())
        pending = [m for m in starter_repo.list_milestones(conn, user_id) if m.announced_at is None]
        for row in pending:
            starter_repo.mark_announced(conn, user_id, row.milestone, now)
        overview = view(conn, user_id, _local_day(now, settings.display_timezone), settings)
    return BadgeView(
        True,
        overview.state,
        overview.name,
        overview.has_unseen_feed,
        tuple(m.milestone for m in pending if not m.retro),
    )


def overview(
    conn: sqlite3.Connection, user_id: int, now: datetime, settings: ViewSettings
) -> StarterOverview | None:
    """The view for a read-only surface (Today); ``None`` while the starter is hidden (S1.9).

    Writes nothing: milestones are synced by the badge request that every page loads. One call
    per request: the web layer memoises it (``web.starter_view.request_overview``).
    """
    if not preferences_svc.get_show_starter(conn, user_id):
        return None
    return view(conn, user_id, _local_day(now, settings.display_timezone), settings)


def read_badge(overview: StarterOverview | None) -> BadgeView:
    """The badge of a full-page render, from the request's overview (D-BADGE).

    Writes nothing and announces nothing: no milestone sync, no ``announced_at``, no toast
    (those stay in ``badge``, the HTMX refetch). ``None`` (a hidden starter) is the hidden badge.
    """
    if overview is None:
        return BadgeView(False, StarterState.DORMANT, "", False, ())
    return BadgeView(True, overview.state, overview.name, overview.has_unseen_feed, ())


def drawer(
    conn: sqlite3.Connection, user_id: int, now: datetime, settings: ViewSettings
) -> DrawerView | None:
    """Sync, then the drawer content, and record the look (``last_seen_feed_at``); hidden: None."""
    with db_transaction(conn):
        if not preferences_svc.get_show_starter(conn, user_id):
            return None
        sync_milestones(
            conn,
            user_id,
            now,
            base_currency=settings.base_currency,
            display_timezone=settings.display_timezone,
        )
        today = _local_day(now, settings.display_timezone)
        overview = view(conn, user_id, today, settings)
        unlocked = {
            m.milestone: _local_day(m.unlocked_at, settings.display_timezone)
            for m in starter_repo.list_milestones(conn, user_id)
        }
        mark_seen(conn, user_id, now)
    rows = tuple(MilestoneRow(m, unlocked.get(m)) for m in Milestone)
    return DrawerView(
        state=overview.state,
        name=overview.name,
        feeds=tuple(
            DrawerFeed(f.key, f.day, None if f.day is None else (today - f.day).days)
            for f in overview.feeds
        ),
        setup=tuple(r for r in rows if r.milestone in _SETUP),
        achievements=tuple(r for r in rows if r.milestone not in _SETUP),
    )
