"""E2E: guide step 3, own categories on /settings?tab=categories (#345, #775, ADR-0192).

The ring on `+ new category`, system categories alone never ticking the step, the step ticking
after a real save with the fed line, the cancelled line, and the done tour's four slots. The page
fixture serves the prod CSP and fails on any violation.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map import settings
from tests.ui_map.locator import by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
DONE_LINE = "Your categories are in."
CANCELLED_LINE = (
    "No category yet. The dialog's closed, nothing was saved. "
    "Press + new category when you're ready."
)


def _on_categories_step(base_url: str, page: Page) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(2):  # account, accounts_tour: on to categories
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}/settings?tab=categories")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")


def test_ring_then_a_real_save_ticks_the_step_and_the_tour_pins_show(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_categories_step(base_url, page)
    page.wait_for_load_state("networkidle")
    button = to_playwright(page, settings.new_category)
    expect(button).to_have_class("rd-btn rd-guide-target rd-guide-ring")
    # Reconciliation and Transit are the only categories: the step stays open
    assert db_probe.rows(db_path, "SELECT step FROM guide_steps WHERE status = 'done'") == []
    button.click()
    dialog = to_playwright(page, settings.category_form)
    expect(dialog).to_be_visible()
    to_playwright(page, settings.form_name).fill("Groceries")
    to_playwright(page, settings.create_category).click()
    expect(dialog).to_have_count(0)
    # an expense alone is not enough in version 2: the step needs one of each direction
    assert db_probe.rows(db_path, "SELECT step FROM guide_steps WHERE status = 'done'") == []
    to_playwright(page, settings.new_category).click()
    expect(dialog).to_be_visible()
    to_playwright(page, settings.form_name).fill("Salary")
    to_playwright(page, settings.form_income).check(force=True)  # the radio is visually hidden
    to_playwright(page, settings.create_category).click()
    expect(dialog).to_have_count(0)
    expect(page.get_by_text(DONE_LINE)).to_be_visible()
    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text("Own flavour · Levi's fed")
    assert db_probe.rows(
        db_path, "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE status = 'done'"
    ) == [("categories", "done", 1)]
    # one of each direction: the Expense, Income and System groups and the anchor each have a slot;
    # the list refetches in its own request, so wait for the slots instead of reading once
    # the closed feedback dialog has its own slots (1, 2, 3); the page tour sits outside any dialog
    page_pins = """() => [...document.querySelectorAll('[data-guide-pin]')]
      .filter(e => !e.closest('dialog'))
      .map(e => e.dataset.guidePin).sort()"""
    page.wait_for_function(f"({page_pins})().join() === '1,2,3,4'")
    assert page.evaluate(page_pins) == ["1", "2", "3", "4"], page.evaluate(page_pins)


def test_cancelling_the_dialog_says_nothing_was_saved(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_categories_step(base_url, page)
    page.wait_for_load_state("networkidle")
    to_playwright(page, settings.new_category).click()
    expect(to_playwright(page, settings.category_form)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text(CANCELLED_LINE)).to_be_visible()
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM categories WHERE is_system = 0") == 0
