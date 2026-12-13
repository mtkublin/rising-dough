"""Closed-period budget reads of the starter (requirements S1.4): one read per source.

Categories, the batch budget resolver and the baselines are read once for every period of a
walk, and the expenses of all windows in one query, so the statement count does not follow the
number of closed periods (T-MT84).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from budget_planner.domain import starter_events as events
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.periods import PeriodWindow, window_label_month
from budget_planner.domain.starter import FeedEvent
from budget_planner.domain.transactions import Transaction, TransactionFilter
from budget_planner.repositories import (
    budget_baselines as baselines_repo,
    transactions as transactions_repo,
)
from budget_planner.services import aggregates, budget_batch, categories as categories_svc


@dataclass(frozen=True, slots=True)
class BudgetData:
    """Categories, resolver and baselines of the user, each read once for a period walk."""

    categories: tuple[Category, ...]
    resolve: Callable[[int, int, int], int | None]
    baselines: Mapping[tuple[int, int, int], int]
    display_timezone: str


def budget_data(conn: sqlite3.Connection, user_id: int, display_timezone: str) -> BudgetData:
    return BudgetData(
        categories=tuple(categories_svc.expense_categories(conn, user_id)),
        resolve=budget_batch.budget_resolver(conn, user_id, display_timezone=display_timezone),
        baselines={
            (b.year, b.month, b.category_id): b.amount
            for b in baselines_repo.list_all(conn, user_id)
        },
        display_timezone=display_timezone,
    )


def _month_caps(
    data: BudgetData, year: int, month: int, spent: Mapping[int, int]
) -> list[events.CategoryCap]:
    return [
        events.CategoryCap(
            final_minor=data.resolve(cat.id, year, month) or 0,
            baseline_minor=data.baselines.get((year, month, cat.id)),
            spent_minor=spent.get(cat.id, 0),
        )
        for cat in data.categories
        if categories_svc.reserves_budget(cat, year, month, display_timezone=data.display_timezone)
    ]


def spent_by_window(
    conn: sqlite3.Connection,
    user_id: int,
    windows: Sequence[PeriodWindow],
    to_base: Callable[[Transaction], int],
) -> list[dict[int, int]]:
    """Base-currency expense per category for each window, from one read over their span."""
    if not windows:
        return []
    txns = transactions_repo.list_filtered(
        conn,
        user_id,
        TransactionFilter(
            live_accounts_only=True,
            date_from=windows[0].start,
            date_to=windows[-1].last_day,
            directions=(Direction.EXPENSE,),
        ),
    )
    return [
        aggregates.sum_by_category(
            [x for x in txns if w.start <= x.operation_date <= w.last_day], to_base
        )
        for w in windows
    ]


def window_budget_event(
    data: BudgetData, window: PeriodWindow, spent: Mapping[int, int], covered: frozenset[date]
) -> FeedEvent | None:
    """The within-budget event of one closed period, ``None`` when not met (S1.4)."""
    year, month = window_label_month(window)
    caps = _month_caps(data, year, month, spent)
    return events.within_budget_event(
        caps, sum(spent.values()), covered, window.start, window.last_day
    )
