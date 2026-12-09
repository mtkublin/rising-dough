"""Forecast budget overlay (ADR-0042, T-Q242 split from ``forecast.py``): synthetic events."""

from __future__ import annotations

import datetime as dt
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from budget_planner.domain.enums import Direction
from budget_planner.domain.money import round_div
from budget_planner.domain.periods import PeriodWindow, window_label_month
from budget_planner.domain.transactions import Transaction, TransactionFilter
from budget_planner.repositories import transactions as transactions_repo
from budget_planner.services import (
    budget as budget_svc,
    budget_batch,
    categories as categories_svc,
    fx as fx_svc,
    pay_periods,
)
from budget_planner.services.forecast_events import CashEvent

_MONTHS_IN_YEAR = 12


@dataclass(frozen=True, slots=True)
class MonthSpan:
    """One budget month: spend window ``[month_start, min(today, month_end)]``, commit window."""

    month_start: dt.date
    window_start: dt.date
    month_end: dt.date
    include_overdue: bool


def _spent_per_span(
    conn: sqlite3.Connection,
    user_id: int,
    spans: Sequence[MonthSpan],
    *,
    today: dt.date,
    base_of: Callable[[Transaction], int],
) -> list[dict[int, int]]:
    """Base-currency expense per category in each span's ``[month_start, min(today, month_end)]``.

    Each transaction converts at its own date's cached rate, like the budget (ADR-0006, Q-008).
    """
    cutoffs = [min(today, sp.month_end) for sp in spans]
    spent: list[dict[int, int]] = [{} for _ in spans]
    live = [(sp, c) for sp, c in zip(spans, cutoffs, strict=True) if c >= sp.month_start]
    if not live:
        return spent
    rows = transactions_repo.list_filtered(
        conn,
        user_id,
        TransactionFilter(
            live_accounts_only=True,
            date_from=min(sp.month_start for sp, _ in live),
            date_to=max(c for _, c in live),
            directions=(Direction.EXPENSE,),
        ),
    )
    for row in rows:
        for bucket, sp, cutoff in zip(spent, spans, cutoffs, strict=True):
            if sp.month_start <= row.operation_date <= cutoff:
                bucket[row.category_id] = bucket.get(row.category_id, 0) + base_of(row)
    return spent


def month_inputs(
    conn: sqlite3.Connection,
    user_id: int,
    spans: Sequence[MonthSpan],
    *,
    today: dt.date,
    fx: fx_svc.FxConverter,
) -> list[tuple[dict[int, int], dict[int, int]]]:
    """Per span ``(spent_by_category, committed_by_category)`` with O(1) queries (T-Q234).

    Spent is actual expense in ``[month_start, min(today, month_end)]`` (one transaction
    query bucketed per span); committed is unpromoted planned + active recurring expense
    in ``[window_start, month_end]`` (one expansion, ADR-0087 dedup via the budget owner).
    """
    if not spans:
        return []
    spent = _spent_per_span(
        conn,
        user_id,
        spans,
        today=today,
        base_of=fx_svc.txn_base_of(
            fx, fx_svc.currency_by_account(conn, user_id), skip_unconvertible=True
        ),
    )
    committed = budget_batch.committed_by_category_windows(
        conn,
        user_id,
        windows=[
            budget_batch.CommitWindow(
                start=sp.window_start,
                end=sp.month_end + dt.timedelta(days=1),
                include_overdue=sp.include_overdue,
            )
            for sp in spans
        ],
        today=today,
        base_currency=fx.base_currency,
        skip_unconvertible=True,
    )
    return list(zip(spent, committed, strict=True))


