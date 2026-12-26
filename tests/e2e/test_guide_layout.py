"""E2E: where the guide card sits against the page it explains (#752, ADR-0192, docs/design/guide).

Box positions only: at scroll 0 the card does not cover the ringed control of step 3; from
1200 px a centred dialog is not under the card; the overlay tour card is clear of the dialog and
its primary button.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TypedDict

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.forms import wait_for_htmx
from tests.e2e.guide_accounts import seed_accounts_with_goal_money
from tests.e2e.ui_actions import open_new_entry
from tests.ui_map.guide import NEXT_NAME, card_close, card_link, pin
from tests.ui_map.locator import by_id, by_testid, role, to_playwright
from tests.ui_map.settings import new_category

pytestmark = pytest.mark.e2e

TARGET = re.compile(r"\brd-guide-target\b")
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
def test_the_card_leaves_the_ringed_control_clear_at_rest(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    # v2 (#775): no step rings the theme switch any more (it moved into the welcome), so the
    # rest-position check runs on step 3's ringed [ new category ] on Settings > categories
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    _start(base_url, page, skips=2)  # account, accounts_tour: on to categories
    page.goto(f"{base_url}/settings?tab=categories")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    wait_for_htmx(page)
    expect(to_playwright(page, new_category)).to_have_class(TARGET)
    card = _box(page, ".rd-guide-card")
    ringed = _box(page, "[data-guide-target=new-category]")
    assert not _overlap(ringed, card), f"the ringed control {ringed} is under the card {card}"
    assert ringed[1] >= 0, f"the ringed control scrolled out of view: {ringed}"


@pytest.mark.parametrize(("width", "height"), [(1024, 768), (375, 800)])
def test_the_ringed_control_stops_below_the_ring_margin(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    _start(base_url, page, skips=2)  # account, accounts_tour: on to categories
    page.goto(f"{base_url}/settings?tab=categories")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    wait_for_htmx(page)
    expect(to_playwright(page, new_category)).to_have_class(TARGET)
    ring_margin = 2 + 4  # the 2 px ring drawn 4 px outside the control
    ringed = _box(page, "[data-guide-target=new-category]")
    assert ringed[1] >= ring_margin, f"the ring is cut at the top edge: {ringed}"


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
    if width < 768:  # the phone peek is collapsed: its actions show once it is open (#776 D2)
        to_playwright(page, role("button", "Show all points").inside(ASIDE)).click()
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
          const badge = document.querySelector(
            `[data-testid^="guide-badge-"][data-ns~="${tab.dataset.guidePin}"]`,
          ).getBoundingClientRect();
          const l = r.getBoundingClientRect();
          const b = [badge.left, badge.top, badge.right, badge.bottom];
          return [b, [l.left, l.top, l.right, l.bottom]];
        })"""
    )
    assert pairs
    for badge, label in pairs:
        assert not _overlap(badge, label), f"pin {badge} covers the tab label {label}"


# ── card vs the active pin (#776, docs/design/specs/guide-rework.md D1, D2, D13) ──

# the card's box, the drawn hole of the point the card spells out (aria-current) and the
# viewport, which ends at the phone tab bar's top
_PIN_BOXES = """() => {
  const box = (r) => [r.left, r.top, r.right, r.bottom];
  const aside = document.querySelector('[data-guide-card] .rd-guide-card');
  const n = aside.querySelector('.rd-guide-pins li[aria-current="true"] .rd-guide-pin')
    .textContent.trim();
  const hole = document.querySelector(`[data-testid^="guide-hole-"][data-ns~="${n}"]`);
  const [x, y, w, h] = ['x', 'y', 'width', 'height'].map((k) => Number(hole.getAttribute(k)));
  const bar = document.querySelector('.rd-tabbar');
  const floor = bar && bar.getClientRects().length ? bar.getBoundingClientRect().top : innerHeight;
  return { n: Number(n), card: box(aside.getBoundingClientRect()), hole: [x, y, x + w, y + h],
           view: [0, 0, innerWidth, floor] };
}"""


class Boxes(TypedDict):
    n: int
    card: Box
    hole: Box
    view: Box


