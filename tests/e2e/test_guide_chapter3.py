"""E2E: guide steps 6 (pay) and 11 (budget) (#346, #775, ADR-0192, docs/design/guide).

Step 6: the ring on `[ new entry ]`, the dialog line, a real pay rule ticking the step (the
anchor is step 7, so no offer on its done card); step 7's start on payday stores the anchor.
Step 11: the ring on the first open category, the dialog line, the cancelled line and a real
budget save ticking the step. The page fixture serves the prod CSP and fails on any violation.
"""

from __future__ import annotations

import re
from datetime import date
from http import HTTPStatus
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from budget_planner.web.view_models import day_month
from tests.e2e import db_probe
from tests.e2e.forms import wait_for_htmx
from tests.e2e.ui_actions import choose_account, choose_category, fill_stable, save_entry
from tests.ui_map import entries, guide, plan_budget, plan_year, rd_shell
from tests.ui_map.locator import by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
RING = re.compile(r"\brd-guide-ring\b")
PAY_DIALOG_LINE = "Pick an income category, the amount, the start date and the cadence"
PAY_CANCELLED = "Closed without saving. Press new entry when you're ready."
# the seeded account and categories tick steps 1 and 3, so a run opens on step 2
PAY_SKIPS = 4  # accounts_tour -> categories, entry, transfer, pay
BUDGET_SKIPS = 9  # ... anchor, bill, planned, rules, budget
BUDGET_CANCELLED = "Closed without saving. Press set budget when you're ready."
DONE_STEPS = "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE status = 'done'"


def _seed(base_url: str, page: Page) -> None:
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    for name, direction in (("Salary", "income"), ("Groceries", "expense")):
        assert page.request.post(
            f"{base_url}/categories", form={"name": name, "direction": direction}
        ).ok


def _on_step(base_url: str, page: Page, *, skips: int, path: str, step: str) -> None:
    _seed(base_url, page)
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}{path}")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", step)
    wait_for_htmx(page)


def test_pay_rule_ticks_step_6_then_step_7_sets_the_anchor(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=PAY_SKIPS, path="/ledger?view=upcoming", step="pay")
    button = to_playwright(page, rd_shell.new_entry)
    expect(button).to_have_class(RING)
    button.click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    expect(page.get_by_text(PAY_DIALOG_LINE)).to_be_visible()

    to_playwright(page, entries.tab_repeats).click()
    choose_category(page, "Salary")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "8500.00")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "Salary")
    save_entry(page, "repeats")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)

    # the anchor is step 7 (#778): the pay done card carries no offer, its next stays on Upcoming
    expect(to_playwright(page, guide.card_action("start on payday"))).to_have_count(0)
    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text("On repeat · Levi is fed")
    assert ("pay", "done", 1) in db_probe.rows(db_path, DONE_STEPS)
    anchor = "SELECT COUNT(*) FROM user_preferences WHERE key = 'income_anchor_category_id'"
    assert db_probe.scalar(db_path, anchor) == 0  # saving the pay sets no anchor

    to_playwright(page, guide.next_action()).click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "anchor")
    with page.expect_response(
        lambda r: r.url.endswith("/guide/anchor") and r.request.method == "POST"
    ) as posted:
        to_playwright(page, guide.card_action("start on payday")).click()
    assert posted.value.status == HTTPStatus.OK, (posted.value.status, posted.value.text()[:300])
    expect(to_playwright(page, guide.card_action("start on payday"))).to_have_count(0)
    salary = db_probe.scalar(db_path, "SELECT id FROM categories WHERE name = 'Salary'")
    stored = "SELECT value FROM user_preferences WHERE key = 'income_anchor_category_id'"
    assert db_probe.scalar(db_path, stored) == str(salary)


def test_cancelling_the_new_entry_dialog_says_no_pay_was_saved(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=PAY_SKIPS, path="/ledger?view=upcoming", step="pay")
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text(PAY_CANCELLED)).to_be_visible()
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM recurring_rules") == 0


def test_budget_save_ticks_step_11_and_the_done_tour_shows_its_slots(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=BUDGET_SKIPS, path="/plan?tab=budget", step="budget")
    set_budget = to_playwright(page, plan_budget.set_budget_button("Groceries"))
    expect(set_budget).to_have_class(RING)  # the list is open, the ring sits on the row (#782)
    set_budget.click()
    dialog = plan_year.set_dialog("Groceries")
    expect(to_playwright(page, dialog)).to_be_visible()
    expect(page.get_by_text("Keep every month (default) and save.")).to_be_visible()
    to_playwright(page, plan_year.amount(dialog)).fill("1200.00")
    with page.expect_response(
        lambda r: "/budget/rules/" in r.url and r.request.method == "POST"
    ) as resp:
        to_playwright(page, plan_year.save(dialog)).click()
    assert resp.value.ok, resp.value.text()

    expect(page.get_by_text("Groceries has 1,200.00 PLN each period.")).to_be_visible()
    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text("Budget set · Levi is fed")
    assert ("budget", "done", 1) in db_probe.rows(db_path, DONE_STEPS)
    assert (
        db_probe.scalar(
            db_path,
            "SELECT amount FROM budget_defaults WHERE category_id = ? AND deleted_at IS NULL",
            db_probe.category_id(db_path, "Groceries"),
        )
        == 120000
    )
    expect(to_playwright(page, plan_budget.period_trigger)).to_have_attribute("data-guide-pin", "1")
    expect(to_playwright(page, plan_budget.bar("Groceries"))).to_have_attribute(
        "data-guide-pin", "2"
    )
    expect(to_playwright(page, plan_budget.row_menu_button("Groceries"))).to_have_attribute(
        "data-guide-pin", "3"
    )


