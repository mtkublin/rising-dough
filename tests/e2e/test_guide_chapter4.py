"""E2E: guide chapter 4, steps 7 to 9 (#347, ADR-0192, docs/design/guide).

Step 7: the ring on `[ new entry ]`, a real happened entry ticking the step and the ledger tour
slots. Step 8: a real planned entry ticking only its own step. Step 9: the ring on `+ new rule`,
the repeats kind preselected, a real expense rule ticking the step, the cancelled line. The page
fixture serves the prod CSP and fails on any violation.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.e2e.forms import wait_for_htmx
from tests.e2e.ui_actions import choose_account, choose_category, fill_stable, save_entry
from tests.ui_map import entries, ledger, plan_rules, rd_shell
from tests.ui_map.locator import by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
RING = re.compile(r"\brd-guide-ring\b")
ACTUAL_TAB = role("link", re.compile(r"^actual"))
NEW_RULE = role("link", "+ new rule", exact=True)
DONE_STEPS = "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE status = 'done'"
RULE_CANCELLED = (
    "No repeating payment yet. The dialog's closed, nothing was saved. "
    "Press + new rule when you're ready."
)


def _on_step(base_url: str, page: Page, *, skips: int, path: str, step: str) -> None:
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    for name, direction in (("Groceries", "expense"), ("Rent", "expense")):
        assert page.request.post(
            f"{base_url}/categories", form={"name": name, "direction": direction}
        ).ok
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}{path}")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", step)
    wait_for_htmx(page)


def test_a_happened_entry_ticks_step_7_and_the_ledger_tour_shows_its_slots(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=6, path="/ledger", step="entry")
    button = to_playwright(page, rd_shell.new_entry)
    expect(button).to_have_class(RING)
    button.click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    expect(page.get_by_text("Minus means money out. The date defaults to today.")).to_be_visible()

    choose_category(page, "Groceries")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "86.40")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Biedronka")
    save_entry(page, "happened")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)

    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text("First entry · Levi's fed")
    assert ("entry", "done", 1) in db_probe.rows(db_path, DONE_STEPS)
    assert db_probe.rows(db_path, "SELECT amount, description FROM transactions") == [
        (8640, "Biedronka")
    ]
    entry = ledger.row(db_probe.txn_id(db_path, "Biedronka"))
    expect(to_playwright(page, ACTUAL_TAB)).to_have_attribute("data-guide-pin", "1")
    expect(to_playwright(page, entry)).to_have_attribute("data-guide-pin", "2")
    menu = ledger.row_menu(db_probe.txn_id(db_path, "Biedronka"))
    expect(to_playwright(page, menu)).to_have_attribute("data-guide-pin", "3")


def test_a_planned_entry_ticks_step_8_and_not_step_7(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=7, path="/ledger?view=upcoming", step="planned")
    button = to_playwright(page, rd_shell.new_entry)
    expect(button).to_have_class(RING)
    button.click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    to_playwright(page, entries.tab_planned).click()
    expect(to_playwright(page, entries.tab_planned)).to_have_attribute("aria-current", "page")
    expect(page.get_by_text("Planned is for something you know is coming, once:")).to_be_visible()

    choose_category(page, "Groceries")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "180.00")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Birthday dinner")
    save_entry(page, "planned")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)

    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text("Planned ahead · Levi's fed")
    done = db_probe.rows(db_path, DONE_STEPS)
    assert ("planned", "done", 1) in done
    assert [row[0] for row in done if row[0] == "entry"] == []
    assert db_probe.rows(db_path, "SELECT amount, description FROM planned_transactions") == [
        (18000, "Birthday dinner")
    ]


def test_a_repeating_expense_ticks_step_9_and_the_rules_tour_shows_its_slots(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=8, path="/plan/rules", step="recurring")
    link = to_playwright(page, NEW_RULE)
    expect(link).to_have_class(RING)
    link.click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    expect(to_playwright(page, entries.tab_repeats)).to_have_attribute("aria-current", "page")
    expect(page.get_by_text("Repeats opens already picked.")).to_be_visible()

    choose_category(page, "Rent")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "2400.00")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Rent")
    save_entry(page, "repeats")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)

    assert ("recurring", "done", 1) in db_probe.rows(db_path, DONE_STEPS)
    assert db_probe.rows(db_path, "SELECT default_amount FROM recurring_rules") == [(240000,)]
    expect(to_playwright(page, plan_rules.heading)).to_have_attribute("data-guide-pin", "1")
    rule = plan_rules.row(db_probe.rule_id(db_path, "Rent"))
    expand = role("button", re.compile("formula and overrides$")).inside(rule)
    menu = role("button", "Row menu", exact=True).inside(rule)
    expect(to_playwright(page, expand)).to_have_attribute("data-guide-pin", "3")
    expect(to_playwright(page, menu)).to_have_attribute("data-guide-pin", "4")


def test_cancelling_the_rule_dialog_says_nothing_was_saved(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=8, path="/plan/rules", step="recurring")
    to_playwright(page, NEW_RULE).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text(RULE_CANCELLED)).to_be_visible()
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM recurring_rules") == 0
