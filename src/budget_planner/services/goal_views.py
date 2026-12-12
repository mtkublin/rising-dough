"""Goal view models: one call per surface (Goals tab, goal detail, Today card; G1.6, G1.7, G1.9).

Composes the pure ``domain.goal_progress`` / ``domain.goal_projection`` functions with the
repositories and the owners of FX (``services.fx``) and net worth (``services.fortune``);
it defines no second net-worth or conversion rule (G1.11, ADR-0139). Money is converted at
the latest cached rate; a missing rate leaves that amount out of the figure and lists its
currency in ``unconverted_ccys`` instead of failing the page (ADR-0139, T-UR69).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from budget_planner.domain.goal_progress import envelope_progress, reached
from budget_planner.domain.goal_projection import (
    ProjectionStatus,
    envelope_status,
    eta,
    months_left,
    net_worth_verdict,
    required_per_month,
    trailing_pace,
)
from budget_planner.domain.goals import Goal, GoalAllocation, GoalKind
from budget_planner.domain.money import percent_of, round_div
from budget_planner.repositories import goal_allocations as allocations_repo, goals as goals_repo
from budget_planner.services import (
    accounts as accounts_svc,
    forecast as forecast_svc,
    fortune as fortune_svc,
    fx as fx_svc,
)

TODAY_GOAL_LIMIT = 3


@dataclass(frozen=True, slots=True, kw_only=True)
class OverAllocatedAccount:
    """An account that holds this goal's money but is over-allocated: native currency and amount."""

    name: str
    currency: str
    over_by: int


@dataclass(frozen=True, slots=True, kw_only=True)
class GoalProgressView:
    """One goal's progress and projection, amounts in the goal currency (minor units).

    ``projected`` is the net-worth forecast at the deadline month (None for envelopes or when
    it cannot be computed); ``monthly_gap`` is the net-worth shortfall per month left.
    """

    goal: Goal
    progress: int
    percent: int
    remaining: int
    is_reached: bool
    status: ProjectionStatus
    required_per_month: int | None
    pace: int | None
    eta: date | None
    projected: int | None
    monthly_gap: int | None
    unconverted_ccys: tuple[str, ...]
    unbacked: bool = False
    unbacked_amount: int = 0
    over_accounts: tuple[OverAllocatedAccount, ...] = ()
    net_pace: int | None = None
    pace_eta: date | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountShare:
    """Net allocation of one goal on one account: native and in the goal currency.

    ``rate`` is the cached ``currency -> goal currency`` rate when the goal currency is the
    base currency and the account currency differs (None otherwise).
    """

    account_id: int
    currency: str
    amount: int
    amount_goal_ccy: int
    name: str = ""
    rate: Decimal | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class HistoryEntry:
    """One allocation event: signed native amount and its goal-currency equivalent."""

    id: int
    op_date: date
    account_id: int
    account_name: str
    currency: str
    amount: int
    amount_goal_ccy: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ForecastMonth:
    """Projected net worth at the end of ``month`` in the goal currency (net-worth goals)."""

    month: date
    balance: int


@dataclass(frozen=True, slots=True, kw_only=True)
class GoalsOverview:
    """Goals tab: live goals in ``sort_order``, archived goals, total set aside in base."""

    live: tuple[GoalProgressView, ...]
    archived: tuple[GoalProgressView, ...]
    set_aside_base: int
    base_currency: str


