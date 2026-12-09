"""Forecast service (T-025, T-126).

Deterministic forward-looking balance projection (ADR-0015). For each day
in ``[today, today + horizon_days]`` the service applies planned-cash
events in operation-date order on top of each account's current derived
balance, then aggregates to ``base_currency`` using TODAY's FX rate held
constant across the horizon (ADR-0006).

T-126 (ADR-0042) introduces a **budget overlay**: synthetic expense cash
events for the per-category per-month residual budget not already covered
by planned transactions or recurring occurrences. The overlay is on by
default; callers may disable it via ``include_budget_overlay=False`` to
exercise the pre-overlay projection in regression tests.

Pure w.r.t. the DB snapshot + FX cache + injected clock. The caller owns
``today`` (routers compute it in the display timezone, ADR-0007) so unit
tests remain tz-independent.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Protocol

from budget_planner.clock import HasDisplayTimezone
from budget_planner.domain.accounts import Account
from budget_planner.domain.enums import Direction
from budget_planner.domain.periods import (
    PeriodWindow,
    following_windows,
    month_bounds,
    shift_month,
    window_label_month,
)
from budget_planner.repositories import (
    accounts as accounts_repo,
)
from budget_planner.services import (
    balance as balance_svc,
    budget as budget_svc,
    budget_batch,
    categories as categories_svc,
    fx as fx_svc,
    pay_periods,
    recurring as recurring_svc,
)
from budget_planner.services.forecast_events import CashEvent, collect_events
from budget_planner.services.forecast_overlay import (
    MonthSpan,
    collect_budget_overlay,
    month_inputs,
)
from budget_planner.services.recurring_formula import formula_fx


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountBalancePoint:
    """One account's projected balance on a single horizon day."""

    account_id: int
    on_date: dt.date
    native_minor: int
    base_minor: int


