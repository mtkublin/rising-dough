"""E2E: guide chapter 2 on /accounts, step 2 (#344, ADR-0192, docs/design/guide).

The ring on `+ new account`, the dialog line, the step ticking after a real save and the
cancelled line. The page fixture serves the prod CSP and fails on any violation.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map import accounts, starter
from tests.ui_map.locator import by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
DONE_LINE = "Your first account is in. Its balance is your net worth for now."
CANCELLED_LINE = (
    "No account yet. The dialog's closed, nothing was saved. Press + new account when you're ready."
)
DIALOG_LINE = "Name it the way your bank does, so it's easy to match when you reconcile."


def _on_account_step(base_url: str, page: Page) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    assert page.request.post(f"{base_url}/guide/skip").ok  # make_it_yours: on to account
    page.goto(f"{base_url}/accounts")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "account")


def test_ring_dialog_line_and_a_real_save_ticks_the_step(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_account_step(base_url, page)
    toolbar = to_playwright(page, accounts.new_account_button)
    expect(toolbar).to_have_class("rd-btn")  # the empty state's call to action is the one ring
    button = to_playwright(page, accounts.new_account_cta)
    expect(button).to_have_class(
        "rd-btn rd-btn--primary rd-guide-target rd-guide-ring rd-guide-ring--filled"
    )
    button.click()
    dialog = to_playwright(page, accounts.new_dialog)
    expect(dialog).to_be_visible()
    expect(page.get_by_text(DIALOG_LINE)).to_be_visible()
    to_playwright(page, accounts.form_name).fill("mBank Checking")
    to_playwright(page, accounts.form_currency).fill("PLN")
    to_playwright(page, accounts.form_opening_balance).fill("4200.00")
    to_playwright(page, accounts.create_account).click()
    expect(dialog).to_have_count(0)
    expect(page.get_by_text(DONE_LINE)).to_be_visible()
    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text(
        "Jar on the counter · Levi's fed"
    )
    assert db_probe.rows(
        db_path, "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE user_id = 1"
    ) == [("account", "done", 1), ("make_it_yours", "skipped", 0)]
    expect(to_playwright(page, starter.toast_milestones)).to_have_count(0)


def test_cancelling_the_dialog_says_nothing_was_saved(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_account_step(base_url, page)
    page.wait_for_load_state("networkidle")
    to_playwright(page, accounts.new_account_button).click()
    expect(to_playwright(page, accounts.new_dialog)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text(CANCELLED_LINE)).to_be_visible()
    expect(page.get_by_text(DIALOG_LINE)).to_be_hidden()  # the line takes the body's place
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM accounts") == 0
    to_playwright(page, accounts.new_account_button).click()  # reopened: the line goes away
    expect(to_playwright(page, accounts.new_dialog)).to_be_visible()
    expect(page.get_by_text(CANCELLED_LINE)).to_be_hidden()


def test_cancelled_dialog_leaves_the_ringed_button_above_the_card(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 375, "height": 700})
    _on_account_step(base_url, page)
    page.wait_for_load_state("networkidle")
    to_playwright(page, accounts.new_account_cta).click()
    expect(to_playwright(page, accounts.new_dialog)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text(CANCELLED_LINE)).to_be_visible()
    page.wait_for_function(
        """() => {
          const b = document.querySelector('.rd-guide-target').getBoundingClientRect();
          const c = document.querySelector('.rd-guide-card').getBoundingClientRect();
          return b.top >= 0 && b.bottom <= c.top;
        }"""
    )
