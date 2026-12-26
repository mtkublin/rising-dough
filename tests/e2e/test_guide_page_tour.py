"""E2E: "tour this page" from the header menu (#342, ADR-0192).

The menu opens, the row shows the page's tour card with its numbered lines (four for a fresh
user), the menu closes and no guide state is written. Pages carrying `data-guide-pin` slots get the
spotlight from the step issues (#343-#348); /accounts shows the card lines today.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map.locator import by_id, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
LINES = role("listitem").inside(ASIDE)
MENU_BUTTON = role("button", "Menu")
TOUR_ROW = role("menuitem", "tour this page").inside(by_id("help-menu"))


def test_tour_this_page_shows_the_accounts_tour_and_writes_no_guide_state(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    state = "SELECT status, current_step, version FROM guide_state"
    before = db_probe.rows(db_path, state)
    page.goto(f"{base_url}/accounts")
    to_playwright(page, MENU_BUTTON).click()
    to_playwright(page, TOUR_ROW).click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "accounts_tour")
    expect(to_playwright(page, LINES)).to_have_count(4)
    expect(to_playwright(page, by_id("help-menu"))).to_be_hidden()
    assert db_probe.rows(db_path, state) == before