CLEAR = 16  # --guide-clear
PEEK_MAX = 64 + 2 * 10 + 2  # --guide-peek-h plus the peek's padding (space-2-5) and border


def _area(a: Box, b: Box) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _accounts_tour(base_url: str, db_path: Path, page: Page) -> None:
    _start(base_url, page, skips=1)  # account: on to accounts_tour (v2 step 2)
    seed_accounts_with_goal_money(base_url, db_path, page)
    page.goto(f"{base_url}/accounts")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "accounts_tour")
    to_playwright(page, pin(1)).wait_for(state="attached")


def _settled_boxes(page: Page) -> Boxes:
    previous: Boxes | None = None
    for _ in range(40):  # the smooth scroll and the corner change end
        page.wait_for_timeout(100)
        current: Boxes = page.evaluate(_PIN_BOXES)
        if current == previous:
            break
        previous = current
    assert previous is not None
    return previous


def _listed(page: Page) -> list[int]:
    """The numbers the card lists that have a slot on screen; the stepper visits each (D3)."""
    listed: list[int] = page.evaluate(
        "() => [...document.querySelectorAll('[data-guide-card] .rd-guide-pins li')]"
        ".map((li) => Number(li.querySelector('.rd-guide-pin')?.textContent))"
        '.filter((n) => n && [...document.querySelectorAll(`[data-guide-pin="${n}"]`)]'
        ".some((e) => e.getBoundingClientRect().width > 0))"
    )
    return listed


def _assert_clear(boxes: Boxes) -> None:
    assert _area(boxes["card"], boxes["hole"]) == 0, f"card covers the active hole: {boxes}"
    hole, view = boxes["hole"], boxes["view"]
    assert hole[1] >= 0, f"the active hole is above the viewport: {boxes}"
    assert hole[3] <= view[3], f"the active hole is below the viewport or the tab bar: {boxes}"


