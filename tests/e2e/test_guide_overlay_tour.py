"""E2E: an overlay tour from inside the send feedback dialog (#599, ADR-0192).

Open the dialog, press its `tour` entry: the card shows the three lines above the dialog, the
spotlight is drawn inside the dialog, focusing line 2 rings the `where` field, and `got it`
records the tour for this user and closes the card.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map.locator import Locator, by_badge, by_hole, by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

DIALOG = by_id("feedback")
TOUR_ENTRY = role("link", "tour").inside(DIALOG)
CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
LINES = role("listitem").inside(ASIDE)
GOT_IT = role("button", "got it").inside(ASIDE)
SPOTLIGHT = by_testid("guide-spotlight").inside(DIALOG)
HOLE_2 = by_testid("guide-hole-2").inside(DIALOG)


def test_feedback_tour_lights_the_dialog_slots_and_got_it_marks_it_seen(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    seen = "SELECT user_id, tour_id FROM guide_tours_seen"
    page.goto(f"{base_url}/today")
    page.keyboard.press("f")
    expect(to_playwright(page, DIALOG)).to_be_visible()
    to_playwright(page, TOUR_ENTRY).click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "overlay_feedback")
    expect(to_playwright(page, LINES)).to_have_count(3)
    expect(to_playwright(page, ASIDE)).to_be_visible()  # in the top layer, above the dialog
    expect(to_playwright(page, SPOTLIGHT)).to_be_attached()
    # only the dialog's badges show during a dialog tour: no page slot carries a number
    expect(to_playwright(page, by_badge(3).inside(DIALOG))).to_have_count(1)
    assert (
        page.evaluate(
            """() => [...document.querySelectorAll('[data-testid^="guide-badge-"]')]
          .filter((el) => !el.closest('dialog'))
          .map((el) => el.textContent)"""
        )
        == []
    )
    to_playwright(page, LINES).nth(1).focus()
    expect(to_playwright(page, HOLE_2)).to_have_attribute("data-ring", "on")
    assert db_probe.rows(db_path, seen) == []
    to_playwright(page, GOT_IT).click()
    expect(to_playwright(page, ASIDE)).to_have_count(0)
    assert db_probe.rows(db_path, seen) == [(1, "feedback")]


def test_got_it_takes_the_spotlight_down_with_the_card(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.goto(f"{base_url}/today")
    page.keyboard.press("f")
    to_playwright(page, TOUR_ENTRY).click()
    expect(to_playwright(page, SPOTLIGHT)).to_be_attached()
    to_playwright(page, GOT_IT).click()
    expect(to_playwright(page, ASIDE)).to_have_count(0)
    expect(to_playwright(page, SPOTLIGHT)).to_have_count(0)
    expect(to_playwright(page, DIALOG)).to_be_visible()  # the dialog stays usable


def test_card_leaves_the_focused_slot_clear_below_1200(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 1024, "height": 768})
    page.goto(f"{base_url}/today")
    page.keyboard.press("n")
    entry_dialog = by_id("new-entry-dialog")
    expect(to_playwright(page, entry_dialog)).to_be_visible()
    to_playwright(page, role("link", "tour").inside(entry_dialog)).click()
    expect(to_playwright(page, ASIDE)).to_be_visible()
    for line in range(3):
        to_playwright(page, LINES).nth(line).focus()
        page.wait_for_timeout(600)  # the smooth scroll settles
        card = to_playwright(page, ASIDE).bounding_box()
        slot = to_playwright(page, by_hole(line + 1).inside(entry_dialog)).bounding_box()
        assert card is not None
        assert slot is not None
        # the card and the slot's lit box (hole padding included) share no area
        apart_x = slot["x"] + slot["width"] <= card["x"] or card["x"] + card["width"] <= slot["x"]
        apart_y = slot["y"] + slot["height"] <= card["y"] or card["y"] + card["height"] <= slot["y"]
        assert apart_x or apart_y, (line + 1, slot, card)


def _assert_holes_clear_of_card(page: Page, dialog: Locator, count: int) -> None:
    # the spotlight draws after the card and makes the lines focusable: wait for its last hole
    expect(to_playwright(page, by_hole(count).inside(dialog))).to_be_attached()
    for line in range(count):
        to_playwright(page, LINES).nth(line).focus()
        page.wait_for_timeout(600)  # the smooth scroll settles
        card = to_playwright(page, ASIDE).bounding_box()
        hole = to_playwright(page, by_hole(line + 1).inside(dialog)).bounding_box()
        assert card is not None
        assert hole is not None
        overlap_x = hole["x"] < card["x"] + card["width"] and card["x"] < hole["x"] + hole["width"]
        overlap_y = (
            hole["y"] < card["y"] + card["height"] and card["y"] < hole["y"] + hole["height"]
        )
        assert not (overlap_x and overlap_y), (line + 1, hole, card)


def test_starter_drawer_slots_clear_of_the_card_at_1024(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 1024, "height": 768})
    page.goto(f"{base_url}/today")
    to_playwright(page, by_id("starter-badge")).click()
    drawer = by_id("starter-drawer")
    expect(to_playwright(page, drawer)).to_be_visible()
    to_playwright(page, role("link", "tour").inside(drawer)).click()
    expect(to_playwright(page, ASIDE)).to_be_visible()
    _assert_holes_clear_of_card(page, drawer, 4)


def test_feedback_slots_clear_of_the_card_at_1200(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 1200, "height": 800})
    page.goto(f"{base_url}/today")
    page.keyboard.press("f")
    to_playwright(page, TOUR_ENTRY).click()
    expect(to_playwright(page, ASIDE)).to_be_visible()
    _assert_holes_clear_of_card(page, DIALOG, 3)