def test_cancelling_the_override_dialog_says_no_budget_was_saved(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=BUDGET_SKIPS, path="/plan?tab=budget", step="budget")
    to_playwright(page, plan_budget.set_budget_button("Groceries")).click()
    expect(to_playwright(page, plan_year.set_dialog("Groceries"))).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text(BUDGET_CANCELLED)).to_be_visible()
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM budget_defaults") == 0


@pytest.mark.parametrize("how", ["close", "escape", "got-it"])
def test_closing_the_dialog_overlay_tour_brings_the_step_card_back(
    page: Page, live_server: tuple[str, Path], how: str
) -> None:
    base_url, _ = live_server
    _on_step(base_url, page, skips=PAY_SKIPS, path="/ledger?view=upcoming", step="pay")
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    to_playwright(page, role("link", "tour").inside(entries.dialog)).click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "overlay_new_entry")
    if how == "close":
        to_playwright(page, role("button", "close").inside(ASIDE)).click()
    elif how == "got-it":
        to_playwright(page, role("button", "got it").inside(ASIDE)).click()
    else:
        page.keyboard.press("Escape")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "pay")
    expect(to_playwright(page, guide.card_top_line)).to_have_attribute(
        "aria-label", re.compile(r"^Guide, 6 of 15 · what's coming")
    )


def test_closing_an_overlay_tour_with_no_guide_run_leaves_the_root_empty(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.goto(f"{base_url}/ledger?view=upcoming")
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    to_playwright(page, role("link", "tour").inside(entries.dialog)).click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "overlay_new_entry")
    with page.expect_response(lambda r: r.url.endswith("/guide/card")) as refetched:
        to_playwright(page, role("button", "close").inside(ASIDE)).click()
    assert refetched.value.status == HTTPStatus.NO_CONTENT  # no guide run: nothing to draw
    expect(to_playwright(page, ASIDE)).to_have_count(0)
    expect(to_playwright(page, by_id("guide-root"))).to_be_empty()


# htmx fires htmx:load (which moves the overlay card into its dialog) only after the 20 ms
# settle: a dialog closed between the swap and the settle (an early Esc) used to leave the
# overlay card in #guide-root (#766)
CLOSE_BEFORE_SETTLE = """
document.addEventListener('htmx:afterSwap', (event) => {
  if (event.detail.pathInfo?.requestPath?.startsWith('/guide/tour')) {
    document.querySelector('dialog[open]')?.close('cancel');
  }
}, { once: true });
"""


def test_a_dialog_closed_before_the_overlay_card_settles_brings_the_step_card_back(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    _on_step(base_url, page, skips=PAY_SKIPS, path="/ledger?view=upcoming", step="pay")
    to_playwright(page, rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    page.evaluate(CLOSE_BEFORE_SETTLE)
    with page.expect_response(lambda r: r.url.endswith("/guide/card")):
        to_playwright(page, role("link", "tour").inside(entries.dialog)).click()
    expect(to_playwright(page, entries.dialog)).to_have_count(0)
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "pay")
    expect(to_playwright(page, ASIDE)).to_have_count(1)


@pytest.mark.parametrize("width", [1440, 375])
def test_step_8_done_card_lights_the_bill_row_with_its_due_date(
    page: Page, live_server: tuple[str, Path], width: int
) -> None:
    """The bill's Upcoming row carries slot 7 and the card's one point names its due date."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": 900})
    _on_step(base_url, page, skips=PAY_SKIPS + 2, path="/ledger?view=upcoming", step="bill")
    today = str(page.evaluate("new Date().toISOString().slice(0, 10)"))  # the server's day
    category = db_probe.scalar(db_path, "SELECT id FROM categories WHERE name = 'Groceries'")
    account = db_probe.scalar(db_path, "SELECT id FROM accounts WHERE name = 'Checking'")
    assert page.request.post(
        f"{base_url}/recurring",
        form={
            "cadence": "monthly",
            "start_date": today,
            "category_id": str(category),
            "account_id": str(account),
            "default_amount": "240.00",
            "default_description": "Rent",
        },
    ).ok
    page.goto(f"{base_url}/ledger?view=upcoming")
    wait_for_htmx(page)
    stored = db_probe.scalar(db_path, "SELECT next_due FROM recurring_rules")
    assert stored == today  # due today, so inside the current period
    due = day_month(date.fromisoformat(stored))
    point = f"Due {due}. Once its category has a budget, it counts as committed."
    expect(to_playwright(page, ASIDE)).to_contain_text("Your bill.")
    expect(to_playwright(page, ASIDE)).to_contain_text(point)
    if width >= 1024:  # the phone peek is closed at rest: its hole is drawn once it opens
        expect(to_playwright(page, guide.pin(7))).to_be_attached()
