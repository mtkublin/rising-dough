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
from tests.ui_map.locator import by_badge, by_hole, by_id, by_testid, role, to_playwright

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
  add('spot-slot-2', 4, 'slot two');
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
    merged = to_playwright(page, by_hole(4))
    expect(merged).to_have_count(1)
    expect(merged).to_have_attribute("data-testid", "guide-hole-1")
    expect(merged).to_have_attribute("data-ring", "off")

    to_playwright(page, LINES).nth(1).focus()
    # the focused point rings the hole that holds it; no veil hides a neighbour
    expect(merged).to_have_attribute("data-ring", "on")
    expect(to_playwright(page, by_testid("guide-veil-1"))).to_have_count(0)
    expect(to_playwright(page, by_testid("guide-veil-4"))).to_have_count(0)
    expect(to_playwright(page, SLOT_2).get_by_text("4", exact=True)).to_have_class(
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
    expect(to_playwright(page, SLOT_2).get_by_text("4", exact=True)).to_be_visible()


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
  const outside = [];
  for (const el of document.querySelectorAll('[data-testid^="guide-badge-"]')) {
    const r = el.getBoundingClientRect();
    const box = [r.left, r.top, r.right, r.bottom];
    const n = el.dataset.testid.split('-').pop();
    badges.push({ n, at: el.dataset.at, box });
    const hole = holes.find((h) => h.n === n).box;
    const seen = hole[0] >= 0 && hole[1] >= 0 && hole[2] <= innerWidth && hole[3] <= innerHeight;
    if (seen && (box[0] < 0 || box[1] < 0 || box[2] > innerWidth || box[3] > innerHeight)) {
      outside.push([n, box]);
    }
    for (const k of el.dataset.ns.split(' ')) {
      for (const slot of document.querySelectorAll(`[data-guide-pin-on][data-guide-pin="${k}"]`)) {
        const s = slot.getBoundingClientRect();
        const walker = document.createTreeWalker(slot, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          if (!node.textContent.trim() || node.parentElement.closest('.rd-guide-pin')) continue;
          const range = document.createRange();
          range.selectNodeContents(node);
          for (const q of range.getClientRects()) {
            // the glyphs the slot shows: the text box clipped to the slot's own box
            const g = [
              Math.max(q.left, s.left), Math.max(q.top, s.top),
              Math.min(q.right, s.right), Math.min(q.bottom, s.bottom),
            ];
            // 0.5 px tolerance: a float touch on flat demo data is no overlap (#801)
            const e = 0.5;
            if (box[0] < g[2] - e && g[0] + e < box[2] && box[1] < g[3] - e && g[1] + e < box[3]) {
              covered.push([k, node.textContent.trim()]);
            }
          }
        }
      }
    }
  }
  return { holes, badges, covered, outside };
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
        assert geo["outside"] == [], f"a badge of a hole in view leaves it: {geo['outside']}"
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
  for (const el of document.querySelectorAll('[data-testid^="guide-badge-"]')) {
    const n = el.dataset.testid.split('-').pop();
    const r = el.getBoundingClientRect();
    const b = [r.left, r.top, r.right, r.bottom];
    for (const wall of ['.rd-tabbar', '[data-guide-card] .rd-guide-card:not([popover])']) {
      const w = document.querySelector(wall)?.getBoundingClientRect();
      const hit = w && b[0] < w.right && w.left < b[2] && b[1] < w.bottom && w.top < b[3];
      if (hit && el.hasAttribute('data-active')) (out[n] ||= []).push('under the bar');
    }
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = node.textContent.trim();
      if (!texts.some((x) => text.includes(x))) continue;
      if (node.parentElement.closest('[data-guide-card], .rd-guide-badges')) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const q of range.getClientRects()) {
        const e = 0.5;
        if (b[0] < q.right - e && q.left + e < b[2] && b[1] < q.bottom - e && q.top + e < b[3]) {
          (out[n] ||= []).push(text);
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


def _open_rules_tour(base_url: str, db_path: Path, page: Page) -> None:
    """Seed a rent rule and a pay rule, then open /plan/rules on the rules step."""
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


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (1024, 768), (375, 800)])
def test_rules_tour_merges_the_touching_holes_and_clears_the_next_date(
    page: Page, live_server: tuple[str, Path], *, width: int, height: int
) -> None:
    """#801: holes 3 and 4 merge when closer than 12 px; badge 2 is off the date."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": height})
    _open_rules_tour(base_url, db_path, page)
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(500)
    geo = page.evaluate(_GEOMETRY)
    assert geo["covered"] == [], f"a badge covers its target's text: {geo['covered']}"
    assert geo["outside"] == [], f"a badge leaves the viewport: {geo['outside']}"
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
        "() => [...document.querySelectorAll('[data-testid^=\"guide-badge-\"]')]"
        ".map((e) => e.textContent)"
    )
    if width >= 768:
        assert "4" not in ids and "3" in ids, (ids, holes_ns, slots)
        assert "3·4" in badge_names, (badge_names, geo["holes"])
        hole = to_playwright(page, by_hole(4)).bounding_box()
        merged = to_playwright(page, by_badge(4))
        expect(merged).to_have_text("3·4")
        badge = merged.bounding_box()
        assert hole is not None
        assert badge is not None
        # the `3·4` badge's end circle is centred on a corner of the merged hole (the
        # reference's hole-pad + 12 px offset), top-left unless that covers text (D3)
        corner = merged.get_attribute("data-at") or ""
        assert corner in {"tl", "tr", "bl", "br"}, corner
        hx = hole["x"] + (hole["width"] if corner[1] == "r" else 0)
        hy = hole["y"] + (hole["height"] if corner[0] == "b" else 0)
        bx = badge["x"] + (badge["width"] - 12 if corner[1] == "r" else 12)
        assert abs(bx - hx) <= 2, (corner, hole, badge)
        assert abs(badge["y"] + 12 - hy) <= 2, (corner, hole, badge)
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
    _reach_step(
        base_url, page, "accounts_tour", "/accounts"
    )  # a done card off its page has no pins
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(500)  # the card re-places at scroll end, the badges flip after
    assert page.evaluate("() => document.body.innerText.includes('free')")
    under = page.evaluate(_UNDER, ["free", "net worth"])
    assert under == {}, under


# the visible badges (a badge under the card hides): pairs closer than `gap` px to another
# badge or to another point's hole, and any overlap with the card
_CLEARANCE = """(gap) => {
  const box = (r) => [r.left, r.top, r.right, r.bottom];
  const near = (a, b, d) =>
    a[0] < b[2] + d && b[0] < a[2] + d && a[1] < b[3] + d && b[1] < a[3] + d;
  const badges = [...document.querySelectorAll('[data-testid^="guide-badge-"]')]
    .filter((e) => e.getClientRects().length)
    .map((e) => ({ n: e.dataset.testid.split('-').pop(), box: box(e.getBoundingClientRect()) }));
  const holes = [...document.querySelectorAll('[data-testid^="guide-hole-"]')]
    .map((e) => ({ n: e.dataset.testid.split('-').pop(), box: box(e.getBoundingClientRect()) }));
  const aside = document.querySelector('[data-guide-card] .rd-guide-card');
  const card = box(aside.getBoundingClientRect());
  const out = [];
  badges.forEach((a, i) => {
    for (const b of badges.slice(i + 1)) if (near(a.box, b.box, gap)) out.push(['badge', a, b]);
    for (const h of holes) if (h.n !== a.n && near(a.box, h.box, gap)) out.push(['hole', a, h]);
    if (near(a.box, card, 0)) out.push(['card', a, card]);
  });
  return { shown: badges.length, out };
}"""


def _walk_points(page: Page, kinds: set[str]) -> int:
    """Visit every point through the stepper; fail on a clearance of a kind in ``kinds``."""
    shown = 0
    for _ in range(8):
        found = page.evaluate(_CLEARANCE, 4)
        bad = [v for v in found["out"] if v[0] in kinds]
        assert bad == [], bad
        shown += found["shown"]
        nxt = page.get_by_role("button", name="Next point")
        if nxt.count() == 0 or not nxt.first.is_enabled():
            break
        nxt.first.click()
        page.wait_for_timeout(400)
    return shown


def test_accounts_badges_keep_4px_from_each_other_and_other_holes_at_1440(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#801 r5: badges 2 and 4 touched edge to edge; badge 2 sat on hole 4's corner."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": 1440, "height": 900})
    _seed_tours(base_url, db_path, page)
    _set_aside(base_url, db_path, page)
    _reach_step(
        base_url, page, "accounts_tour", "/accounts"
    )  # a done card off its page has no pins
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(500)  # the card re-places at scroll end, the badges flip after
    expect(to_playwright(page, by_badge(2))).to_be_visible()
    assert _walk_points(page, {"badge", "hole"}) > 0


def test_upcoming_badges_never_touch_the_card_at_1024(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#801 r5: hole 6 under the card left half a badge poking out beside it."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": 1024, "height": 768})
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(8):  # as in the overlap test: on to the planned tour, then seed
        assert page.request.post(f"{base_url}/guide/skip").ok
    _seed_tours(base_url, db_path, page)
    page.goto(f"{base_url}/ledger?view=upcoming")
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(500)  # the card re-places at scroll end, the badges after
    assert _walk_points(page, {"card"}) > 0


# every hole at least half visible above the peek (or the viewport's foot) and the badges shown
_SHOWN_BADGES = """() => {
  const peek = document.querySelector('[data-guide-card] .rd-guide-card').getBoundingClientRect();
  const floor = Math.min(peek.top, innerHeight);
  const out = [];
  for (const h of document.querySelectorAll('[data-testid^="guide-hole-"]')) {
    const r = h.getBoundingClientRect();
    const seen = Math.max(0, Math.min(r.bottom, floor) - Math.max(r.top, 0));
    const n = h.dataset.testid.split('-').pop();
    const badge = document.querySelector(`[data-testid="guide-badge-${n}"]`);
    const shown = !!badge && badge.getClientRects().length > 0;
    out.push({ n, half: seen * 2 >= r.height, badge: shown });
  }
  return out;
}"""


def test_rules_tour_first_open_with_reduced_motion_badges_every_visible_hole_at_375(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#801 r6: with no motion the first draw hid the row-menu badge until a scroll."""
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 375, "height": 800})
    _open_rules_tour(base_url, db_path, page)
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-badge-\"]') !== null"
    )
    page.wait_for_timeout(500)  # the card and the page settle; no scroll happens
    holes = page.evaluate(_SHOWN_BADGES)
    assert any(h["half"] for h in holes), holes
    assert [h for h in holes if h["half"] and not h["badge"]] == [], holes