@dataclass(frozen=True, slots=True, kw_only=True)
class GoalDetail:
    """Goal detail: progress view, per-account breakdown, history newest first."""

    view: GoalProgressView
    breakdown: tuple[AccountShare, ...]
    history: tuple[HistoryEntry, ...]
    forecast: tuple[ForecastMonth, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class TodayGoals:
    """Today card: first goals by order and the total set aside in base currency."""

    goals: tuple[GoalProgressView, ...]
    total_live: int
    set_aside_base: int
    base_currency: str


@dataclass(frozen=True, slots=True)
class _Ctx:
    conn: sqlite3.Connection
    user_id: int
    today: date
    settings: forecast_svc.SettingsSlice
    fx: fx_svc.FxConverter
    account_ccy: dict[int, str]
    net_base: int
    over_allocated: dict[int, int]
    account_names: dict[int, str]
    fortune_unconverted: tuple[str, ...]


def _context(
    conn: sqlite3.Connection, user_id: int, today: date, settings: forecast_svc.SettingsSlice
) -> _Ctx:
    fx = fx_svc.converter_for(conn, settings, today)
    totals = fortune_svc.compute_fortune(conn, user_id, fx, skip_unconvertible=True)
    return _Ctx(
        conn=conn,
        user_id=user_id,
        today=today,
        settings=settings,
        fx=fx,
        account_ccy=fx_svc.currency_by_account(conn, user_id, include_deleted=True),
        net_base=totals.net_base,
        over_allocated={
            account_id: fig.over_allocated_by_minor
            for account_id, fig in accounts_svc.goal_figures(conn, user_id).items()
            if fig.over_allocated_by_minor > 0
        },
        account_names={a.id: a.name for a in accounts_svc.list_all(conn, user_id)},
        fortune_unconverted=totals.unconverted_ccys,
    )


def _restate(ctx: _Ctx, amount: int, src: str, dst: str) -> tuple[int, str | None]:
    """``amount`` of ``src`` in ``dst``, or ``(0, culprit)`` when a rate is missing (ADR-0139)."""
    for ccy in (src, dst):
        if not ctx.fx.has_rate(ccy):
            return 0, ccy
    return ctx.fx.to_currency(amount, src, dst), None


def _unbacked(
    ctx: _Ctx, allocations: list[GoalAllocation], goal_ccy: str
) -> tuple[int, tuple[OverAllocatedAccount, ...]]:
    """Money the goal holds on over-allocated accounts (G1.5), in the goal currency.

    Per account the unbacked part is the goal's net there, capped at how far the account is
    over-allocated; two goals on one account each show up to that overshoot.
    """
    net: dict[int, int] = {}
    for a in allocations:
        net[a.account_id] = net.get(a.account_id, 0) + a.amount
    total = 0
    accounts: list[OverAllocatedAccount] = []
    for acc, amount in sorted(net.items()):
        over_by = ctx.over_allocated.get(acc)
        if amount <= 0 or over_by is None:
            continue
        ccy = ctx.account_ccy.get(acc, goal_ccy)
        total += _restate(ctx, min(amount, over_by), ccy, goal_ccy)[0]
        accounts.append(
            OverAllocatedAccount(name=ctx.account_names.get(acc, ""), currency=ccy, over_by=over_by)
        )
    return total, tuple(accounts)


def _envelope_view(ctx: _Ctx, goal: Goal, allocations: list[GoalAllocation]) -> GoalProgressView:
    missing: set[str] = set()

    def to_goal(a: GoalAllocation) -> int:
        src = ctx.account_ccy.get(a.account_id, goal.currency)
        value, culprit = _restate(ctx, a.amount, src, goal.currency)
        if culprit is not None:
            missing.add(culprit)
        return value

    progress = envelope_progress(allocations, to_goal)
    remaining = max(goal.target_amount - progress, 0)
    unbacked_amount, over_accounts = _unbacked(ctx, allocations, goal.currency)
    pace = trailing_pace([replace(a, amount=to_goal(a)) for a in allocations], ctx.today)
    deadline = goal.deadline
    return GoalProgressView(
        goal=goal,
        progress=progress,
        percent=max(0, percent_of(progress, goal.target_amount)),
        remaining=remaining,
        is_reached=reached(progress, goal.target_amount),
        status=envelope_status(remaining, pace, ctx.today, deadline),
        required_per_month=(
            required_per_month(remaining, ctx.today, deadline) if deadline is not None else None
        ),
        pace=pace,
        eta=eta(remaining, pace, ctx.today) if deadline is None else None,
        pace_eta=eta(remaining, pace, ctx.today),
        projected=None,
        monthly_gap=None,
        unconverted_ccys=tuple(sorted(missing)),
        unbacked=bool(over_accounts),
        unbacked_amount=unbacked_amount,
        over_accounts=over_accounts,
    )


def _forecast_months(ctx: _Ctx, deadline: date) -> tuple[forecast_svc.MonthlyPoint, ...]:
    """Forecast months from the current one to the deadline month (base minor units).

    Empty when an account has no cached rate (the forecast would raise; ADR-0139 skips it).
    """
    if ctx.fortune_unconverted:
        return ()
    left = months_left(ctx.today, deadline)
    series = forecast_svc.monthly_for_settings(
        ctx.conn, ctx.user_id, ctx.settings, ctx.today, left + 1
    )
    return series.months[: left + 1]


def _deadline_balance(ctx: _Ctx, deadline: date) -> int | None:
    """Forecast net worth at the deadline month in base minor units (None without a forecast)."""
    months = _forecast_months(ctx, deadline)
    return months[-1].end_balance_base_minor if months else None


def _balance_view(ctx: _Ctx, goal: Goal) -> GoalProgressView:
    missing = set(ctx.fortune_unconverted)
    base = ctx.fx.base_currency
    progress, culprit = _restate(ctx, ctx.net_base, base, goal.currency)
    if culprit is not None:
        missing.add(culprit)
    is_reached = reached(progress, goal.target_amount)
    status = ProjectionStatus.REACHED if is_reached else ProjectionStatus.ESTIMATE
    projected: int | None = None
    gap: int | None = None
    net_pace: int | None = None
    if goal.deadline is not None:
        projected_base = _deadline_balance(ctx, goal.deadline)
        if projected_base is not None:
            projected, culprit = _restate(ctx, projected_base, base, goal.currency)
            if culprit is not None:
                missing.add(culprit)
            verdict = net_worth_verdict(projected, goal.target_amount, ctx.today, goal.deadline)
            gap = verdict.monthly_gap
            left = months_left(ctx.today, goal.deadline)
            if left >= 1:
                net_pace = round_div(projected - progress, left)
            if not is_reached:
                status = verdict.status
    return GoalProgressView(
        goal=goal,
        progress=progress,
        percent=max(0, percent_of(progress, goal.target_amount)),
        remaining=max(goal.target_amount - progress, 0),
        is_reached=is_reached,
        status=status,
        required_per_month=None,
        pace=None,
        eta=None,
        projected=projected,
        monthly_gap=gap,
        unconverted_ccys=tuple(sorted(missing)),
        net_pace=net_pace,
    )


def _view(ctx: _Ctx, goal: Goal) -> GoalProgressView:
    if goal.kind is GoalKind.NET_WORTH:
        return _balance_view(ctx, goal)
    return _envelope_view(ctx, goal, allocations_repo.list_for_goal(ctx.conn, ctx.user_id, goal.id))


def _set_aside_base(ctx: _Ctx) -> int:
    """Sum of live allocations of live goals in base currency (rate-less ones left out)."""
    live_ids = {g.id for g in goals_repo.list_goals(ctx.conn, ctx.user_id)}
    sums = allocations_repo.sums_by_goal_account(ctx.conn, ctx.user_id)
    base = ctx.fx.base_currency
    return sum(
        _restate(ctx, amount, ctx.account_ccy.get(account_id, base), base)[0]
        for (goal_id, account_id), amount in sums.items()
        if goal_id in live_ids
    )


def goals_overview(
    conn: sqlite3.Connection, user_id: int, today: date, settings: forecast_svc.SettingsSlice
) -> GoalsOverview:
    """Goals tab: live goals by order, archived goals and the total set aside (G1.9)."""
    ctx = _context(conn, user_id, today, settings)
    everything = goals_repo.list_goals(conn, user_id, include_archived=True)
    return GoalsOverview(
        live=tuple(_view(ctx, g) for g in everything if g.archived_at is None),
        archived=tuple(_view(ctx, g) for g in everything if g.archived_at is not None),
        set_aside_base=_set_aside_base(ctx),
        base_currency=ctx.fx.base_currency,
    )


def goal_detail(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    today: date,
    settings: forecast_svc.SettingsSlice,
) -> GoalDetail | None:
    """One goal with its per-account breakdown and history newest first; None if not owned."""
    goal = goals_repo.get_goal(conn, user_id, goal_id)
    if goal is None:
        return None
    ctx = _context(conn, user_id, today, settings)
    history = allocations_repo.list_for_goal(conn, user_id, goal_id)
    net: dict[int, int] = {}
    for a in history:
        net[a.account_id] = net.get(a.account_id, 0) + a.amount
    shares: list[AccountShare] = []
    for account_id, amount in sorted(net.items()):
        if amount == 0:
            continue
        ccy = ctx.account_ccy.get(account_id, goal.currency)
        shares.append(
            AccountShare(
                account_id=account_id,
                currency=ccy,
                amount=amount,
                amount_goal_ccy=_restate(ctx, amount, ccy, goal.currency)[0],
                name=ctx.account_names.get(account_id, ""),
                rate=_share_rate(ctx, ccy, goal.currency),
            )
        )
    entries = [_history_entry(ctx, a, goal.currency) for a in history]
    return GoalDetail(
        view=_view(ctx, goal),
        breakdown=tuple(shares),
        history=tuple(sorted(entries, key=lambda e: (e.op_date, e.id), reverse=True)),
        forecast=_forecast_in_goal_ccy(ctx, goal),
    )


def _share_rate(ctx: _Ctx, src: str, goal_ccy: str) -> Decimal | None:
    base = ctx.fx.base_currency
    if goal_ccy != base or src == base or not ctx.fx.has_rate(src):
        return None
    return ctx.fx.rate_for(src)


def _history_entry(ctx: _Ctx, a: GoalAllocation, goal_ccy: str) -> HistoryEntry:
    ccy = ctx.account_ccy.get(a.account_id, goal_ccy)
    return HistoryEntry(
        id=a.id,
        op_date=a.op_date,
        account_id=a.account_id,
        account_name=ctx.account_names.get(a.account_id, ""),
        currency=ccy,
        amount=a.amount,
        amount_goal_ccy=_restate(ctx, a.amount, ccy, goal_ccy)[0],
    )


def _forecast_in_goal_ccy(ctx: _Ctx, goal: Goal) -> tuple[ForecastMonth, ...]:
    """Months after the current one up to the deadline, projected net worth in goal currency."""
    if goal.kind is not GoalKind.NET_WORTH or goal.deadline is None:
        return ()
    base = ctx.fx.base_currency
    points = _forecast_months(ctx, goal.deadline)[1:]
    return tuple(
        ForecastMonth(
            month=p.month, balance=_restate(ctx, p.end_balance_base_minor, base, goal.currency)[0]
        )
        for p in points
    )


def today_goals(
    conn: sqlite3.Connection, user_id: int, today: date, settings: forecast_svc.SettingsSlice
) -> TodayGoals:
    """Today card: the first three live goals by order and the total set aside (G1.9)."""
    ctx = _context(conn, user_id, today, settings)
    live = goals_repo.list_goals(conn, user_id)
    return TodayGoals(
        goals=tuple(_view(ctx, g) for g in live[:TODAY_GOAL_LIMIT]),
        total_live=len(live),
        set_aside_base=_set_aside_base(ctx),
        base_currency=ctx.fx.base_currency,
    )
