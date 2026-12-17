"""E2E: where the guide card sits against the page it explains (#752, ADR-0192, docs/design/guide).

Box positions only: at scroll 0 the card does not cover the Starter controls beside the theme
switch; from 1200 px a centred dialog is not under the card; the overlay tour card is clear of the
dialog and its primary button.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.forms import wait_for_htmx
from tests.e2e.ui_actions import open_new_entry
from tests.ui_map.guide import card_close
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


def test_closing_the_overlay_tour_card_leaves_the_dialog_open_and_intact(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 1440, "height": 800})
    page.goto(f"{base_url}/today")
    page.keyboard.press("f")
    page.get_by_role("link", name="tour").first.click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "overlay_feedback")
    dialog = page.get_by_role("dialog")
    send = dialog.get_by_role("button", name="[ send ]")
    expect(dialog).to_be_visible()
    message = dialog.get_by_role("textbox").first
    message.fill("still here")
    to_playwright(page, card_close).click()
    expect(to_playwright(page, ASIDE)).to_have_count(0)
    expect(dialog).to_be_visible()
    expect(send).to_be_visible()
    expect(message).to_have_value("still here")


@pytest.mark.parametrize(("width", "height"), [(375, 800), (1440, 900)])
def test_a_tab_pin_badge_is_clear_of_the_tab_label(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{base_url}/ledger")
    to_playwright(page, role("button", "Menu")).click()
    sheet = "help-sheet" if width < 768 else "help-menu"
    to_playwright(page, role("menuitem", "tour this page").inside(by_id(sheet))).click()
    expect(to_playwright(page, ASIDE)).to_be_visible()
    # poll a function-literal count, not a string predicate: the prod CSP blocks unsafe-eval
    expect(to_playwright(page, role("link").inside(by_id("ledger-tabs"))).first).to_be_visible()
    for _ in range(50):
        if page.evaluate("() => document.querySelectorAll('.rd-tabs [data-guide-pin-on]').length"):
            break
        page.wait_for_timeout(100)
    pairs: list[list[Box]] = page.evaluate(
        """() => [...document.querySelectorAll('.rd-tabs [data-guide-pin-on]')].map((tab) => {
          const r = document.createRange();
          r.selectNodeContents(tab);
          const pin = getComputedStyle(tab, '::after');
          const t = tab.getBoundingClientRect();
          const left = t.left + parseFloat(pin.insetInlineStart) || t.left;
          const top = t.top + parseFloat(pin.insetBlockStart);
          const size = parseFloat(pin.width);
          const l = r.getBoundingClientRect();
          const h = parseFloat(pin.height);
          return [[left, top, left + size, top + h], [l.left, l.top, l.right, l.bottom]];
        })"""
    )
    assert pairs
    for badge, label in pairs:
        assert not _overlap(badge, label), f"pin {badge} covers the tab label {label}"
