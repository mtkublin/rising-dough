"""E2E: the spotlight on a tour step (#339, ADR-0192, docs/design/guide).

The ledger tour (#342/#347) is not built on this stack, so the slots are injected on /accounts,
whose ``accounts_tour`` step already shows numbered card lines; the page carries what the tours
will carry (``data-guide-pin="n"`` elements with a numbered pin inside).
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe, server_clock
from tests.ui_map.locator import by_hole, by_id, by_testid, role, to_playwright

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
    for _ in range(1):  # account: on to accounts_tour (v2 step 2)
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
    # at rest: the fixture's slots touch, so one hole holds both pins, unringed
    merged = to_playwright(page, by_hole(2))
    expect(merged).to_have_count(1)
    expect(merged).to_have_attribute("data-testid", "guide-hole-1")
    expect(merged).to_have_attribute("data-ring", "off")

    to_playwright(page, LINES).nth(1).focus()
    # the focused point rings the hole that holds it; no veil hides a neighbour
    expect(merged).to_have_attribute("data-ring", "on")
    expect(to_playwright(page, by_testid("guide-veil-1"))).to_have_count(0)
    expect(to_playwright(page, by_testid("guide-veil-2"))).to_have_count(0)
    expect(to_playwright(page, SLOT_2).get_by_text("2", exact=True)).to_have_class(
        "rd-guide-pin rd-guide-pin--on"
    )
    expect(to_playwright(page, SLOT_1).get_by_text("1", exact=True)).to_have_class("rd-guide-pin")
    # the merged hole is the union of both boxes, 6 px (--guide-hole-pad) larger each side, rx 18
    box_1 = to_playwright(page, SLOT_1).bounding_box()
    box_2 = to_playwright(page, SLOT_2).bounding_box()
    assert box_1 is not None
    assert box_2 is not None
    assert float(merged.get_attribute("x") or "0") == round(min(box_1["x"], box_2["x"]) - 6)
    assert float(merged.get_attribute("rx") or "0") == 18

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
          const bottom = Math.round(slot.bottom + 6);  // the hole's padding
          const lap = card.left < slot.right + 6 && slot.left - 6 < card.right;
          return [bottom, (lap && card.top > innerHeight / 2 ? card.top : innerHeight) - 16];
        }"""
    )
    assert floor - 2 <= hole_bottom <= floor + 1, (hole_bottom, floor)


_GEOMETRY = """() => {
  const holes = [...document.querySelectorAll('[data-testid^="guide-hole-"]')].map((e) => {
    const r = e.getBoundingClientRect();
    return { n: e.dataset.testid.split('-').pop(), box: [r.left, r.top, r.right, r.bottom] };
  });
  const badges = [];
  const covered = [];
  for (const el of document.querySelectorAll('[data-guide-pin-on]')) {
    const s = el.getBoundingClientRect();
    const cs = getComputedStyle(el, '::after');
    if (!s.width || cs.content === 'none') continue;
    const w = parseFloat(cs.width);
    const own = getComputedStyle(el).position !== 'static';
    const cb = (own ? el : el.offsetParent).getBoundingClientRect();
    const [tx, ty] = cs.translate === 'none' ? [0, 0] : cs.translate.split(' ').map(parseFloat);
    const l = cb.left + parseFloat(cs.left) + tx;
    const t = cb.top + parseFloat(cs.top) + (ty || 0);
    const box = [l, t, l + w, t + parseFloat(cs.height)];
    badges.push({ n: el.dataset.guidePin, box });
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.textContent.trim() || node.parentElement.closest('.rd-guide-pin')) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const r of range.getClientRects()) {
        // the glyphs the slot shows: the text box clipped to the slot's own box
        const g = [
          Math.max(r.left, s.left), Math.max(r.top, s.top),
          Math.min(r.right, s.right), Math.min(r.bottom, s.bottom),
        ];
        // 0.5 px tolerance: a float touch on flat demo data is no overlap (#801)
        const e = 0.5;
        if (box[0] < g[2] - e && g[0] + e < box[2] && box[1] < g[3] - e && g[1] + e < box[3]) {
          covered.push([el.dataset.guidePin, node.textContent.trim()]);
        }
      }
    }
  }
  const clipped = [];
  for (const b of badges) {
    const slot = document.querySelector(`[data-guide-pin-on][data-guide-pin="${b.n}"]`);
    let up = slot;  // a slot that clips itself counts too
    while (up && up !== document.documentElement) {
      const o = getComputedStyle(up);
      if (o.overflowX !== 'visible' || o.overflowY !== 'visible') break;
      up = up.parentElement;
    }
    if (!up || up === document.documentElement) continue;
    const c = up.getBoundingClientRect();
    const [l, t, r, bt] = b.box;
    const rho = parseFloat(getComputedStyle(up).borderTopLeftRadius) || 0;
    const outside = ([x, y]) => Math.hypot(
      x - Math.min(Math.max(x, c.left + rho), c.right - rho),
      y - Math.min(Math.max(y, c.top + rho), c.bottom - rho),
    ) > rho + 0.5;  // a corner point outside the clip's rounded rect is cut off (#801)
    if ([[l, t], [r, t], [l, bt], [r, bt]].some(outside)) {
      clipped.push([b.n, b.box, [c.left, c.top, c.right, c.bottom]]);
    }
  }
  return { holes, badges, covered, clipped };
}"""


