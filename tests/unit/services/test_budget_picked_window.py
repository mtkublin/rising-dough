"""Plan · budget spent for a picked month sums the displayed pay-period window (T-MT39, F4.6a)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.clock import DEFAULT_DISPLAY_TIMEZONE
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets,
    categories as categories_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.repositories._unaudited import set_next_due
from budget_planner.services import (
    analytics as analytics_svc,
    budget as bs,
    fx as fx_svc,
    pay_periods,
    preferences,
)

USER_ID = 1
OTHER_ID = 2
TODAY = date(2026, 12, 9)
SETTINGS = Settings(_env_file=None, base_currency="PLN")


def _spend(
    conn: sqlite3.Connection, user: int, *, account: int, category: int, day: date, amount: int
) -> None:
    transactions_repo.create(
        conn,
        user,
        NewTransaction(operation_date=day, category_id=category, account_id=account, amount=amount),
    )


@pytest.fixture
def world(conn: sqlite3.Connection) -> None:
    """Payday on the 25th; expenses either side of the 25th; user 2 inside every window."""
    acc = accounts_repo.create(
        conn, USER_ID, NewAccount(name="Main", currency="PLN", opening_balance=0)
    )
    sal = categories_repo.create(
        conn, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
    )
    food = categories_repo.create(
        conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    rule = recurring_repo.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 7, 25),
            category_id=sal.id,
            account_id=acc.id,
            default_amount=1,
            day_of_month=25,
        ),
    )
    set_next_due(conn, USER_ID, rule.id, next_due=date(2026, 12, 25), last_promoted_date=None)
    preferences.set_income_anchor_category_id(conn, USER_ID, sal.id)
    budgets.set_default(conn, USER_ID, NewBudgetDefault(category_id=food.id, amount=10_000))
    for day, amount in (
        (date(2026, 10, 24), 7),
        (date(2026, 10, 25), 50),
        (date(2026, 11, 24), 100),
        (date(2026, 11, 25), 200),
        (date(2027, 1, 24), 5),
        (date(2027, 1, 25), 70),
        (date(2027, 2, 24), 11),
        (date(2027, 2, 25), 13),
    ):
        _spend(conn, USER_ID, account=acc.id, category=food.id, day=day, amount=amount)
    conn.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
        (OTHER_ID, "other", "other@example.test", "x"),
    )
    other_acc = accounts_repo.create(
        conn, OTHER_ID, NewAccount(name="Theirs", currency="PLN", opening_balance=0)
    )
    other_cat = categories_repo.create(
        conn, OTHER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    for day in (date(2026, 10, 30), date(2027, 1, 30)):
        _spend(conn, OTHER_ID, account=other_acc.id, category=other_cat.id, day=day, amount=9_999)


def _picked(conn: sqlite3.Connection, year: int, month: int) -> pay_periods.PickerMonth:
    return pay_periods.resolve_picker_month(
        conn, USER_ID, TODAY, year_raw=str(year), month_raw=str(month)
    )


def _budget_spent(conn: sqlite3.Connection, year: int, month: int) -> int:
    summary = bs.month_summary_for_picker(
        conn,
        USER_ID,
        _picked(conn, year, month),
        TODAY,
        base_currency="PLN",
        display_timezone=DEFAULT_DISPLAY_TIMEZONE,
    )
    return summary.totals.spent_minor


def _analytics_hero(conn: sqlite3.Connection, year: int, month: int) -> int:
    start, end = analytics_svc.month_window(conn, USER_ID, TODAY, _picked(conn, year, month))
    bundle = analytics_svc.bundle(
        conn,
        USER_ID,
        fx_svc.converter_for(conn, SETTINGS, TODAY),
        today=TODAY,
        period="month",
        month_range=(start, end),
    )
    return analytics_svc.spend_total_minor(bundle)


def test_picked_past_month_budget_spent_sums_the_anchor_window(
    conn: sqlite3.Connection, world: None
) -> None:
    assert _budget_spent(conn, 2026, 10) == 50 + 100  # 25 Oct .. 24 Nov, not calendar October
    assert _budget_spent(conn, 2026, 10) == _analytics_hero(conn, 2026, 10)


def test_picked_future_month_budget_spent_sums_the_anchor_window(
    conn: sqlite3.Connection, world: None
) -> None:
    assert _budget_spent(conn, 2027, 1) == 70 + 11  # 25 Jan .. 24 Feb
    assert _budget_spent(conn, 2027, 1) == _analytics_hero(conn, 2027, 1)


def test_without_an_anchor_the_picked_month_is_the_calendar_month(
    conn: sqlite3.Connection, world: None
) -> None:
    preferences.set_income_anchor_category_id(conn, USER_ID, None)
    assert _budget_spent(conn, 2026, 10) == 7 + 50
    assert _budget_spent(conn, 2026, 10) == _analytics_hero(conn, 2026, 10)


def test_picked_month_window_helper_is_half_open_anchor_window(
    conn: sqlite3.Connection, world: None
) -> None:
    window = pay_periods.picked_month_window(conn, USER_ID, _picked(conn, 2026, 10))
    assert (window.start, window.end) == (date(2026, 10, 25), date(2026, 11, 25))