def test_a_dropped_point_still_lights_its_own_slot_on_the_rules_page(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#804: with only a bill (the pay point drops) the line labelled 2 is slot 4, the row menu."""
    base_url, db_path = live_server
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
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(14):
        page.goto(f"{base_url}/plan/rules")
        if to_playwright(page, ASIDE).get_attribute("data-guide-step") == "rules":
            break
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    lines = page.evaluate(
        "() => [...document.querySelectorAll('[data-guide-card] ol.rd-guide-pins li')]"
        ".map((li) => [li.querySelector('.rd-guide-pin').textContent, li.dataset.guideSlot])"
    )
    assert lines[1] == ["2", "4"], lines  # label 2 is slot 4: the pay point (slot 2) dropped
    to_playwright(page, LINES).nth(1).focus()
    page.wait_for_function(
        "() => [...document.querySelectorAll('[data-testid^=\"guide-hole-\"]')]"
        ".some((h) => h.dataset.ring === 'on')"
    )
    lit = page.evaluate(
        "() => [...document.querySelectorAll('[data-testid^=\"guide-hole-\"]')]"
        ".filter((h) => h.dataset.ring === 'on').map((h) => h.dataset.ns)"
    )
    assert any(set(n.split()) >= {"4"} for n in lit), lit
    lit_slots = page.evaluate(
        "() => [...document.querySelectorAll('[data-guide-pin-on]')].map((e) => e.dataset.guidePin)"
    )
    assert set(lit_slots) >= {"4"}, lit_slots
    assert not set(lit_slots) & {"2"}, lit_slots
    assert page.evaluate(_LIT_BADGES) == ["2"]  # the badge carries the line's number, not slot 4


def _reach_step(base_url: str, page: Page, step: str, path: str) -> None:
    """Start the guide and skip until `step` is the card's step on `path`."""
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(14):
        page.goto(f"{base_url}{path}")
        if to_playwright(page, ASIDE).get_attribute("data-guide-step") == step:
            return
        assert page.request.post(f"{base_url}/guide/skip").ok
    raise AssertionError(f"never reached step {step}")


_LIT_HOLES = (
    "() => [...document.querySelectorAll('[data-testid^=\"guide-hole-\"]')]"
    ".filter((h) => h.dataset.ring === 'on').map((h) => h.dataset.ns)"
)


_LIT_BADGES = (
    "() => { const ns = new Set([...document.querySelectorAll('[data-testid^=\"guide-hole-\"]')]"
    ".filter((h) => h.dataset.ring === 'on').map((h) => h.dataset.ns));"
    " return [...document.querySelectorAll('[data-testid^=\"guide-badge-\"]')]"
    ".filter((b) => ns.has(b.dataset.ns)).map((b) => b.textContent); }"
)


def _line_label(page: Page, text: str) -> str:
    line = to_playwright(page, LINES).filter(has_text=text)
    label: str = line.evaluate("(li) => li.querySelector('.rd-guide-pin').textContent")
    return label


def _line_slot(page: Page, text: str) -> str | None:
    expect(to_playwright(page, LINES).filter(has_text=text)).to_have_count(1)  # the done card
    slot: str | None = (
        to_playwright(page, LINES).filter(has_text=text).get_attribute("data-guide-slot")
    )
    return slot


def _lit_slots_after(page: Page, how: str, text: str, expect_slot: str) -> list[str]:
    line = to_playwright(page, LINES).filter(has_text=text)
    if how == "focus":
        line.focus()
    else:
        line.hover()
    page.wait_for_function(
        "(s) => [...document.querySelectorAll('[data-testid^=\"guide-hole-\"]')]"
        ".some((h) => h.dataset.ring === 'on' && h.dataset.ns.split(' ').includes(s))",
        arg=expect_slot,
    )
    return sorted(n for ns in page.evaluate(_LIT_HOLES) for n in ns.split())


@pytest.mark.parametrize("how", ["focus", "hover"])
def test_the_transfer_line_lights_the_transfer_row_amount_on_the_ledger(
    page: Page, live_server: tuple[str, Path], how: str
) -> None:
    """#804: ledger step 5 done, the transfer line (slot 4) lights that amount and no other slot."""
    base_url, db_path = live_server
    _seed_tours(base_url, db_path, page)
    _reach_step(base_url, page, "transfer", "/ledger")
    assert page.request.post(
        f"{base_url}/transactions",
        form={
            "operation_date": server_clock.today().isoformat(),
            "category_id": str(
                db_probe.scalar(
                    db_path,
                    "SELECT MIN(id) FROM categories"
                    " WHERE direction = 'transit' AND deleted_at IS NULL",
                )
            ),
            "account_id": str(db_probe.account_id(db_path, "Everyday")),
            "dest_account_id": str(db_probe.account_id(db_path, "Savings")),
            "amount": "250.00",
            "description": "Move to savings",
        },
    ).ok
    page.goto(f"{base_url}/ledger")
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    assert _line_slot(page, "Your transfer.") == "4"
    assert _lit_slots_after(page, how, "Your transfer.", "4") == ["4"]
    assert page.evaluate(_LIT_BADGES) == [_line_label(page, "Your transfer.")]
    assert page.evaluate(_LIT_BADGES) == ["1"]


@pytest.mark.parametrize("how", ["focus", "hover"])
def test_set_aside_lights_the_goal_amount_on_the_goals_tab(
    page: Page, live_server: tuple[str, Path], how: str
) -> None:
    """#804: goals step 14 done, "Set aside" (slot 6) lights the goal amount, not the goal name."""
    base_url, db_path = live_server
    _seed_tours(base_url, db_path, page)
    _reach_step(base_url, page, "goal", "/plan?tab=goals")
    _set_aside(base_url, db_path, page)
    page.goto(f"{base_url}/plan?tab=goals")
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    assert [_line_slot(page, "Emergency fund."), _line_slot(page, "Set aside.")] == ["2", "6"]
    assert _lit_slots_after(page, how, "Set aside.", "6") == ["6"]
    assert page.evaluate(_LIT_BADGES) == [_line_label(page, "Set aside.")] == ["2"]


def test_accounts_badges_without_a_goal_number_like_the_card_lines(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#804 r2: slots 1, 4, 5, 6 show 1, 2, 3, 4 (the card renumbers after a drop)."""
    base_url, db_path = live_server
    _seed_tours(base_url, db_path, page)
    _reach_step(base_url, page, "accounts_tour", "/accounts")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-testid^=\"guide-badge-\"]').length === 4"
    )
    texts = page.evaluate(
        "() => [...document.querySelectorAll('[data-testid^=\"guide-badge-\"]')]"
        ".map((b) => b.textContent)"
    )
    assert sorted(texts) == ["1", "2", "3", "4"], texts


def test_accounts_tour_at_375_keeps_the_reconcile_line_pinned_to_the_row_menu(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#812, D12: the reconcile control is in the row menu on a phone, so its line stays, says
    so and lights the row \u22ee; every visible line lights a hole and the stepper counts them."""
    base_url, db_path = live_server
    page.set_viewport_size({"width": 375, "height": 800})
    _seed_tours(base_url, db_path, page)
    _reach_step(base_url, page, "accounts_tour", "/accounts")
    page.wait_for_function(
        "() => document.querySelector('[data-testid^=\"guide-hole-\"]') !== null"
    )
    page.wait_for_timeout(500)  # the card re-places at scroll end
    lines = page.evaluate(
        "() => [...document.querySelectorAll("
        "'[data-guide-card] .rd-guide-pins li[data-guide-slot]')]"
        ".filter((li) => !li.hidden).map((li) => ({"
        " slot: li.dataset.guideSlot, text: li.textContent }))"
    )
    assert [line["slot"] for line in lines] == ["1", "4", "5", "6"], lines
    assert "Reconcile is in the account\u2019s \u22ee menu." in " ".join(
        lines[1]["text"].split()
    ), lines
    holes = page.evaluate(
        "() => [...document.querySelectorAll('[data-testid^=\"guide-hole-\"]')]"
        ".map((h) => h.dataset.ns)"
    )
    assert sorted(" ".join(holes).split()) == ["1", "4", "5", "6"], holes  # 4 and 5 share a hole
    count = page.evaluate("() => document.querySelector('[data-guide-point-count]').textContent")
    assert count.endswith("of 4"), count