def _hit(a: list[float], b: list[float]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _seed_tours(base_url: str, db_path: Path, page: Page) -> None:
    """Two accounts, three categories, entries, two planned and a budget for the tours' slots."""
    post = page.request.post
    for name, opening in (("Everyday", "4240.00"), ("Savings", "12000.00")):
        form: dict[str, str | float | bool] = {
            "name": name,
            "currency": "PLN",
            "opening_balance": opening,
        }
        assert post(f"{base_url}/accounts", form=form).ok
    for name, direction in (("Salary", "income"), ("Groceries", "expense"), ("Rent", "expense")):
        assert post(f"{base_url}/categories", form={"name": name, "direction": direction}).ok
    account = str(db_probe.account_id(db_path, "Everyday"))
    today = server_clock.today()
    for name, amount, day, planned in (
        ("Salary", "5000.00", today, False),
        ("Groceries", "123.45", today, False),
        ("Rent", "1800.00", today, False),
        ("Groceries", "80.00", today + timedelta(days=3), True),
        ("Rent", "1800.00", today + timedelta(days=9), True),
    ):
        form = {
            "operation_date": day.isoformat(),
            "category_id": str(db_probe.category_id(db_path, name)),
            "account_id": account,
            "amount": amount,
            "description": f"{name} {day.isoformat()}",
        }
        assert post(f"{base_url}/{'planned' if planned else 'transactions'}", form=form).ok
    for name, amount in (("Groceries", "900.00"), ("Rent", "1800.00")):
        category = db_probe.category_id(db_path, name)
        assert post(f"{base_url}/budget/defaults/{category}", form={"amount": amount}).ok


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (1024, 768), (375, 800)])
@pytest.mark.parametrize(
    ("skips", "path"),
    [
        (1, "/accounts"),
        (10, "/plan?tab=budget"),
        (8, "/ledger?view=upcoming"),
        (0, "/plan?tab=budget>forecast"),
    ],
    ids=["accounts", "budget", "upcoming", "forecast"],
)
def test_neighbouring_rings_and_badges_never_overlap(
    page: Page,
    live_server: tuple[str, Path],
    *,
    width: int,
    height: int,
    skips: int,
    path: str,
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": height})
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok
    _seed_tours(base_url, db_path, page)
    if ">" in path:  # seeded data ticks steps by itself: skip until the ripple step shows
        for _ in range(14):
            page.goto(f"{base_url}{path.split('>', maxsplit=1)[0]}")
            if to_playwright(page, ASIDE).get_attribute("data-guide-step") == "ripple":
                break
            assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}{path.split('>', maxsplit=1)[0]}")
    if ">" in path:  # the forecast slots show once the tab is open (step 13 ripple)
        page.get_by_role("link", name="forecast", exact=True).click()
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(400)  # the card re-places at scroll end
    seen = 0
    for _ in range(8):  # every point, one at a time through the stepper
        geo = page.evaluate(_GEOMETRY)
        for group in (geo["holes"], geo["badges"]):
            for i, a in enumerate(group):
                for b in group[i + 1 :]:
                    assert not _hit(a["box"], b["box"]), f"{a} overlaps {b}"
        assert geo["covered"] == [], f"a badge covers text: {geo['covered']}"
        assert geo["clipped"] == [], f"a badge is clipped by its scroll box: {geo['clipped']}"
        under = page.evaluate(_UNDER, ["net worth", "projected balance"])
        assert under == {}, f"a badge covers a hero label or sits under the bar: {under}"
        seen += len(geo["holes"])
        nxt = page.get_by_role("button", name="Next point")
        if nxt.count() == 0 or not nxt.first.is_enabled():
            break
        nxt.first.click()
        page.wait_for_timeout(400)
    assert seen > 0


