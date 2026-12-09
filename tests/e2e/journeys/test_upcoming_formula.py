"""Ledger > Upcoming: expand a formula row to see its derivation (T-LU24)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World, days_from_today
from tests.ui_map import ledger
from tests.ui_map.locator import by_testid

pytestmark = pytest.mark.e2e

UPCOMING = "/ledger?view=upcoming&all=1"


def test_expand_a_formula_row_shows_the_derivation(world: World) -> None:
    account = world.account()
    salary = world.category("Salary", "income")
    savings = world.category("Savings", "expense")
    world.rule(account, salary, "1000.00", "salary-rule", start=days_from_today(2))
    world.post(
        "/recurring",
        {
            "cadence": "monthly",
            "start_date": days_from_today(2),
            "category_id": str(savings),
            "account_id": str(account),
            "amount_source": "formula",
            "terms[0][sign]": "+",
            "terms[0][coefficient_percent]": "10",
            "terms[0][source_category_ids]": str(salary),
            "default_description": "savings-rule",
        },
    )
    rule = int(
        world.scalar("SELECT id FROM recurring_rules WHERE default_description = 'savings-rule'")
    )
    world.goto(UPCOMING)
    toggle = world.find(ledger.formula_toggle(rule)).first
    expect(toggle).to_have_attribute("aria-expanded", "false")
    toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    derivation = world.find(by_testid("formula-derivation")).first
    expect(derivation).to_be_visible()
    expect(derivation).to_contain_text("100.00")
