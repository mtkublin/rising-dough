"""E2E: the spotlight on a tour step (#339, ADR-0192, docs/design/guide).

The ledger tour (#342/#347) is not built on this stack, so the slots are injected on /accounts,
whose ``accounts_tour`` step already shows numbered card lines; the page carries what the tours
will carry (``data-guide-pin="n"`` elements with a numbered pin inside).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map.locator import by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
LINES = role("listitem").inside(ASIDE)
OVERLAY = by_testid("guide-spotlight")
SLOT_1 = by_id("spot-slot-1")
SLOT_2 = by_id("spot-slot-2")
OUTSIDE = by_id("spot-outside")

_FIXTURE = """() => {
  const main = document.getElementById('main');
  const add = (id, n, text) => {
    const el = document.createElement(n ? 'span' : 'p');
    el.id = id;
    el.textContent = text;
    if (n) {
      el.dataset.guidePin = String(n);
      el.className = 'rd-guide-pinned';
      const pin = document.createElement('span');
      pin.className = 'rd-guide-pin';
      pin.textContent = String(n);
      el.append(pin);
    }
    main.append(el);
  };
  add('spot-slot-1', 1, 'slot one');
  add('spot-slot-2', 2, 'slot two');
  add('spot-outside', 0, 'outside text');
  window.dispatchEvent(new Event('resize'));
}"""


def _tour_step(base_url: str, page: Page) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(2):  # make_it_yours, account: on to accounts_tour
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}/accounts")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "accounts_tour")
    page.evaluate(_FIXTURE)


def test_focus_on_line_two_rings_slot_two_and_a_click_outside_clears_the_fade(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    _tour_step(base_url, page)
    overlay = to_playwright(page, OVERLAY)
    expect(overlay).to_have_attribute("aria-hidden", "true")
    expect(overlay).to_have_attribute("data-state", "on")
    # at rest: one outlined hole per slot, none ringed
    for n in (1, 2):
        expect(to_playwright(page, by_testid(f"guide-hole-{n}"))).to_have_attribute(
            "data-ring", "off"
        )

    to_playwright(page, LINES).nth(1).focus()
    hole_2 = to_playwright(page, by_testid("guide-hole-2"))
    expect(hole_2).to_have_attribute("data-ring", "on")
    expect(to_playwright(page, by_testid("guide-hole-1"))).to_have_attribute("data-ring", "off")
    expect(to_playwright(page, by_testid("guide-veil-1"))).to_have_count(1)
    expect(to_playwright(page, by_testid("guide-veil-2"))).to_have_count(0)
    expect(to_playwright(page, SLOT_2).get_by_text("2", exact=True)).to_have_class(
        "rd-guide-pin rd-guide-pin--on"
    )
    expect(to_playwright(page, SLOT_1).get_by_text("1", exact=True)).to_have_class("rd-guide-pin")
    # the ringed hole is slot 2's box: 12 px larger on every side, whole pixels, 18 px radius
    box = to_playwright(page, SLOT_2).bounding_box()
    assert box is not None
    assert float(hole_2.get_attribute("x") or "0") == round(box["x"] - 12)
    assert float(hole_2.get_attribute("rx") or "0") == 18

    to_playwright(page, OUTSIDE).click()
    expect(overlay).to_be_hidden()
    expect(to_playwright(page, SLOT_2).get_by_text("2", exact=True)).to_be_visible()


def test_hover_on_slot_two_lights_line_two(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, _ = live_server
    _tour_step(base_url, page)
    to_playwright(page, SLOT_2).hover()
    expect(to_playwright(page, LINES).nth(1)).to_have_class("rd-guide-pins__on")
    expect(to_playwright(page, LINES).nth(0)).not_to_have_class("rd-guide-pins__on")


def test_the_overlay_traps_nothing_and_goes_with_the_card(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _tour_step(base_url, page)
    expect(to_playwright(page, OVERLAY)).to_have_attribute("data-state", "on")
    # the pause button sits above the overlay and still works
    to_playwright(page, role("button", "pause").inside(CARD)).click()
    expect(to_playwright(page, CARD)).to_have_count(0)
    # the card leaves with the swap; the row is read until the pause is committed, not once
    status = db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1")
    for _ in range(50):
        if status == "paused":
            break
        page.wait_for_timeout(100)
        status = db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1")
    assert status == "paused"
    expect(to_playwright(page, OVERLAY)).to_have_count(0)


def test_focus_on_a_line_scrolls_its_slot_above_the_card(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    # the reveal is under test, not its animation: guide-spotlight.js scrolls with behavior 'auto'
    # under reduced motion, so the geometry settles in one frame (WebKit's smooth scroll raced the
    # native focus scroll and left the predicate unmet until the 30 s timeout, #344)
    page.emulate_media(reduced_motion="reduce")
    _tour_step(base_url, page)
    page.evaluate(
        """() => {
          const filler = Array.from({ length: 120 }, (_, i) => {
            const p = document.createElement('p');
            p.textContent = `filler ${i}`;
            return p;
          });
          document.getElementById('spot-slot-1').after(...filler);
          window.dispatchEvent(new Event('resize'));
        }"""
    )
    # readiness: guide.js has measured the card (the reserve the slot's scroll-margin reads is the
    # card's height, not the width fallback); a focus before that scrolls to a stale margin
    page.wait_for_function(
        """() => {
          const card = document.querySelector('.rd-guide-card');
          return getComputedStyle(document.documentElement)
            .getPropertyValue('--guide-card-reserve').trim() === `${card.offsetHeight}px`;
        }"""
    )
    to_playwright(page, LINES).nth(1).focus()
    page.wait_for_function(
        """() => {
          const slot = document.getElementById('spot-slot-2').getBoundingClientRect();
          const card = document.querySelector('.rd-guide-card').getBoundingClientRect();
          const clear = slot.bottom <= card.top || slot.top >= card.bottom
            || slot.right <= card.left || slot.left >= card.right;
          return slot.top >= 0 && slot.bottom <= innerHeight && clear;
        }"""
    )
    # the least scroll (#776 D1): the slot's hole stops --guide-clear above a bottom card, or
    # 16 px inside the viewport's foot beside a card elsewhere; the page above stays in view
    page.wait_for_timeout(300)  # the card re-places at scroll end (D1), after the 150 ms fallback
    hole_bottom, floor = page.evaluate(
        """() => {
          const slot = document.getElementById('spot-slot-2').getBoundingClientRect();
          const card = document.querySelector('.rd-guide-card').getBoundingClientRect();
          const bottom = Math.round(slot.bottom + 12);  // the hole's padding
          const lap = card.left < slot.right + 12 && slot.left - 12 < card.right;
          return [bottom, (lap && card.top > innerHeight / 2 ? card.top : innerHeight) - 16];
        }"""
    )
    assert floor - 2 <= hole_bottom <= floor + 1, (hole_bottom, floor)