@pytest.mark.parametrize(
    ("width", "height"), [(1440, 900), (1440, 700), (1024, 768), (768, 1024), (375, 800)]
)
def test_the_card_is_clear_of_every_active_point(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": height})
    _accounts_tour(base_url, db_path, page)
    boxes = _settled_boxes(page)
    assert boxes["n"] == 1  # the first point is active on arrival
    _assert_clear(boxes)
    if width < 768:
        return  # the collapsed peek shows the active point only
    lines = to_playwright(page, role("listitem").inside(ASIDE))
    listed = _listed(page)
    assert len(listed) >= 4, (
        listed
    )  # the tour's points with something on the page; the holes drawn at rest can be fewer
    for n in listed[1:]:  # pressing a line makes it active and re-places the card
        lines.nth(n - 1).click()
        boxes = _settled_boxes(page)
        assert boxes["n"] == n
        _assert_clear(boxes)


def test_the_phone_peek_is_collapsed_above_the_tab_bar_and_opens_to_half_the_screen(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": 375, "height": 800})
    _accounts_tour(base_url, db_path, page)
    aside = to_playwright(page, ASIDE)
    expect(aside).to_have_attribute("data-guide-peek", "closed")
    boxes = _settled_boxes(page)
    card = boxes["card"]
    assert card[3] <= boxes["view"][3], f"the peek is under the tab bar: {boxes}"
    assert card[3] - card[1] <= PEEK_MAX, f"collapsed peek taller than the spec: {boxes}"
    # collapsed: the step line, the active point's line, the point stepper and expand, and pause
    # (AC2 keeps it)
    expect(to_playwright(page, role("listitem").inside(ASIDE)).nth(0)).to_be_visible()
    expect(to_playwright(page, role("listitem").inside(ASIDE)).nth(1)).to_be_hidden()
    expect(to_playwright(page, role("button", "pause").inside(ASIDE))).to_be_in_viewport()
    for name in ("Previous point", "Next point"):
        expect(to_playwright(page, role("button", name).inside(ASIDE))).to_be_in_viewport()
    count = to_playwright(page, by_testid("guide-point-count").inside(ASIDE))
    expect(count).to_be_hidden()  # the stepper's count is hidden in the collapsed peek
    toggle = to_playwright(page, role("button", "Show all points").inside(ASIDE))
    expect(toggle).to_have_attribute("aria-expanded", "false")
    toggle.click()
    expect(aside).to_have_attribute("data-guide-peek", "open")
    opened = _settled_boxes(page)["card"]
    assert opened[3] - opened[1] <= 800 * 0.5, f"open peek taller than half the screen: {opened}"
    expect(to_playwright(page, role("button", "Show one point").inside(ASIDE))).to_have_attribute(
        "aria-expanded", "true"
    )
    expect(count).to_have_text(
        f"1 of {len(_listed(page))}"
    )  # every point the card lists, not only the drawn holes
    # open: every point listed, the actions in reach at the sheet's foot
    expect(to_playwright(page, role("listitem").inside(ASIDE)).nth(1)).to_be_visible()
    expect(to_playwright(page, role("button", "skip").inside(ASIDE))).to_be_in_viewport()


def test_a_short_landscape_screen_docks_the_card_as_a_rail(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": 667, "height": 375})
    _accounts_tour(base_url, db_path, page)
    boxes = _settled_boxes(page)
    card = boxes["card"]
    assert card[1] >= 0 and card[3] <= 375, f"rail outside the viewport: {boxes}"
    assert card[3] <= boxes["view"][3], f"the rail runs over the tab bar: {boxes}"
    # only the body scrolls: the stepper and the step's actions stay inside the rail, in view
    for name in ("Previous point", "Next point", "skip", NEXT_NAME):
        button = to_playwright(page, role("button", name, exact=True).inside(ASIDE))
        expect(button).to_be_in_viewport()
        b = button.bounding_box()
        assert b is not None
        assert card[1] <= b["y"] and b["y"] + b["height"] <= card[3], f"{name} {b} outside {card}"
    assert card[2] - card[0] <= 300, f"rail wider than --guide-rail-w: {boxes}"
    expect(to_playwright(page, role("button", "pause").inside(ASIDE))).to_be_in_viewport()
    step = page.evaluate(f"(s) => ({BOX})(document.querySelector(s))", ".rd-guide-card__step")
    assert step[1] >= 0, f"the step counter is above the viewport: {step}"
    _assert_clear(boxes)


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (1024, 768), (667, 375), (375, 800)])
def test_the_stepper_moves_the_active_point_and_the_card_stays_clear(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": height})
    _accounts_tour(base_url, db_path, page)
    listed = _listed(page)
    assert _settled_boxes(page)["n"] == listed[0]
    earlier = to_playwright(page, role("button", "Previous point").inside(ASIDE))
    following = to_playwright(page, role("button", "Next point").inside(ASIDE))
    expect(earlier).to_be_disabled()  # the first point: nothing before it
    for n in listed[1:]:  # a hidden point becomes the active one when the stepper reaches it
        following.click()
        boxes = _settled_boxes(page)
        assert boxes["n"] == n
        _assert_clear(boxes)
    expect(following).to_be_disabled()  # the last point
    earlier.click()
    assert _settled_boxes(page)["n"] == listed[-2]
    expect(following).to_be_enabled()


# a smooth scroll of the page, sampling the card's corner every frame until scrollend
_SCROLL_SAMPLES = """async () => {
  const aside = document.querySelector('[data-guide-card] .rd-guide-card');
  const ended = new Promise((r) => addEventListener('scrollend', r, { once: true }));
  scrollTo({ top: 400, behavior: 'smooth' });
  const seen = [];
  for (let i = 0; i < 240 && scrollY < 399; i++) {
    await new Promise((r) => requestAnimationFrame(r));
    seen.push(aside.dataset.guideAt);
  }
  await ended;
  return seen;
}"""


def test_the_collapsed_peek_keeps_the_step_line_and_now_on_line_apart(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#756: the step line and `now on Accounts` sit on separate lines, no overprint at 375."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": 375, "height": 800})
    _accounts_tour(base_url, db_path, page)
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-peek", "closed")
    step = to_playwright(page, by_testid("guide-top-line").inside(ASIDE))
    where = to_playwright(page, by_testid("guide-where").inside(ASIDE))
    expect(where).to_have_text("now on Accounts")
    expect(step).to_be_visible()
    a = step.bounding_box()
    b = where.bounding_box()
    assert a is not None
    assert b is not None
    first = [a["x"], a["y"], a["x"] + a["width"], a["y"] + a["height"]]
    second = [b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"]]
    # one line above the other (sub-pixel line-height rounding aside), never the same cell
    assert second[1] >= first[3] - 0.5, (first, second)
    card = _box(page, ".rd-guide-card")
    assert card[3] - card[1] <= PEEK_MAX + 16, f"the peek grew past the spec: {card}"


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (375, 800)])
def test_the_open_card_puts_now_on_on_its_own_row(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    """#756: in the open card the step line and `now on` share no y-range (the step boards)."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": height})
    _accounts_tour(base_url, db_path, page)
    if width < 768:
        to_playwright(page, role("button", "Show all points").inside(ASIDE)).click()
        expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-peek", "open")
    step = to_playwright(page, by_testid("guide-top-line").inside(ASIDE)).bounding_box()
    where = to_playwright(page, by_testid("guide-where").inside(ASIDE)).bounding_box()
    assert step is not None
    assert where is not None
    assert where["y"] >= step["y"] + step["height"] - 0.5, (step, where)


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (375, 800)])
def test_link_buttons_skip_and_back_are_underlined(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    """#756: the boards underline the guide's link buttons."""
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": height})
    _start(base_url, page, skips=2)  # on to categories: it offers both `back` and `skip`
    page.goto(f"{base_url}/settings?tab=categories")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    lines = {}
    for name in ("skip", "back"):
        button = to_playwright(page, role("button", name, exact=True).inside(ASIDE))
        if button.count():
            lines[name] = button.evaluate("(el) => getComputedStyle(el).textDecorationLine")
    assert "skip" in lines, lines  # the step always offers skip
    assert all("underline" in line for line in lines.values()), lines


def test_two_toasts_at_375_never_cover_the_ringed_control(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#756: two toasts in a row stay clear of the control the guide rings."""
    base_url, _ = live_server
    page.set_viewport_size({"width": 375, "height": 800})
    _start(base_url, page, skips=2)
    page.goto(f"{base_url}/settings?tab=categories")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    wait_for_htmx(page)
    expect(to_playwright(page, new_category)).to_have_class(TARGET)
    page.evaluate(
        """() => ['one saved', 'two saved'].forEach((message) =>
          document.dispatchEvent(new CustomEvent('toast', { detail: { message } })))"""
    )
    expect(to_playwright(page, by_id("toast-root"))).to_contain_text("two saved")
    ringed = _box(page, "[data-guide-target=new-category]")
    toasts = _boxes(page, "#toast-root .rd-toast")
    assert len(toasts) == 2
    for toast in toasts:
        assert not _overlap(ringed, toast), f"a toast {toast} covers the ringed control {ringed}"


def test_the_corner_holds_during_a_scroll_and_re_places_at_its_end(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": 1440, "height": 700})
    _accounts_tour(base_url, db_path, page)
    for name in ("Travel", "Bills", "Cash"):  # a page long enough to scroll 400 px
        form: dict[str, str | float | bool] = {
            "name": name,
            "currency": "PLN",
            "opening_balance": "10.00",
        }
        assert page.request.post(f"{base_url}/accounts", form=form).ok
    page.reload()
    to_playwright(page, pin(1)).wait_for(state="attached")
    start = _settled_boxes(page)
    corner = to_playwright(page, ASIDE).get_attribute("data-guide-at")
    seen: list[str] = page.evaluate(_SCROLL_SAMPLES)
    assert len(seen) >= 3, seen  # the scroll ran over several frames
    assert set(seen) == {corner}, f"the card moved during the scroll: {seen}"
    end = _settled_boxes(page)
    assert end["hole"] != start["hole"]  # the page did scroll
    assert _area(end["card"], end["hole"]) == 0, f"card covers the hole after the scroll: {end}"
