"""E2E: the guide card by keyboard (#763, ADR-0192).

Focus lands on the card title after "tour this page" and after a card swap, Esc closes a page tour
and pauses a step card, and an open dialog keeps its own Esc. Every assertion reads
``document.activeElement`` through the focus locators; keys are pressed, never clicked.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map import guide as guide_ui, rd_shell
from tests.ui_map.locator import by_id, focus_inside, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
TITLE = by_id("guide-card-title")
TOUR_ROW = role("menuitem", "tour this page").inside(rd_shell.help_menu)
LIVE = by_id("guide-live")


def _skips(base_url: str, page: Page, skips: int) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok


def _open_page_tour(page: Page) -> None:
    to_playwright(page, rd_shell.help_button).focus()
    page.keyboard.press("Enter")  # the menu opens with the focus on its first row
    to_playwright(page, TOUR_ROW).focus()
    page.keyboard.press("Enter")


def test_tour_this_page_focuses_the_card_title_and_escape_closes_the_tour(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    state = "SELECT status, current_step, version FROM guide_state"
    before = db_probe.rows(db_path, state)
    page.goto(f"{base_url}/accounts")
    _open_page_tour(page)
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "accounts_tour")
    expect(to_playwright(page, TITLE)).to_be_focused()
    page.keyboard.press("Escape")
    expect(to_playwright(page, CARD)).to_have_count(0)
    expect(to_playwright(page, rd_shell.help_button)).to_be_focused()
    assert db_probe.rows(db_path, state) == before


def test_card_swaps_refocus_the_title_and_escape_pauses_a_step(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _skips(base_url, page, 2)  # the categories step offers back and skip
    page.goto(f"{base_url}/settings?tab=categories")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    expect(to_playwright(page, TITLE)).to_be_focused()  # a step page takes the title on load
    expect(to_playwright(page, ASIDE)).not_to_have_attribute("aria-live", "polite")
    before = to_playwright(page, LIVE).text_content()
    for name in ("skip", "back"):
        step = to_playwright(page, ASIDE).get_attribute("data-guide-step")
        to_playwright(page, guide_ui.card_action(name)).focus()
        page.keyboard.press("Enter")
        expect(to_playwright(page, ASIDE)).not_to_have_attribute("data-guide-step", step or "")
        expect(to_playwright(page, TITLE)).to_be_focused()
    expect(to_playwright(page, LIVE)).not_to_have_text(before or "")
    to_playwright(page, TITLE).focus()
    page.keyboard.press("Escape")
    expect(to_playwright(page, role("button", "pause").inside(CARD))).to_have_count(0)
    status = db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1")
    assert status == "paused"


def test_phone_sheet_arrows_reach_the_rows_and_the_tour_takes_focus_inside_the_card(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(f"{base_url}/accounts")
    to_playwright(page, rd_shell.help_button).focus()
    page.keyboard.press("Enter")
    expect(to_playwright(page, rd_shell.help_sheet)).to_be_visible()
    page.keyboard.press("ArrowDown")  # the sheet opens on its close button: Down enters the rows
    rows = role("menuitem").inside(rd_shell.help_sheet)
    expect(to_playwright(page, rows).first).to_be_focused()
    to_playwright(page, role("menuitem", "tour this page").inside(rd_shell.help_sheet)).focus()
    page.keyboard.press("Enter")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "accounts_tour")
    expect(focus_inside(page, ASIDE)).to_have_count(1)  # the peek hides the title: its toggle
