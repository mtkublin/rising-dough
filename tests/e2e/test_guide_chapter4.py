"""E2E: guide steps 4, 8, 9 and 10 (#347, #775, ADR-0192, docs/design/guide).

Step 4: the ring on `[ new entry ]`, a real happened entry ticking the step and the ledger tour
slots. Step 9: a real planned entry ticking only its own step. Step 8: the bill made in
`[ new entry ]` on Upcoming (repeats ringed), ticking the step, then the step 10 rules tour slots;
the cancelled line. The page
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
DONE_STEPS = "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE status = 'done'"
FAILED_LINE = "Not saved: the app couldn't reach the server. Try again; the step stays open."
BILL_CANCELLED = "Closed without saving. Press new entry when you're ready."
UPCOMING = "/ledger?view=upcoming"
# the seeded account ticks step 1 (two expense categories do not tick step 3), so a run opens on
# step 2: skips to the entry, bill and planned steps
ENTRY_SKIPS = 2
BILL_SKIPS = 6
PLANNED_SKIPS = 7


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


def test_a_happened_entry_ticks_step_4_and_the_ledger_tour_shows_its_slots(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=ENTRY_SKIPS, path="/ledger", step="entry")
    button = to_playwright(page, rd_shell.new_entry)
    expect(button).to_have_class(RING)
    button.click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    expect(page.get_by_text("Type the amount as a plain number.")).to_be_visible()

    choose_category(page, "Groceries")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "86.40")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Biedronka")
    save_entry(page, "happened")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)

    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text("First entry · Levi is fed")
    assert ("entry", "done", 1) in db_probe.rows(db_path, DONE_STEPS)
    assert db_probe.rows(db_path, "SELECT amount, description FROM transactions") == [
        (8640, "Biedronka")
    ]
    expect(to_playwright(page, ACTUAL_TAB)).to_have_attribute("data-guide-pin", "1")
    # slot 2 is the row title span (not the select or description cells, which also hold the text)
    row_loc = to_playwright(page, ledger.row(db_probe.txn_id(db_path, "Biedronka")))
    title = row_loc.get_by_text("Biedronka", exact=True)
    expect(title).to_have_count(1)
    expect(title).to_have_attribute("data-guide-pin", "2")
    expect(to_playwright(page, ACTUAL_TAB)).to_have_attribute("data-guide-pin-on", "")
    expect(title).to_have_attribute("data-guide-pin-on", "")  # lines 1 to 3 are listed: badges on
    menu = ledger.row_menu(db_probe.txn_id(db_path, "Biedronka"))
    expect(to_playwright(page, menu)).to_have_attribute("data-guide-pin", "3")


def test_a_planned_entry_ticks_step_9_and_not_step_4(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=PLANNED_SKIPS, path=UPCOMING, step="planned")
    button = to_playwright(page, rd_shell.new_entry)
    expect(button).to_have_class(RING)
    button.click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    to_playwright(page, entries.tab_planned).click()
    expect(to_playwright(page, entries.tab_planned)).to_have_attribute("aria-current", "page")
    expect(page.get_by_text("The due date is set a few days ahead;")).to_be_visible()

    choose_category(page, "Groceries")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "180.00")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Birthday dinner")
    save_entry(page, "planned")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)

    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text("Planned ahead · Levi is fed")
    done = db_probe.rows(db_path, DONE_STEPS)
    assert ("planned", "done", 1) in done
    assert [row[0] for row in done if row[0] == "entry"] == []
    assert db_probe.rows(db_path, "SELECT amount, description FROM planned_transactions") == [
        (18000, "Birthday dinner")
    ]


def test_a_repeating_expense_ticks_the_bill_step_and_the_rules_tour_shows_its_slots(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=BILL_SKIPS, path=UPCOMING, step="bill")
    button = to_playwright(page, rd_shell.new_entry)
    expect(button).to_have_class(RING)
    button.click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    expect(to_playwright(page, entries.tab_repeats)).to_have_class(RING)
    to_playwright(page, entries.tab_repeats).click()
    expect(page.get_by_text("Pick an expense category. Fixed value")).to_be_visible()

    choose_category(page, "Rent")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "2400.00")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Rent")
    save_entry(page, "repeats")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)

    assert ("bill", "done", 1) in db_probe.rows(db_path, DONE_STEPS)
    assert db_probe.rows(db_path, "SELECT default_amount FROM recurring_rules") == [(240000,)]
    assert page.request.post(f"{base_url}/guide/next").ok  # bill -> planned
    assert page.request.post(f"{base_url}/guide/skip").ok  # planned -> rules (step 10)
    page.goto(f"{base_url}/plan/rules")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "rules")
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
    _on_step(base_url, page, skips=BILL_SKIPS, path=UPCOMING, step="bill")
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text(BILL_CANCELLED)).to_be_visible()
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM recurring_rules") == 0


def test_the_planned_dialog_rings_the_planned_kind_tab(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    _on_step(base_url, page, skips=PLANNED_SKIPS, path=UPCOMING, step="planned")
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    expect(to_playwright(page, entries.tab_planned)).to_have_class(RING)
    expect(to_playwright(page, entries.tab_repeats)).not_to_have_class(RING)


def test_a_failed_save_says_the_step_stays_open(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=BILL_SKIPS, path=UPCOMING, step="bill")
    page.route("**/recurring", lambda route: route.fulfill(status=500, body="boom"))
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    to_playwright(page, entries.tab_repeats).click()
    choose_category(page, "Rent")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "2400.00")
    to_playwright(page, entries.save).click()
    expect(page.get_by_text(FAILED_LINE)).to_be_visible()
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM recurring_rules") == 0
    assert ("bill", "done", 1) not in db_probe.rows(db_path, DONE_STEPS)


def test_the_ledger_tour_rings_slot_2_on_line_focus_and_a_click_outside_clears_it(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    _on_step(base_url, page, skips=ENTRY_SKIPS, path="/ledger", step="entry")
    to_playwright(page, rd_shell.new_entry).click()
    choose_category(page, "Groceries")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "86.40")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Biedronka")
    save_entry(page, "happened")
    expect(to_playwright(page, by_testid("guide-fed"))).to_be_visible()

    overlay = to_playwright(page, by_testid("guide-spotlight"))
    expect(overlay).to_have_attribute("data-state", "on")
    to_playwright(page, role("listitem").inside(ASIDE)).nth(1).focus()
    expect(to_playwright(page, by_testid("guide-hole-2"))).to_have_attribute("data-ring", "on")
    expect(to_playwright(page, by_testid("guide-hole-1"))).to_have_attribute("data-ring", "off")

    to_playwright(page, role("heading", level=1)).click()
    expect(overlay).to_be_hidden()
