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
from tests.ui_map.guide import card_close, card_link
from tests.ui_map.locator import by_id, role, to_playwright
from tests.ui_map.settings import theme_option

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


@pytest.mark.parametrize(("width", "height"), [(1024, 768), (375, 800)])
def test_the_ringed_control_stops_below_the_ring_margin(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    _start(base_url, page)
    page.goto(f"{base_url}/settings?tab=prefs")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "make_it_yours")
    wait_for_htmx(page)
    page.wait_for_function("document.querySelector('.rd-guide-target') !== null")
    ring_margin = 2 + 4  # the 2 px ring drawn 4 px outside the control
    option = to_playwright(page, theme_option("light")).bounding_box()
    assert option is not None
    assert option["y"] >= ring_margin, f"the ring is cut at the top edge: {option}"


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (375, 800)])
def test_a_lone_got_it_sits_at_the_end_of_the_page_tour_card(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{base_url}/accounts")
    to_playwright(page, role("button", "Menu")).click()
    menu = by_id("help-menu" if width >= 768 else "help-sheet")
    to_playwright(page, role("menuitem", "tour this page").inside(menu)).click()
    expect(to_playwright(page, ASIDE)).to_be_visible()
    link = to_playwright(page, card_link("got it")).bounding_box()
    card = to_playwright(page, ASIDE).bounding_box()
    assert link is not None
    assert card is not None
    gap = card["x"] + card["width"] - (link["x"] + link["width"])
    assert 0 <= gap <= 24, (
        f"got it {link} is not at the end of {card}"
    )  # the card's padding, not centred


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


# ── card placement against the active pin (#776, docs/design/specs/guide-rework.md D1, D2) ──

_PIN_BOXES = """() => {
  const card = document.querySelector('.rd-guide-card').getBoundingClientRect();
  const slot = [...document.querySelectorAll('[data-guide-pin="1"]')]
    .filter((e) => e.getClientRects().length && !e.closest('dialog'))[0].getBoundingClientRect();
  const hole = [slot.left - 12, slot.top - 12, slot.right + 12, slot.bottom + 12];
  return { card: [card.left, card.top, card.right, card.bottom], hole };
}"""
Boxes = dict[str, Box]


def _accounts_tour(base_url: str, page: Page) -> None:
    _start(base_url, page, skips=2)
    page.goto(f"{base_url}/accounts")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "accounts_tour")
    # the pins are only on the page once the spotlight has marked them
    page.wait_for_function("document.querySelector('[data-guide-pin-on]') !== null")


def _settled_boxes(page: Page) -> Boxes:
    previous: Boxes = {}
    for _ in range(40):  # the smooth scroll and the corner change end
        page.wait_for_timeout(100)
        current: Boxes = page.evaluate(_PIN_BOXES)
        if current == previous:
            break
        previous = current
    return previous


@pytest.mark.parametrize(
    ("width", "height"), [(1440, 900), (1440, 700), (1024, 768), (768, 1024), (375, 800)]
)
def test_the_card_is_clear_of_the_active_pin(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    _accounts_tour(base_url, page)
    boxes = _settled_boxes(page)
    assert not _overlap(boxes["card"], boxes["hole"]), f"card covers the active pin: {boxes}"
    assert boxes["hole"][1] >= 0, f"the active pin is above the viewport: {boxes}"


def test_the_phone_peek_is_collapsed_above_the_tab_bar_and_opens_to_half_the_screen(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 375, "height": 800})
    _accounts_tour(base_url, page)
    aside = to_playwright(page, ASIDE)
    expect(aside).to_have_attribute("data-guide-peek", "closed")
    collapsed = aside.bounding_box()
    assert collapsed is not None
    tabbar = _box(page, ".rd-tabbar")
    assert collapsed["y"] + collapsed["height"] <= tabbar[1]
    assert collapsed["height"] <= 64 + 2 * 12 + 2
    to_playwright(page, role("button", "more").inside(ASIDE)).click()
    expect(aside).to_have_attribute("data-guide-peek", "open")
    opened = aside.bounding_box()
    assert opened is not None
    assert opened["height"] <= 800 * 0.5 + 1
    expect(to_playwright(page, role("button", "less").inside(ASIDE))).to_have_attribute(
        "aria-expanded", "true"
    )


def test_a_short_landscape_screen_docks_the_card_as_a_rail(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 667, "height": 375})
    _accounts_tour(base_url, page)
    boxes = _settled_boxes(page)
    card = boxes["card"]
    assert card[1] >= 0
    assert card[3] <= 375
    assert card[2] - card[0] <= 300 + 1
    assert not _overlap(card, boxes["hole"])
