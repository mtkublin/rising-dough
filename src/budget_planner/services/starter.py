"""Starter service: milestone sync and the launch of the starter (requirements S1.5, S1.6).

``sync_milestones`` runs at render and is idempotent: a milestone whose condition holds in the
current data and is not yet persisted is written once, never revoked. On a user's first compute
(no ``starter_state`` row) every already-satisfied milestone unlocks retroactively (``retro``,
original dates, 0 points), the state row is created with ``launched_at`` and ``welcomed_at``
(the one welcome feed, S1.6). "First period within budget" runs over closed fiscal (pay)
periods from ``pay_periods.closed_pay_periods``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from budget_planner.domain import starter_events as events
from budget_planner.domain.enums import Direction
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.periods import window_label_month
from budget_planner.domain.starter import FeedEvent
from budget_planner.domain.starter_types import Milestone
from budget_planner.domain.transactions import TransactionFilter
from budget_planner.repositories import (
    budget_baselines as baselines_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import (
    account_reconcile,
    aggregates,
    budget as budget_svc,
    categories as categories_svc,
    fx as fx_svc,
    pay_periods,
)

HEALTHY_WEEK_RUN = 4
"""S1.5: consecutive healthy ISO weeks that unlock ``four_healthy_weeks``."""

_MAX_BUDGET_PERIODS = 36
_ALL_TIME = date(2000, 1, 1)
_WEEK_DAYS = 7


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
    conn: sqlite3.Connection, user_id: int, today: date, base_currency: str
) -> tuple[FeedEvent, ...]:
    """Saving-week events; allocations valued at today's FX, rows without a rate skipped."""
    converter = fx_svc.converter_for(conn, fx_svc.BaseCurrency(base_currency), today)
    entries = [
        events.AllocationEntry(day, converter.to_base(amount, ccy))
        for day, ccy, amount in starter_repo.list_allocation_rows(conn, user_id)
        if converter.has_rate(ccy)
    ]
    return events.saving_week_events(entries)


def _month_caps(
    ctx: _Ctx, year: int, month: int, spent: dict[int, int]
) -> list[events.CategoryCap]:
    caps = []
    for cat in categories_svc.budgeted_expense_categories(
        ctx.conn, ctx.user_id, year, month, display_timezone=ctx.display_timezone
    ):
        baseline = baselines_repo.get(ctx.conn, ctx.user_id, year, month, cat.id)
        caps.append(
            events.CategoryCap(
                final_minor=budget_svc.resolve_budget(ctx.conn, ctx.user_id, cat.id, year, month)
                or 0,
                baseline_minor=baseline.amount if baseline is not None else None,
                spent_minor=spent.get(cat.id, 0),
            )
        )
    return caps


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
    out: list[FeedEvent] = []
    since = _local_day(first_budget, ctx.display_timezone)
    for window in pay_periods.closed_pay_periods(
        ctx.conn, ctx.user_id, ctx.today, since, limit=_MAX_BUDGET_PERIODS
    ):
        year, month = window_label_month(window)
        txns = transactions_repo.list_filtered(
            ctx.conn,
            ctx.user_id,
            TransactionFilter(
                live_accounts_only=True,
                date_from=window.start,
                date_to=window.last_day,
                directions=(Direction.EXPENSE,),
            ),
        )
        spent = aggregates.sum_by_category(txns, to_base)
        caps = _month_caps(ctx, year, month, spent)
        event = events.within_budget_event(
            caps, sum(spent.values()), covered, window.start, window.last_day
        )
        if event is not None:
            out.append(event)
    return tuple(out)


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


# -- check-ins (requirements S1.3) ---------------------------------------------------------------
# One contiguous block: the check-in write path and the control state it answers with.


@dataclass(frozen=True, slots=True)
class CheckinControl:
    """What the Today check-in line shows (design spec starter-checkin-undo).

    ``today_covered``: a live manual check-in or a ledger entry exists for today.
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


def _weekday(day: date) -> str:
    return day.strftime("%A").lower()


def checkin_control(
    conn: sqlite3.Connection, user_id: int, today: date, acted: date | None = None
) -> CheckinControl:
    """The control state for ``today``; ``acted`` shows an earlier day while checked in."""
    since = min(today, acted) if acted is not None else today
    manual = {c.day for c in starter_repo.list_checkins(conn, user_id, since)}
    today_manual = today in manual
    today_covered = today_manual or today in starter_repo.list_ledger_days(conn, user_id)
    earlier = acted if acted is not None and acted < today and acted in manual else None
    yesterday = today - timedelta(days=1)
    return CheckinControl(
        today=today,
        today_covered=today_covered,
        today_undo=today_manual,
        earlier=earlier,
        earlier_weekday=_weekday(earlier) if earlier is not None else "",
        yesterday=yesterday,
        yesterday_weekday=_weekday(yesterday),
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