_UNDER = """(texts) => {
  const out = {};
  for (const el of document.querySelectorAll('[data-guide-pin-on]')) {
    const cs = getComputedStyle(el, '::after');
    if (cs.content === 'none') continue;
    const own = getComputedStyle(el).position !== 'static';
    const cb = (own ? el : el.offsetParent).getBoundingClientRect();
    const [tx, ty] = cs.translate === 'none' ? [0, 0] : cs.translate.split(' ').map(parseFloat);
    const l = cb.left + parseFloat(cs.left) + tx;
    const t = cb.top + parseFloat(cs.top) + (ty || 0);
    const b = [l, t, l + parseFloat(cs.width), t + parseFloat(cs.height)];
    for (const wall of ['.rd-tabbar', '[data-guide-card] .rd-guide-card:not([popover])']) {
      const w = document.querySelector(wall)?.getBoundingClientRect();
      const hit = w && b[0] < w.right && w.left < b[2] && b[1] < w.bottom && w.top < b[3];
      if (hit && el.hasAttribute('data-guide-active')) {
        (out[el.dataset.guidePin] ||= []).push('under the bar');
      }
    }
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = node.textContent.trim();
      if (!texts.some((x) => text.includes(x))) continue;
      if (node.parentElement.closest('[data-guide-card]')) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const r of range.getClientRects()) {
        const e = 0.5;
        if (b[0] < r.right - e && r.left + e < b[2] && b[1] < r.bottom - e && r.top + e < b[3]) {
          (out[el.dataset.guidePin] ||= []).push(text);
        }
      }
    }
  }
  return out;
}"""


def _set_aside(base_url: str, db_path: Path, page: Page) -> None:
    """One set-aside, so the account row shows its `free` amount."""
    assert page.request.post(
        f"{base_url}/goals",
        form={
            "kind": "envelope",
            "name": "Emergency fund",
            "target_amount": "5000.00",
            "currency": "PLN",
            "deadline": "",
            "color": "",
            "note": "",
        },
    ).ok
    goal_id = db_probe.rows(db_path, "SELECT id FROM goals")[0][0]
    assert page.request.post(
        f"{base_url}/goals/{goal_id}/allocate",
        form={
            "account_id": str(db_probe.account_id(db_path, "Savings")),
            "amount": "500.00",
            "op_date": server_clock.today().isoformat(),
        },
    ).ok


