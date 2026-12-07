"""T-MT11b: Plan · Forecast rows are pay periods on payday (ADR-0175, F5.5)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, time

import pytest
from bs4 import Tag
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.preferences import PREF_INCOME_ANCHOR_CATEGORY_ID
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    planned as planned_repo,
    preferences as preferences_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from tests.ui_map import _html, plan_forecast
from tests.ui_map.locator import role

USER_ID = 1
PAYDAY = date(2026, 12, 7)  # the frozen "today": the salary rule is due and still pending
NOV_PAYDAY = date(2026, 11, 7)


@pytest.fixture
def payday_clock() -> Iterator[None]:
    """Pin the app clock to payday before the session cookie is issued (listed first)."""
    with clock.frozen(datetime.combine(PAYDAY, time(12), tzinfo=UTC)):
        yield


@pytest.fixture
def world(_migrated: Settings) -> None:
    """Checking 10,000.00, food budget 3,000.00, salary 5,000.00 due today (pending)."""
    conn = get_connection(_migrated)
    try:
        checking = accounts_repo.create(
            conn, USER_ID, NewAccount(name="Checking", currency="PLN", opening_balance=1_000_000)
        ).id
        food = categories_repo.create(
            conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
        ).id
        other = categories_repo.create(
            conn, USER_ID, NewCategory(name="Other", direction=Direction.EXPENSE)
        ).id
        salary = categories_repo.create(
            conn, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
        ).id
        budgets_repo.set_default(conn, USER_ID, NewBudgetDefault(category_id=food, amount=300_000))
        preferences_repo.upsert(conn, USER_ID, PREF_INCOME_ANCHOR_CATEGORY_ID, str(salary))
        rule = recurring_repo.create_rule(
            conn,
            USER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=date(2026, 1, 7),
                category_id=salary,
                account_id=checking,
                default_amount=500_000,
                default_description="payroll",
            ),
        )
        recurring_repo.update_rule(conn, USER_ID, rule.id, PatchRecurringRule(next_due=PAYDAY))
        transactions_repo.create(
            conn,
            USER_ID,
            NewTransaction(
                operation_date=NOV_PAYDAY,
                category_id=salary,
                account_id=checking,
                amount=500_000,
                promoted_from_recurring_rule_id=rule.id,
                promoted_from_recurring_date=NOV_PAYDAY,
            ),
        )
        for cat, on, amount in (
            (other, date(2026, 12, 15), 20_000),
            (other, date(2027, 1, 3), 50_000),
            (food, date(2027, 1, 20), 30_000),
            (other, date(2027, 2, 10), 40_000),
        ):
            planned_repo.create(
                conn,
                USER_ID,
                NewPlannedTransaction(
                    operation_date=on, category_id=cat, account_id=checking, amount=amount
                ),
            )
    finally:
        conn.close()


def _cells(row: Tag) -> list[str]:
    return _html.texts(row, role("cell"))


def test_forecast_tab_on_payday_starts_at_the_new_period(
    payday_clock: None, client: TestClient, world: None
) -> None:
    r = client.get("/plan?tab=forecast&horizon=6")
    assert r.status_code == 200
    rows = _html.resolve(r.text, plan_forecast.rows)[1:]  # [0] is the header row
    # Dec 7 - Jan 6, Jan 7 - Feb 6, Feb 7 - Mar 6: no November (closed period) row.
    assert [row["data-month"] for row in rows[:3]] == ["2026-12-01", "2027-01-01", "2027-02-01"]
    assert _html.texts(rows[0], role("columnheader")) == ["Dec 2026"]
    cells = [_cells(row) for row in rows[:3]]
    # [income, expense, planned budget, net, end balance]: the Jan 3 item is counted once, in the
    # December period; 10,000.00 + Nov salary 5,000.00 opening.
    assert [(c[0], c[1], c[2], c[4]) for c in cells] == [
        ("5,000.00 PLN", "700.00 PLN", "3,000.00 PLN", "16,300.00 PLN"),
        ("5,000.00 PLN", "300.00 PLN", "2,700.00 PLN", "18,300.00 PLN"),
        ("5,000.00 PLN", "400.00 PLN", "3,000.00 PLN", "19,900.00 PLN"),
    ]


@pytest.fixture
def over_committed_world(_migrated: Settings, world: None) -> None:
    """Food budget 1,000.00, rent budget 2,000.00 with a 2,500.00 rent rule on the 15th."""
    conn = get_connection(_migrated)
    try:
        cats = {c.name: c.id for c in categories_repo.list_all(conn, USER_ID)}
        accts = accounts_repo.list_all(conn, USER_ID)
        rent = categories_repo.create(
            conn, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
        ).id
        budgets_repo.set_default(
            conn, USER_ID, NewBudgetDefault(category_id=cats["Food"], amount=100_000)
        )
        budgets_repo.set_default(conn, USER_ID, NewBudgetDefault(category_id=rent, amount=200_000))
        recurring_repo.create_rule(
            conn,
            USER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=date(2026, 12, 15),
                category_id=rent,
                account_id=accts[0].id,
                default_amount=250_000,
                default_description="rent",
            ),
        )
    finally:
        conn.close()


def test_forecast_tab_planned_budget_is_netted_on_every_row(
    payday_clock: None, client: TestClient, over_committed_world: None
) -> None:
    r = client.get("/plan?tab=forecast&horizon=6")
    assert r.status_code == 200
    rows = _html.resolve(r.text, plan_forecast.rows)[1:]
    cells = [_cells(row) for row in rows[:2]]
    # Dec period: food 1,000 + rent 2,000 - rent rule 2,500 committed on the 15th = 500.00;
    # expenses 2,500 rent + 200 + 500 unbudgeted "other" (Dec 15, Jan 3).
    # Jan period: food 1,000 - 300 committed (Jan 20) + rent 2,000 - 2,500 (Jan 15) = 200.00
    # netted (the per-category floor gave 700.00); expenses 300 + 2,500.
    assert [(c[1], c[2]) for c in cells] == [
        ("3,200.00 PLN", "500.00 PLN"),
        ("2,800.00 PLN", "200.00 PLN"),
    ]
