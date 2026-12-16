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
from tests.ui_map.locator import by_id, by_testid, role, to_playwright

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
    to_playwright(page, LINES).nth(1).focus()
    expect(to_playwright(page, HOLE_2)).to_have_attribute("data-ring", "on")
    assert db_probe.rows(db_path, seen) == []
    to_playwright(page, GOT_IT).click()
    expect(to_playwright(page, ASIDE)).to_have_count(0)
    assert db_probe.rows(db_path, seen) == [(1, "feedback")]
