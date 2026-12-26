"""E2E: the v2 step cards of the guide (#778, spec docs/design/specs/guide-rework.md).

Step 5 (moving money) with one account is unavailable and offers `add an account` and
`skip`; step 7 (when your period starts) offers `keep calendar months` and `start on payday`,
and keeping calendar months records the step and moves on to the bill. The page fixture serves
the prod CSP and fails on any violation.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.e2e.forms import wait_for_htmx
from tests.ui_map import accounts, entries, guide, rd_shell
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

# the seeded account and categories tick steps 1 and 3, so a run opens on step 2
TRANSFER_SKIPS = 3  # accounts_tour -> categories, entry, transfer
ANCHOR_SKIPS = 5  # ... pay, anchor
TRANSFER_BODY = "Moving money needs two accounts in the same currency. You have one account."
ANCHOR_PREF = "SELECT COUNT(*) FROM user_preferences WHERE key = 'income_anchor_category_id'"


def _seed(base_url: str, page: Page) -> None:
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    for name, direction in (("Salary", "income"), ("Groceries", "expense")):
        assert page.request.post(
            f"{base_url}/categories", form={"name": name, "direction": direction}
        ).ok


def _salary_rule(base_url: str, page: Page, db_path: Path) -> None:
    salary = db_probe.scalar(db_path, "SELECT id FROM categories WHERE name = 'Salary'")
    account = db_probe.scalar(db_path, "SELECT id FROM accounts WHERE name = 'Checking'")
    assert page.request.post(
        f"{base_url}/recurring",
        form={
            "cadence": "monthly",
            "start_date": "2026-11-07",
            "category_id": str(salary),
            "account_id": str(account),
            "default_amount": "8500.00",
            "default_description": "Salary",
        },
    ).ok


def _on_step(base_url: str, page: Page, *, skips: int, path: str, step: str) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}{path}")
    expect(to_playwright(page, guide.card)).to_have_attribute("data-guide-step", step)
    wait_for_htmx(page)


def test_moving_money_with_one_account_is_unavailable_and_add_an_account_opens_the_dialog(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _db_path = live_server
    _seed(base_url, page)
    _on_step(base_url, page, skips=TRANSFER_SKIPS, path="/ledger", step="transfer")
    card = to_playwright(page, guide.card)
    expect(card.get_by_text(TRANSFER_BODY, exact=True)).to_be_visible()
    expect(to_playwright(page, guide.card_action("skip"))).to_be_visible()
    add = to_playwright(page, guide.card_link("add an account"))
    expect(add).to_be_visible()
    add.click()
    expect(to_playwright(page, accounts.new_dialog)).to_be_visible()
    assert page.url == f"{base_url}/ledger"


def test_keeping_calendar_months_records_step_7_and_moves_to_the_bill(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _seed(base_url, page)
    _salary_rule(base_url, page, db_path)
    _on_step(base_url, page, skips=ANCHOR_SKIPS, path="/ledger?view=upcoming", step="anchor")
    expect(to_playwright(page, guide.card_action("start on payday"))).to_be_visible()
    to_playwright(page, guide.card_action("keep calendar months")).click()
    expect(to_playwright(page, guide.card)).to_have_attribute("data-guide-step", "bill")
    done = "SELECT status FROM guide_steps WHERE step = 'anchor'"
    assert db_probe.scalar(db_path, done) == "done"
    assert db_probe.scalar(db_path, ANCHOR_PREF) == 0  # calendar months set no anchor


def test_the_transfer_dialog_rings_the_happened_tab_and_the_category_field(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _db_path = live_server
    _seed(base_url, page)
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Savings", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    _on_step(base_url, page, skips=TRANSFER_SKIPS, path="/ledger", step="transfer")
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    ring = re.compile(r"\brd-guide-ring\b")
    expect(to_playwright(page, entries.tab_happened)).to_have_class(ring)
    expect(to_playwright(page, entries.category_slot)).to_have_class(ring)
