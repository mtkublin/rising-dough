"""Plan · analytics "month" range follows the pay-period window (T-MT06, requirements F4.6)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.repositories._unaudited import set_next_due
from budget_planner.services import (
    analytics as analytics_svc,
    fx as fx_svc,
    pay_periods,
    preferences,
)
from budget_planner.web import ledger_data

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
def world(conn: sqlite3.Connection) -> dict[str, int]:
    """Payday on the 25th; expenses either side of 25 Nov and 25 Dec; user 2 inside the window."""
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
    _spend(
        conn, USER_ID, account=acc.id, category=sal.id, day=date(2026, 11, 25), amount=1
    )  # landed payday: period start
    for day, amount in (
        (date(2026, 10, 25), 50),
        (date(2026, 11, 24), 100),
        (date(2026, 11, 25), 200),
        (date(2026, 12, 9), 300),
        (date(2026, 12, 24), 400),
        (date(2026, 12, 25), 500),
        (date(2027, 1, 25), 70),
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
    _spend(
        conn,
        OTHER_ID,
        account=other_acc.id,
        category=other_cat.id,
        day=date(2026, 12, 10),
        amount=9_999,
    )
    return {"food": food.id}


def _hero(conn: sqlite3.Connection, year: int, month: int) -> tuple[int, date, date]:
    picked = pay_periods.resolve_picker_month(
        conn, USER_ID, TODAY, year_raw=str(year), month_raw=str(month)
    )
    start, end = analytics_svc.month_window(conn, USER_ID, TODAY, picked)
    bundle = analytics_svc.bundle(
        conn,
        USER_ID,
        fx_svc.converter_for(conn, SETTINGS, TODAY),
        today=TODAY,
        period="month",
        month_range=(start, end),
    )
    assert (bundle.period_start, bundle.period_end) == (start, end)
    return analytics_svc.spend_total_minor(bundle), start, end


def test_current_cycle_hero_equals_the_ledger_actual_hero(
    conn: sqlite3.Connection, world: dict[str, int]
) -> None:
    total, start, end = _hero(conn, 2026, 12)
    assert (start, end) == (date(2026, 11, 25), date(2026, 12, 24))
    assert total == 200 + 300 + 400
    assert ledger_data.period_spent_minor(conn, USER_ID, SETTINGS, TODAY) == total


def test_picked_past_month_uses_the_anchor_day_window(
    conn: sqlite3.Connection, world: dict[str, int]
) -> None:
    total, start, end = _hero(conn, 2026, 10)
    assert (start, end) == (date(2026, 10, 25), date(2026, 11, 24))
    assert total == 50 + 100


def test_picked_future_month_uses_the_anchor_day_window(
    conn: sqlite3.Connection, world: dict[str, int]
) -> None:
    total, start, end = _hero(conn, 2027, 1)
    assert (start, end) == (date(2027, 1, 25), date(2027, 2, 24))
    assert total == 70


def test_other_users_rows_are_absent(conn: sqlite3.Connection, world: dict[str, int]) -> None:
    total, _, _ = _hero(conn, 2026, 12)
    assert total == 900  # user 2's 9_999 on 10 Dec sits inside the window and is not counted


def test_without_an_anchor_the_month_is_the_calendar_month(
    conn: sqlite3.Connection, world: dict[str, int]
) -> None:
    preferences.set_income_anchor_category_id(conn, USER_ID, None)
    total, start, end = _hero(conn, 2026, 12)
    assert (start, end) == (date(2026, 12, 1), date(2026, 12, 31))
    assert total == 300 + 400 + 500
    assert ledger_data.period_spent_minor(conn, USER_ID, SETTINGS, TODAY) == total