@dataclass(frozen=True, slots=True, kw_only=True)
class DayPoint:
    """All active accounts' projected balances on one horizon day + the base total."""

    on_date: dt.date
    totals_base_minor: int
    by_account: tuple[AccountBalancePoint, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ForecastSeries:
    """Window + per-day projections. ``len(days) == horizon_days + 1``."""

    base_currency: str
    start_date: dt.date
    end_date: dt.date
    days: tuple[DayPoint, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class MonthlyPoint:
    """Per-month forecast aggregate (ADR-0043).

    All amounts are in ``base_currency`` minor units. ``income`` /
    ``expense`` are unsigned sums over cash events landing in the month;
    transits + adjustments are excluded (transits net to zero across
    accounts; planned adjustments are unsupported — see ADR-0011).

    ``planned_budget_base_minor`` is the sum of
    ``services.budget.resolve_budget(cat, year, month)`` across every
    live expense category — the total budget allocated for the month
    regardless of whether planned/recurring events already cover it.
    ``net_base_minor = income - expense - planned_budget``.
    """

    month: dt.date
    income_base_minor: int
    expense_base_minor: int
    planned_budget_base_minor: int
    net_base_minor: int
    end_balance_base_minor: int


@dataclass(frozen=True, slots=True, kw_only=True)
class MonthlySeries:
    """Monthly aggregates over the forecast horizon (ADR-0043)."""

    base_currency: str
    start_month: dt.date
    end_month: dt.date
    months: tuple[MonthlyPoint, ...]


def _rated_accounts(accounts: Sequence[Account], fx: fx_svc.FxConverter) -> tuple[Account, ...]:
    """The accounts whose currency has a cached rate; the rest are left out (T-UR100, F7.4)."""
    return tuple(a for a in accounts if fx.has_rate(a.currency))


# ---------------------------------------------------------------------------
# anchor
# ---------------------------------------------------------------------------
def _anchor_balances(
    conn: sqlite3.Connection,
    user_id: int,
    today: dt.date,
    accounts: tuple[Account, ...],
) -> dict[int, int]:
    """Day-0 native balance per account via ``services.balance.derive_balances`` (one query)."""
    return balance_svc.as_of_today_many(conn, user_id, accounts, today)


# ---------------------------------------------------------------------------
# day construction
# ---------------------------------------------------------------------------
def _build_day(
    on_date: dt.date,
    accounts: tuple[Account, ...],
    running_native: dict[int, int],
    fx: fx_svc.FxConverter,
) -> DayPoint:
    points = tuple(
        AccountBalancePoint(
            account_id=a.id,
            on_date=on_date,
            native_minor=running_native[a.id],
            base_minor=fx.to_base(running_native[a.id], a.currency),
        )
        for a in accounts
    )
    total = sum(p.base_minor for p in points)
    return DayPoint(on_date=on_date, totals_base_minor=total, by_account=points)


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------
def forecast(
    conn: sqlite3.Connection,
    user_id: int,
    fx: fx_svc.FxConverter,
    today: dt.date,
    horizon_days: int,
    *,
    include_budget_overlay: bool = True,
    display_timezone: str,
) -> ForecastSeries:
    """Project per-account balances forward ``horizon_days`` days.

    ``today`` is day 0 (routers inject it in the display timezone); ``fx`` is cache-only
    (ADR-0139). ``include_budget_overlay`` adds the ADR-0042 synthetic expense events; pass
    ``False`` for the pre-overlay projection. Returns ``horizon_days + 1`` days.

    Invariants: day 0 equals ``services.balance.derive_balance`` as of ``today``; soft-deleting
    a planned row drops the balance after its date by exactly its signed-leg magnitude; same
    inputs and snapshot give identical output.
    """
    if horizon_days < 0:
        raise ValueError(f"horizon_days must be >= 0, got {horizon_days}")
    end_date = today + dt.timedelta(days=horizon_days)
    active_accounts = _rated_accounts(accounts_repo.list_all(conn, user_id), fx)
    if not active_accounts:
        days = _zero_days(today, horizon_days)
    else:
        overlay_account_id = min(a.id for a in active_accounts) if include_budget_overlay else None
        events = _events_by_date(
            conn,
            user_id,
            today=today,
            end_date=end_date,
            primary_account_id=overlay_account_id,
            fx=fx,
            display_timezone=display_timezone,
        )
        days = _roll_days(
            conn,
            user_id,
            today=today,
            horizon_days=horizon_days,
            accounts=active_accounts,
            events=events,
            fx=fx,
        )
    return ForecastSeries(
        base_currency=fx.base_currency, start_date=today, end_date=end_date, days=days
    )


def _zero_days(today: dt.date, horizon_days: int) -> tuple[DayPoint, ...]:
    """No accounts: every day of the horizon is an empty point."""
    return tuple(
        DayPoint(on_date=today + dt.timedelta(days=i), totals_base_minor=0, by_account=())
        for i in range(horizon_days + 1)
    )


def _events_by_date(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    today: dt.date,
    end_date: dt.date,
    primary_account_id: int | None,
    fx: fx_svc.FxConverter,
    display_timezone: str,
) -> dict[dt.date, list[CashEvent]]:
    """Explicit events plus (when ``primary_account_id`` is given) the budget overlay, by date."""
    events = collect_events(conn, user_id, today, end_date, formula_fx(conn, user_id, fx))
    if primary_account_id is None:
        return events
    for ev in collect_budget_overlay(
        conn,
        user_id,
        today=today,
        end_date=end_date,
        primary_account_id=primary_account_id,
        fx=fx,
        display_timezone=display_timezone,
    ):
        events.setdefault(ev.on_date, []).append(ev)
    return events


def _roll_days(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    today: dt.date,
    horizon_days: int,
    accounts: tuple[Account, ...],
    events: dict[dt.date, list[CashEvent]],
    fx: fx_svc.FxConverter,
) -> tuple[DayPoint, ...]:
    """Apply ``events`` day by day on top of the day-0 anchor balances."""
    running_native = dict(_anchor_balances(conn, user_id, today, accounts))
    days: list[DayPoint] = [_build_day(today, accounts, running_native, fx)]
    for offset in range(1, horizon_days + 1):
        on_date = today + dt.timedelta(days=offset)
        for ev in events.get(on_date, ()):
            running_native[ev.account_id] = running_native.get(ev.account_id, 0) + ev.amount_minor
        days.append(_build_day(on_date, accounts, running_native, fx))
    return tuple(days)


def _month_offset(anchor: dt.date, months: int) -> dt.date:
    """Return the first day of ``anchor``'s month shifted by ``months``."""
    return dt.date(*shift_month(anchor.year, anchor.month, months), 1)


def _last_day_of_month(month: dt.date) -> dt.date:
    return month_bounds(month.year, month.month)[1]


def _row_month(window: PeriodWindow) -> dt.date:
    """The label month of a row: the month holding most of the window (ADR-0138)."""
    return dt.date(*window_label_month(window), 1)


def horizon_days_for_months(today: dt.date, horizon_months: int) -> int:
    """Convert a months-horizon into the daily horizon that covers it end-to-end."""
    last_month_start = _month_offset(today, horizon_months - 1)
    end_date = _last_day_of_month(last_month_start)
    return (end_date - today).days


def _current_month_budget_totals(
    conn: sqlite3.Connection,
    user_id: int,
    today: dt.date,
    *,
    base_currency: str,
    fiscal_year: int | None = None,
    fiscal_month: int | None = None,
    display_timezone: str,
) -> budget_svc.MonthTotals | None:
    """Return ``month_summary(fiscal).totals`` or ``None`` if no live categories."""
    y = fiscal_year if fiscal_year is not None else today.year
    m = fiscal_month if fiscal_month is not None else today.month
    summary = budget_svc.month_summary(
        conn,
        user_id,
        y,
        m,
        today=today,
        base_currency=base_currency,
        display_timezone=display_timezone,
        skip_unconvertible=True,
    )
    return summary.totals


def _month_spans(windows: Sequence[PeriodWindow], today: dt.date) -> list[MonthSpan]:
    """Commit windows starting tomorrow (or the window start, if later) for each window."""
    tomorrow = today + dt.timedelta(days=1)
    return [
        MonthSpan(
            month_start=w.start,
            window_start=max(tomorrow, w.start),
            month_end=w.last_day,
            include_overdue=max(tomorrow, w.start) == tomorrow,
        )
        for w in windows
    ]


def _planned_budget_per_month(
    conn: sqlite3.Connection,
    user_id: int,
    today: dt.date,
    horizon_months: int,
    *,
    fx: fx_svc.FxConverter,
    start_month: dt.date | None = None,
    windows: Sequence[PeriodWindow] | None = None,
    display_timezone: str,
) -> dict[dt.date, int]:
    """Return per-window **remaining** budget keyed by window start, clamped at zero.

    ``windows`` are the forecast rows (pay periods, ADR-0176; default: ``horizon_months``
    calendar months from ``start_month``). Each window is budgeted by its label month.

    Per window: ``max(Σ (resolve_budget(cat, label) - spent(cat) - committed(cat)), 0)`` over
    every expense category reserving budget in the label month (archived ones stop from their
    archive month, ADR-0136; their booked spend still counts). ``spent`` is actual expense in
    ``[window_start, min(today, last_day)]`` (zero for future windows) converted to base
    (Q-008); ``committed`` is unpromoted planned + active recurring expense after today in the
    window. Only the total is floored (netted rule, ``budget_svc.netted_remaining_minor``).
    """
    expense_cat_ids = categories_svc.expense_category_ids(conn, user_id)
    anchor_month = start_month if start_month is not None else today.replace(day=1)
    rows = windows or following_windows(
        PeriodWindow(start=anchor_month, end=_month_offset(anchor_month, 1)), (), horizon_months
    )
    resolve = budget_batch.budget_resolver(conn, user_id, display_timezone=display_timezone)
    inputs = month_inputs(conn, user_id, _month_spans(rows, today), today=today, fx=fx)
    out: dict[dt.date, int] = {}
    for window, (spent_by_cat, committed_by_cat) in zip(rows, inputs, strict=True):
        month = _row_month(window)
        out[window.start] = budget_svc.netted_remaining_minor(
            {cat_id: resolve(cat_id, month.year, month.month) for cat_id in expense_cat_ids},
            spent_by_cat,
            committed_by_cat,
        )
    return out


def _flow_events(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    today: dt.date,
    end_date: dt.date,
    accounts: tuple[Account, ...],
    fx: fx_svc.FxConverter,
) -> Iterator[tuple[dt.date, Direction, int]]:
    """Yield ``(on_date, direction, base_minor)`` of income + expense occurrences after today."""
    start = today + dt.timedelta(days=1)
    acct_ccy = {a.id: a.currency for a in accounts}
    for item in recurring_svc.pending_occurrences(
        conn,
        user_id,
        fx=formula_fx(conn, user_id, fx),
        start=start,
        end=end_date + dt.timedelta(days=1),
        today=today,
        include_overdue=True,
        overdue_on=start,
        due_today_overdue=True,
    ):
        ccy = acct_ccy.get(item.account_id)
        if ccy is not None and item.direction in (Direction.INCOME, Direction.EXPENSE):
            yield item.on_date, item.direction, fx.to_base(item.amount, ccy)


def _month_flow_sums(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    today: dt.date,
    end_date: dt.date,
    accounts: tuple[Account, ...],
    fx: fx_svc.FxConverter,
    windows: Sequence[PeriodWindow] | None = None,
) -> dict[dt.date, tuple[int, int]]:
    """Sum signed income + expense events per window, in base currency.

    ``windows`` are the forecast rows (default: calendar months). Each event lands in
    exactly one window; the key is the window start (the month's first day for calendar
    rows). Returns ``{window_start: (income_base_minor, expense_base_minor)}``.
    Transits + adjustments are excluded (see MonthlyPoint docstring).
    """
    start = today + dt.timedelta(days=1)
    if start > end_date:
        return {}
    first = start.replace(day=1)
    rows = windows or following_windows(
        PeriodWindow(start=first, end=_month_offset(first, 1)),
        (),
        (end_date.year - start.year) * 12 + end_date.month - start.month + 1,
    )
    sums: dict[dt.date, list[int]] = {}  # window start -> [income, expense]
    for on_date, direction, base in _flow_events(
        conn, user_id, today=today, end_date=end_date, accounts=accounts, fx=fx
    ):
        key = next((w.start for w in rows if w.start <= on_date < w.end), None)
        if key is not None:
            sums.setdefault(key, [0, 0])[0 if direction is Direction.INCOME else 1] += base

    return {month: (bucket[0], bucket[1]) for month, bucket in sums.items()}


def _monthly_table(
    conn: sqlite3.Connection,
    user_id: int,
    fx: fx_svc.FxConverter,
    *,
    today: dt.date,
    windows: tuple[PeriodWindow, ...],
    display_timezone: str,
) -> tuple[MonthlyPoint, ...]:
    """The rows: daily projection, residual budget per window, flows, chained balances."""
    series = forecast(
        conn,
        user_id,
        fx,
        today,
        max((windows[-1].last_day - today).days, 0),
        display_timezone=display_timezone,
    )
    planned_budget_by_window = _planned_budget_per_month(
        conn,
        user_id,
        today,
        len(windows),
        fx=fx,
        windows=windows,
        display_timezone=display_timezone,
    )
    accounts = _rated_accounts(accounts_repo.list_all(conn, user_id), fx)
    if accounts:
        rows = _monthly_rows(
            conn,
            user_id,
            today=today,
            accounts=accounts,
            fx=fx,
            windows=windows,
            opening_balance=series.days[0].totals_base_minor,
            planned_budget_by_window=planned_budget_by_window,
            display_timezone=display_timezone,
        )
    else:
        rows = _zero_flow_rows(windows, planned_budget_by_window)
    return _merge_same_label_rows(rows)


def _merge_same_label_rows(rows: Sequence[MonthlyPoint]) -> tuple[MonthlyPoint, ...]:
    """Combine consecutive pay periods sharing a label month into one row (F5.5, T-MT21).

    Flows, planned budget and net are summed; the end balance is the last period's.
    """
    merged: list[MonthlyPoint] = []
    for row in rows:
        if not merged or merged[-1].month != row.month:
            merged.append(row)
            continue
        p = merged[-1]
        merged[-1] = replace(
            row,
            income_base_minor=p.income_base_minor + row.income_base_minor,
            expense_base_minor=p.expense_base_minor + row.expense_base_minor,
            planned_budget_base_minor=p.planned_budget_base_minor + row.planned_budget_base_minor,
            net_base_minor=p.net_base_minor + row.net_base_minor,
        )
    return tuple(merged)


def forecast_monthly(
    conn: sqlite3.Connection,
    user_id: int,
    fx: fx_svc.FxConverter,
    today: dt.date,
    horizon_months: int,
    *,
    display_timezone: str,
) -> MonthlySeries:
    """Pay-period aggregate projection over ``horizon_months`` rows (ADR-0043, ADR-0176).

    One row per pay period ``[payday n, payday n+1)`` from the current period on (calendar
    months without an anchor category), labelled by the month holding most of its days:
    income, expense, ``net`` and the projected period-end fortune. End balances chain from
    today's net worth (ADR-0042 overlay enabled in the daily projection); income/expense
    come from the explicit event stream only (no overlay); ``planned_budget_base_minor`` is
    the per-row residual budget. Each occurrence lands in exactly one row.
    """
    if horizon_months < 1:
        raise ValueError(f"horizon_months must be >= 1, got {horizon_months}")
    windows = pay_periods.pay_period_windows(conn, user_id, today, horizon_months)
    rows = _monthly_table(
        conn, user_id, fx, today=today, windows=windows, display_timezone=display_timezone
    )
    return MonthlySeries(
        base_currency=fx.base_currency,
        start_month=_row_month(windows[0]),
        end_month=_row_month(windows[-1]),
        months=rows,
    )


def _zero_flow_rows(
    windows: Sequence[PeriodWindow], planned_budget_by_window: dict[dt.date, int]
) -> tuple[MonthlyPoint, ...]:
    """No accounts: only the planned budget moves (all balances zero)."""
    return tuple(
        MonthlyPoint(
            month=_row_month(w),
            income_base_minor=0,
            expense_base_minor=0,
            planned_budget_base_minor=planned_budget_by_window[w.start],
            net_base_minor=-planned_budget_by_window[w.start],
            end_balance_base_minor=0,
        )
        for w in windows
    )


def _monthly_rows(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    today: dt.date,
    accounts: tuple[Account, ...],
    fx: fx_svc.FxConverter,
    windows: tuple[PeriodWindow, ...],
    opening_balance: int,
    planned_budget_by_window: dict[dt.date, int],
    display_timezone: str,
) -> tuple[MonthlyPoint, ...]:
    """Load the flow sums and the current-period totals, then chain the rows."""
    flows = _month_flow_sums(
        conn,
        user_id,
        today=today,
        end_date=windows[-1].last_day,
        accounts=accounts,
        fx=fx,
        windows=windows,
    )
    label = _row_month(windows[0])
    current_totals = _current_month_budget_totals(
        conn,
        user_id,
        today,
        base_currency=fx.base_currency,
        fiscal_year=label.year,
        fiscal_month=label.month,
        display_timezone=display_timezone,
    )
    return _chain_rows(
        windows=windows,
        opening_balance=opening_balance,
        flows=flows,
        planned_budget_by_window=planned_budget_by_window,
        current_month_totals=current_totals,
    )


def _current_row_budget(totals: budget_svc.MonthTotals) -> tuple[int, int]:
    """The current row's ``(expense, planned_budget)`` from the Budget page totals.

    ADR-0085: unbudgeted bills still leave the account. T-MT14 replaces the planned
    budget formula; this is its one call site for the current row.
    """
    return (
        totals.committed_minor + totals.unbudgeted_committed_minor,
        budget_svc.planned_budget_minor(totals.remaining_minor),
    )


def _chain_rows(
    *,
    windows: Sequence[PeriodWindow],
    opening_balance: int,
    flows: dict[dt.date, tuple[int, int]],
    planned_budget_by_window: dict[dt.date, int],
    current_month_totals: budget_svc.MonthTotals | None,
) -> tuple[MonthlyPoint, ...]:
    """One row per pay-period window; the first window is the current period.

    EOM is a running chain anchored at today's net worth, so each row
    answers "what will my balance be at the end of this row's period
    given the plan it displays?". The identity previous_EOM + Net = EOM
    is the user-visible contract.
    """
    running_balance = opening_balance
    rows: list[MonthlyPoint] = []
    for offset, window in enumerate(windows):
        income, expense = flows.get(window.start, (0, 0))
        if offset == 0 and current_month_totals is not None:
            # The current period reuses services.budget.month_summary so the
            # Forecast table lines up with the Budget page + Overview panel.
            expense, planned_budget = _current_row_budget(current_month_totals)
        else:
            planned_budget = planned_budget_by_window[window.start]
        net = income - expense - planned_budget
        running_balance += net
        rows.append(
            MonthlyPoint(
                month=_row_month(window),
                income_base_minor=income,
                expense_base_minor=expense,
                planned_budget_base_minor=planned_budget,
                net_base_minor=net,
                end_balance_base_minor=running_balance,
            )
        )
    return tuple(rows)


@dataclass(frozen=True, slots=True, kw_only=True)
class MonthlyProjectionPoint:
    """Template-friendly projection point for the Plan · Forecast chart.

    One entry per calendar month in the horizon. ``end_balance_minor`` is the
    projected end-of-month fortune; the plan router converts it to chart
    geometry. ``label`` is a short month label suitable for the x-axis.

    ADR-0056 Plan · Forecast reskin adds the per-month flow aggregates so
    the inline table beneath the chart does not need a second service call.
    All *_minor fields are in base-currency minor units.
    """

    month: dt.date
    label: str
    income_minor: int = 0
    expense_minor: int = 0
    planned_budget_minor: int = 0
    net_minor: int = 0
    end_balance_minor: int = 0


class SettingsSlice(fx_svc.HasBaseCurrency, HasDisplayTimezone, Protocol):
    """The slice of ``Settings`` the monthly forecast needs."""


def monthly_for_settings(
    conn: sqlite3.Connection,
    user_id: int,
    settings: SettingsSlice,
    today: dt.date,
    horizon_months: int,
) -> MonthlySeries:
    """:func:`forecast_monthly` with the request's cache-only converter (ADR-0139)."""
    return forecast_monthly(
        conn,
        user_id,
        fx_svc.converter_for(conn, settings, today),
        today,
        horizon_months,
        display_timezone=settings.display_timezone,
    )


def monthly_projection(
    conn: sqlite3.Connection,
    user_id: int,
    settings: SettingsSlice,
    today: dt.date,
    horizon: int = 12,
) -> tuple[MonthlyProjectionPoint, ...]:
    """Return the per-month end-of-month projection series for the Plan tab.

    Thin composer over :func:`monthly_for_settings`; reshapes the result into
    points the chart templates can consume directly (no further template-side math).
    """
    series = monthly_for_settings(conn, user_id, settings, today, horizon)
    return tuple(
        MonthlyProjectionPoint(
            month=point.month,
            label=point.month.strftime("%b %Y"),
            income_minor=point.income_base_minor,
            expense_minor=point.expense_base_minor,
            planned_budget_minor=point.planned_budget_base_minor,
            net_minor=point.net_base_minor,
            end_balance_minor=point.end_balance_base_minor,
        )
        for point in series.months
    )


__all__ = [
    "AccountBalancePoint",
    "DayPoint",
    "ForecastSeries",
    "MonthlyPoint",
    "MonthlyProjectionPoint",
    "MonthlySeries",
    "ProjectionSummary",
    "TrendDirection",
    "forecast",
    "forecast_monthly",
    "horizon_days_for_months",
    "monthly_for_settings",
    "monthly_projection",
    "normalize_horizon",
    "projection_summary",
]


class TrendDirection(StrEnum):
    """Direction of the projected change over the horizon (ADR-0147 §3, G9)."""

    UP = "up"
    DOWN = "down"
    FLAT = "flat"


@dataclass(frozen=True, slots=True)
class ProjectionSummary:
    """NOW / END / PEAK strip of the forecast tab.

    ``now_value`` is today's net worth as on Accounts (ADR-0151 section 2), not the first
    projected month end. ``delta_minor`` is the non-negative magnitude of
    ``last projected end - now`` in base currency minor units and
    ``delta_direction`` carries the sign (ADR-0147 §3, ADR-0148);
    ``months`` is the horizon length shown as "over N months".
    The balances themselves stay signed, as in the rest of this module.
    """

    now_value: int
    end_point: MonthlyProjectionPoint
    peak_point: MonthlyProjectionPoint
    delta_minor: int
    delta_direction: TrendDirection
    months: int


def _trend_direction(change: int) -> TrendDirection:
    if change > 0:
        return TrendDirection.UP
    if change < 0:
        return TrendDirection.DOWN
    return TrendDirection.FLAT


def projection_summary(
    projection: tuple[MonthlyProjectionPoint, ...], *, now_value: int
) -> ProjectionSummary | None:
    """Return the summary strip, or ``None`` when empty; ``now_value`` is today's net worth."""
    if not projection:
        return None
    change = projection[-1].end_balance_minor - now_value
    return ProjectionSummary(
        now_value=now_value,
        end_point=projection[-1],
        peak_point=max(projection, key=lambda p: p.end_balance_minor),
        delta_minor=abs(change),
        delta_direction=_trend_direction(change),
        months=len(projection),
    )


_DEFAULT_HORIZON_MONTHS = 12


def normalize_horizon(raw: str | None, choices: tuple[int, ...]) -> int:
    """Return the requested forecast horizon when it is one of ``choices``, else 12 months."""
    if raw is None or not raw.isdigit() or int(raw) not in choices:
        return _DEFAULT_HORIZON_MONTHS
    return int(raw)