def distribute_overlay(
    *,
    unaccounted_minor: int,
    window_start: dt.date,
    window_end_inclusive: dt.date,
    account_id: int,
) -> list[CashEvent]:
    """Spread ``unaccounted_minor`` evenly as expense events, residual on last day.

    Per-day amount via ``round_div`` (ties to even); the final day absorbs any
    rounding delta so the window sum equals ``unaccounted_minor`` exactly.
    Zero-amount days are omitted. Caller guarantees ``unaccounted_minor > 0``
    and ``window_end_inclusive >= window_start``.
    """
    day_count = (window_end_inclusive - window_start).days + 1
    per_day_minor = round_div(unaccounted_minor, day_count)
    distributed_before_last = per_day_minor * (day_count - 1)
    last_day_minor = unaccounted_minor - distributed_before_last

    events: list[CashEvent] = []
    for i in range(day_count):
        amt = last_day_minor if i == day_count - 1 else per_day_minor
        if amt == 0:
            continue
        events.append(
            CashEvent(
                on_date=window_start + dt.timedelta(days=i),
                account_id=account_id,
                amount_minor=-amt,
            )
        )
    return events


@dataclass(frozen=True, slots=True)
class OverlayMonth:
    """One pay period the budget overlay touches, labelled by its budget month (F5.5)."""

    year: int
    month: int
    span: MonthSpan
    window_end: dt.date


def overlay_months(
    event_start: dt.date, end_date: dt.date, windows: Sequence[PeriodWindow]
) -> list[OverlayMonth]:
    """Clip the pay-period ``windows`` to ``[event_start, end_date]`` (F5.2b).

    The spend window starts at the period start; the commit window at the first event day.
    """
    out: list[OverlayMonth] = []
    for window in windows:
        window_start = max(event_start, window.start)
        window_end = min(end_date, window.last_day)
        if window_start <= window_end:
            year, month = window_label_month(window)
            span = MonthSpan(
                window.start, window_start, window.last_day, window_start == event_start
            )
            out.append(OverlayMonth(year, month, span, window_end))
    return out


def _windows_to(
    conn: sqlite3.Connection, user_id: int, today: dt.date, end_date: dt.date
) -> tuple[PeriodWindow, ...]:
    """Pay-period windows from today's period until one ends after ``end_date``."""
    count = (end_date.year - today.year) * _MONTHS_IN_YEAR + end_date.month - today.month + 2
    windows = pay_periods.pay_period_windows(conn, user_id, today, count)
    while windows[-1].end <= end_date:  # short cadences (biweekly paydays) need more windows
        count *= 2
        windows = pay_periods.pay_period_windows(conn, user_id, today, count)
    return windows


def collect_budget_overlay(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    today: dt.date,
    end_date: dt.date,
    primary_account_id: int,
    fx: fx_svc.FxConverter,
    display_timezone: str,
) -> list[CashEvent]:
    """Return synthetic expense events for the per-pay-period netted unaccounted budget.

    One total per pay period (``budget_svc.netted_remaining_minor``), the same rule as the rows;
    calendar months when there is no anchor category (F5.2b).

    A category archived in or before a month adds nothing for it (ADR-0136, T-Q279).
    """
    event_start = today + dt.timedelta(days=1)
    if event_start > end_date:
        return []

    expense_cat_ids = categories_svc.expense_category_ids(conn, user_id)
    if not expense_cat_ids:
        return []

    resolve = budget_batch.budget_resolver(conn, user_id, display_timezone=display_timezone)
    months = overlay_months(event_start, end_date, _windows_to(conn, user_id, today, end_date))
    inputs = month_inputs(conn, user_id, [m.span for m in months], today=today, fx=fx)

    events: list[CashEvent] = []
    for month, (spent_by_cat, committed_by_cat) in zip(months, inputs, strict=True):
        unaccounted = budget_svc.netted_remaining_minor(
            {cat_id: resolve(cat_id, month.year, month.month) for cat_id in expense_cat_ids},
            spent_by_cat,
            committed_by_cat,
        )
        if unaccounted > 0:
            events.extend(
                distribute_overlay(
                    unaccounted_minor=unaccounted,
                    window_start=month.span.window_start,
                    window_end_inclusive=month.window_end,
                    account_id=primary_account_id,
                )
            )

    return events