def _start_tour(page: Page, base_url: str, skips: int, path: str) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}{path}")
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(500)  # the card re-places at scroll end, the badges flip after


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (1024, 768), (375, 800)])
def test_rules_tour_merges_the_touching_holes_and_clears_the_next_date(
    page: Page, live_server: tuple[str, Path], *, width: int, height: int
) -> None:
    """#801: holes 3 and 4 merge when closer than 12 px; badge 2 is off the date."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": height})
    _seed_tours(base_url, db_path, page)
    assert page.request.post(
        f"{base_url}/recurring",
        form={
            "cadence": "monthly",
            "start_date": server_clock.today().isoformat(),
            "category_id": str(db_probe.category_id(db_path, "Rent")),
            "account_id": str(db_probe.account_id(db_path, "Everyday")),
            "default_amount": "1800.00",
            "default_description": "Rent rule",
        },
    ).ok
    assert page.request.post(  # the pay rule: pin 2 (next date) and the formula pin 3 need it
        f"{base_url}/recurring",
        form={
            "cadence": "monthly",
            "start_date": server_clock.today().isoformat(),
            "category_id": str(db_probe.category_id(db_path, "Salary")),
            "account_id": str(db_probe.account_id(db_path, "Everyday")),
            "default_amount": "5000.00",
            "default_description": "Pay rule",
        },
    ).ok
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(14):  # seeded data ticks steps by itself: skip until the rules step shows
        page.goto(f"{base_url}/plan/rules")
        if to_playwright(page, ASIDE).get_attribute("data-guide-step") == "rules":
            break
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(500)
    geo = page.evaluate(_GEOMETRY)
    assert geo["clipped"] == [], f"a badge is cut by the hero's rounded corner: {geo['clipped']}"
    ids = [h["n"] for h in geo["holes"]]
    holes_ns = page.evaluate(
        "() => [...document.querySelectorAll('[data-testid^=\"guide-hole-\"]')]"
        ".map((e) => [e.dataset.ns, e.getAttribute('x'), e.getAttribute('y')])"
    )
    slots = page.evaluate(
        "() => [...document.querySelectorAll('[data-guide-pin]')].map((e) => {"
        " const r = e.getBoundingClientRect();"
        " return [e.dataset.guidePin, e.tagName, r.width, r.height]; })"
    )
    # D3: two points closer than 12 px share a hole and a `3·4` badge; further apart (the phone
    # stacks the formula toggle above the row menu) each keeps its own hole and badge
    badge_names = page.evaluate(
        "() => [...document.querySelectorAll('[data-guide-pin-on]')]"
        ".map((e) => e.dataset.guideBadge)"
    )
    if width >= 768:
        assert "4" not in ids and "3" in ids, (ids, holes_ns, slots)
        assert "3·4" in badge_names, (badge_names, geo["holes"])
        hole = next(h for h in geo["holes"] if h["n"] == "3")["box"]
        badge = next(b for b in geo["badges"] if b["n"] == "3")["box"]
        # the `3·4` badge is at the merged hole's top-left corner (its slots' corner, 6 px in)
        # or at a flipped corner, never at slot 3's own anchor in the middle of the hole
        assert abs(badge[2] - (hole[0] + 6)) <= 2 or abs(badge[0] - (hole[2] - 6)) <= 2, (
            hole,
            badge,
        )
    else:
        assert {"3", "4"} <= set(ids), (ids, holes_ns, slots)
        assert "3·4" not in badge_names, badge_names
    nexts = page.evaluate("() => document.querySelector('[data-guide-pin=\"2\"]').textContent")
    under = page.evaluate(_UNDER, [nexts.strip()])
    assert "2" not in under, under
    # the stepper still visits each point
    seen = []
    for _ in range(6):
        seen.append(
            page.evaluate("() => document.querySelector('[data-guide-point-count]').textContent")
        )
        nxt = page.get_by_role("button", name="Next point")
        if nxt.count() == 0 or not nxt.first.is_enabled():
            break
        nxt.first.click()
        page.wait_for_timeout(300)
    assert len(seen) == 4, seen


@pytest.mark.parametrize("width", [1440, 1024])
def test_accounts_badges_stay_off_free_and_net_worth(
    page: Page, live_server: tuple[str, Path], *, width: int
) -> None:
    """#801: badge 2 is off the set-aside 'free' amount and badge 6 off 'net worth'."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": 800})
    _seed_tours(base_url, db_path, page)
    _set_aside(base_url, db_path, page)
    _start_tour(page, base_url, 1, "/accounts")
    assert page.evaluate("() => document.body.innerText.includes('free')")
    under = page.evaluate(_UNDER, ["free", "net worth"])
    assert under == {}, under
