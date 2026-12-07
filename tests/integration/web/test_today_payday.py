"""/today on the payday with the salary still unpromoted (T-MT11, ADR-0176, F4.6a)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.preferences import PREF_INCOME_ANCHOR_CATEGORY_ID
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    preferences as preferences_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from tests.ui_map import _html, today as today_ui

USER_ID = 1
PAYDAY = date(2026, 11, 21)
BUDGET_MINOR = 300_000  # 30 days to 21 Dec -> 10_000 a day


@pytest.fixture(autouse=True)
def _pin_payday_today() -> Iterator[None]:
    """Pin "today" to the payday, whatever BUDGET_TEST_NOW (CI shifted clock) says."""
    with clock.frozen(datetime(PAYDAY.year, PAYDAY.month, PAYDAY.day, 12, tzinfo=UTC)):
        yield


def test_payday_with_unpromoted_salary_shows_the_new_period(
    client: TestClient, _migrated: Settings
) -> None:
    conn = get_connection(_migrated)
    try:
        assert clock.today_local(_migrated) == PAYDAY
        account = accounts_repo.create(
            conn, USER_ID, NewAccount(name="Checking", currency="PLN", opening_balance=0)
        )
        food = categories_repo.create(
            conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
        )
        salary = categories_repo.create(
            conn, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
        )
        budgets_repo.set_default(
            conn, USER_ID, NewBudgetDefault(category_id=food.id, amount=BUDGET_MINOR)
        )
        preferences_repo.upsert(conn, USER_ID, PREF_INCOME_ANCHOR_CATEGORY_ID, str(salary.id))
        rule = recurring_repo.create_rule(
            conn,
            USER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=date(2026, 1, 21),
                category_id=salary.id,
                account_id=account.id,
                default_amount=500_000,
                default_description="payroll",
            ),
        )
        recurring_repo.update_rule(conn, USER_ID, rule.id, PatchRecurringRule(next_due=PAYDAY))
        transactions_repo.create(
            conn,
            USER_ID,
            NewTransaction(
                operation_date=date(2026, 10, 21),
                category_id=salary.id,
                account_id=account.id,
                amount=500_000,
                promoted_from_recurring_rule_id=rule.id,
                promoted_from_recurring_date=date(2026, 10, 21),
            ),
        )
    finally:
        conn.close()

    html = client.get("/today").text

    env = cast(Any, client.app).state.jinja_env
    assert _html.text_of(html, today_ui.hero_per_day) == env.filters["money_num"](10_000, "PLN")
    hero = _html.text_of(html, today_ui.hero)
    assert "30 days until next income (Salary, 21 dec)" in hero
    page = _html.page_text(html)
    assert "PERIOD · 21 NOV → 21 DEC · DAY 1 OF 30" in page
