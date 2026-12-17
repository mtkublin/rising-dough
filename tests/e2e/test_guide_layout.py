"""E2E: where the guide card sits against the page it explains (#752, ADR-0192, docs/design/guide).

Box positions only: at scroll 0 the card does not cover the Starter controls beside the theme
switch; from 1200 px a centred dialog is not under the card; the overlay tour card is clear of the
dialog and its primary button; a page-tour pin on a tab sits off the tab's label.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.forms import wait_for_htmx
from tests.e2e.ui_actions import open_new_entry
from tests.ui_map import rd_shell
from tests.ui_map.locator import by_id, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
BOX = "(el) => { const b = el.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; }"
Box = list[float]


def _overlap(a: Box, b: Box) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def _box(page: Page, selector: str) -> Box:
    box: Box = page.evaluate(f"(s) => ({BOX})(document.querySelector(s))", selector)
    return box


def _boxes(page: Page, selector: str) -> list[Box]:
    boxes: list[Box] = page.evaluate(
        "(s) => [...document.querySelectorAll(s)]"
        f".filter((e) => e.getClientRects().length).map({BOX})",
        selector,
    )
    return boxes


def _start(base_url: str, page: Page, *, skips: int = 0) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (1024, 768)])
def test_the_card_leaves_the_starter_controls_clear_at_rest(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    _start(base_url, page)
    page.goto(f"{base_url}/settings?tab=prefs")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "make_it_yours")
    wait_for_htmx(page)
    page.wait_for_function("document.querySelector('.rd-guide-target') !== null")
    card = _box(page, ".rd-guide-card")
    controls = _boxes(page, "[data-guide-keep-clear] :is(button, input, a)")
    assert controls
    for box in controls:
        assert not _overlap(box, card), f"control {box} is under the card {card}"
    theme = _box(page, "[data-guide-target=theme]")
    assert theme[1] >= 0, f"the ringed theme switch scrolled out of view: {theme}"


@pytest.mark.parametrize("width", [1200, 1327, 1439])
def test_a_centred_dialog_is_not_under_the_card_from_1200(
    page: Page, live_server: tuple[str, Path], width: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": 800})
    _start(base_url, page)
    page.goto(f"{base_url}/today")
    expect(to_playwright(page, ASIDE)).to_be_visible()
    wait_for_htmx(page)
    open_new_entry(page)
    page.wait_for_timeout(400)  # the card's 250 ms slide
    card = _box(page, ".rd-guide-card")
    dialog = _box(page, "dialog[open]")
    assert card[0] == 24
    assert not _overlap(card, dialog), f"card {card} is under the dialog {dialog}"


@pytest.mark.parametrize("width", [1200, 1439])
def test_the_overlay_tour_card_clears_its_dialog_and_primary_button(
    page: Page, live_server: tuple[str, Path], width: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(f"{base_url}/today")
    page.keyboard.press("f")
    page.get_by_role("link", name="tour").first.click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "overlay_feedback")
    page.wait_for_timeout(400)
    card = _box(page, ".rd-guide-card[popover]")
    dialog = _box(page, "dialog[open]")
    primary = _box(page, "dialog[open] .rd-btn--primary")
    assert not _overlap(card, dialog), f"card {card} is over the dialog {dialog}"
    assert not _overlap(card, primary), f"card {card} is over the primary button {primary}"


def test_the_ledger_tour_pin_on_the_actual_tab_is_off_its_label(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(f"{base_url}/ledger")
    to_playwright(page, rd_shell.help_button).click()
    page.get_by_role("menuitem", name="tour this page").click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "entry")
    wait_for_htmx(page)
    page.wait_for_selector(".rd-tabs [data-guide-pin-on]")
    box = page.evaluate(
        """() => {
          const tab = document.querySelector('.rd-tabs [data-guide-pin="1"]');
          const range = document.createRange();
          range.selectNodeContents(tab);
          const label = range.getBoundingClientRect();
          const t = tab.getBoundingClientRect();
          const pin = getComputedStyle(tab, '::after');
          const pinRight = t.right - parseFloat(pin.right);
          return { labelRight: label.right, pinLeft: pinRight - parseFloat(pin.width) };
        }"""
    )
    assert box["pinLeft"] >= box["labelRight"], box
