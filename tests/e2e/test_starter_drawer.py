"""The starter drawer: Esc and the close button return focus to the header badge (T-GS18b, S1.8).

App target only: the handoff mockup's drawer is a static overlay with no dialog behaviour.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.mockup_target import Journey
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_BADGE_IS_FOCUSED = "() => document.activeElement === document.getElementById('starter-badge')"


@pytest.mark.parametrize("closer", ["escape", "close-button"])
def test_closing_the_drawer_returns_focus_to_the_badge(journey: Journey, closer: str) -> None:
    if journey.target == "mockup":
        pytest.skip("the handoff mockup's drawer has no dialog behaviour")
    starter = journey.ui("starter")
    page = journey.page
    journey.goto("/today")
    badge = to_playwright(page, starter.badge)
    badge.focus()
    badge.press("Enter")
    drawer = to_playwright(page, starter.drawer)
    expect(drawer).to_be_visible()
    if closer == "escape":
        page.keyboard.press("Escape")
    else:
        to_playwright(page, starter.drawer_close).click()
    expect(drawer).to_be_hidden()
    page.wait_for_function(_BADGE_IS_FOCUSED)
