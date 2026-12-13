"""Levi motion: one-shot classes with motion on, none with reduced motion (T-GS18d, ADR-0123).

App target only: the handoff mockup has no server to answer the check-in.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe, server_clock
from tests.ui_map import starter as starter_ui
from tests.ui_map.locator import role, to_playwright

pytestmark = pytest.mark.e2e

_BADGE_IS_FED = (
    "() => document.getElementById('starter-badge').firstElementChild.hasAttribute('data-fed')"
)
# records every class a Levi ever gets: the one-shot classes are gone again by the time we look
_WATCH = """() => {
  window.__levi = new Set();
  const note = (el) => {
    if (!el.classList || !el.classList.contains('rd-starter')) return;
    const who = el.id || el.classList[1];
    el.classList.forEach((c) => window.__levi.add(`${who}:${c}`));
  };
  new MutationObserver((rows) => rows.forEach((r) => {
    note(r.target);
    r.addedNodes.forEach((n) => {
      if (n.querySelectorAll) n.querySelectorAll('.rd-starter').forEach(note);
    });
  })).observe(document.body, {subtree: true, childList: true, attributes: true});
}"""
_NO_ONE_SHOTS = "() => !document.querySelector('.rd-starter--fed, .rd-starter--waking')"


def _seed(base_url: str, db_path: Path, page: Page, *, entry_days_ago: int | None) -> None:
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "100.00"},
    ).ok
    assert page.request.post(
        f"{base_url}/categories", form={"name": "Groceries", "direction": "expense"}
    ).ok
    if entry_days_ago is not None:
        day = server_clock.today() - timedelta(days=entry_days_ago)
        assert page.request.post(
            f"{base_url}/transactions",
            form={
                "operation_date": day.isoformat(),
                "category_id": str(db_probe.category_id(db_path, "Groceries")),
                "account_id": str(db_probe.account_id(db_path, "Checking")),
                "amount": "12.34",
                "description": "motion-seed",
            },
        ).ok


def _sync_badge(base_url: str, page: Page) -> None:
    """A page render syncs nothing (D-BADGE): the badge refetch does, and wakes the starter."""
    assert page.request.get(f"{base_url}/starter/badge", headers={"HX-Request": "true"}).ok


def _check_in(page: Page) -> None:
    with page.expect_response(lambda r: r.url.endswith("/starter/badge")):
        to_playwright(page, starter_ui.check_in).click()


def test_reduced_motion_runs_no_animation_after_a_feed(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="reduce")
    _seed(base_url, db_path, page, entry_days_ago=1)
    _sync_badge(base_url, page)
    page.goto(f"{base_url}/today")
    _check_in(page)
    page.wait_for_function(_BADGE_IS_FED)
    # the fed state is shown at once: no class, no running animation
    expect(to_playwright(page, starter_ui.badge)).to_be_visible()
    # htmx's own settle transition may still be ending: what must hold is that nothing keeps running
    page.wait_for_function("() => document.getAnimations().length === 0", timeout=2000)
    assert page.evaluate(_NO_ONE_SHOTS)


def test_a_feeding_check_in_flashes_the_card_and_the_class_leaves(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="no-preference")
    _seed(base_url, db_path, page, entry_days_ago=1)
    _sync_badge(base_url, page)
    page.goto(f"{base_url}/today")
    page.evaluate(_WATCH)
    _check_in(page)
    page.wait_for_function("() => window.__levi.has('starter-art:rd-starter--fed')")
    page.wait_for_function("() => window.__levi.has('rd-starter--badge:rd-starter--fed')")
    page.wait_for_function(_NO_ONE_SHOTS)  # animationend took the classes off again


def test_the_badge_and_the_card_wake_when_activity_arrives_and_the_class_leaves(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="no-preference")
    _seed(base_url, db_path, page, entry_days_ago=None)
    page.goto(f"{base_url}/today")
    assert page.get_attribute("#starter-badge .rd-starter", "data-state") == "dormant"
    page.evaluate(_WATCH)
    # a real entry through the service, then the event the app fires after a save
    assert page.request.post(
        f"{base_url}/transactions",
        form={
            "operation_date": server_clock.today().isoformat(),
            "category_id": str(db_probe.category_id(db_path, "Groceries")),
            "account_id": str(db_probe.account_id(db_path, "Checking")),
            "amount": "12.34",
            "description": "wake-seed",
        },
    ).ok
    page.evaluate("() => window.htmx.trigger(document.body, 'starter-changed')")
    page.wait_for_function("() => window.__levi.has('rd-starter--badge:rd-starter--waking')")
    page.wait_for_function("() => window.__levi.has('starter-art:rd-starter--waking')")
    page.wait_for_function(_NO_ONE_SHOTS)
    # the waking flash is the flash: --fed is skipped on the same element
    assert not page.evaluate("() => window.__levi.has('rd-starter--badge:rd-starter--fed')")
    page.wait_for_function(_NO_ONE_SHOTS)
    assert page.get_attribute("#starter-badge .rd-starter", "data-state") != "dormant"


# the state each Levi still shows the moment its lid-out class first appears (T-MT88)
_WATCH_LID = """() => {
  window.__lid = {};
  new MutationObserver((rows) => rows.forEach((r) => {
    const el = r.target;
    if (el.classList && el.classList.contains('rd-starter--lid-out')) {
      const who = el.id || el.classList[1];
      if (!(who in window.__lid)) window.__lid[who] = el.dataset.state;
    }
  })).observe(document.body, {subtree: true, attributes: true, attributeFilter: ['class']});
}"""
_ART_AWAKE = "() => document.getElementById('starter-art').dataset.state !== 'dormant'"


def _wake_with_entry(base_url: str, db_path: Path, page: Page) -> None:
    assert page.request.post(
        f"{base_url}/transactions",
        form={
            "operation_date": server_clock.today().isoformat(),
            "category_id": str(db_probe.category_id(db_path, "Groceries")),
            "account_id": str(db_probe.account_id(db_path, "Checking")),
            "amount": "12.34",
            "description": "lid-seed",
        },
    ).ok
    page.evaluate("() => window.htmx.trigger(document.body, 'starter-changed')")


def test_the_lid_blinks_out_on_the_dormant_art_before_the_swap(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="no-preference")
    _seed(base_url, db_path, page, entry_days_ago=None)
    page.goto(f"{base_url}/today")
    page.evaluate(_WATCH_LID)
    _wake_with_entry(base_url, db_path, page)
    page.wait_for_function("() => 'starter-art' in window.__lid")
    # the outgoing art was still the dormant one when the lid started to blink out
    assert page.evaluate("() => window.__lid['starter-art']") == "dormant"
    page.wait_for_function(_ART_AWAKE)
    page.wait_for_function(_NO_ONE_SHOTS)


# every animation frame across the wake-up swap: the highest opacity among the stills in the
# card's slot (the art and the fading clone of the old one); an empty slot reads 0 (T-MT97)
_SAMPLE_SLOT = """() => {
  window.__slot = [];
  window.__slot_done = false;
  window.__two = 0;
  let calm = 0;
  const tick = () => {
    const stills = [...document.querySelectorAll(
      '.rd-levi #starter-art, .rd-levi .rd-starter__swap')];
    const opacity = (el) => Number(getComputedStyle(el).opacity);
    const top = stills.length ? Math.max(...stills.map(opacity)) : -1;
    window.__slot.push(top);
    if (stills.length > 1) window.__two += 1;
    const art = document.getElementById('starter-art');
    const awake = art && art.dataset.state !== 'dormant';
    calm = awake && stills.length === 1 ? calm + 1 : 0;
    if (calm > 30 || window.__slot.length > 600) window.__slot_done = true;
    else requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}"""


def test_the_card_art_never_empties_across_the_wake_up_crossfade(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="no-preference")
    _seed(base_url, db_path, page, entry_days_ago=None)
    page.goto(f"{base_url}/today")
    page.evaluate(_SAMPLE_SLOT)
    _wake_with_entry(base_url, db_path, page)
    page.wait_for_function("() => window.__slot_done", timeout=10000)
    samples = page.evaluate("() => window.__slot")
    assert page.evaluate(_ART_AWAKE)
    assert min(samples) >= 0.95, samples
    # the old still was really laid over the new one for a while: some frame had two stills
    assert page.evaluate("() => window.__two") >= 5


# the header badge on a page without starter-motion.css: every frame of the wake-up swap, the badge
# box, the fading clone's box and the highest opacity of the two (T-MT97)
_SAMPLE_BADGE = """() => {
  const badge = () => document.querySelector('#starter-badge .rd-starter:not(.rd-starter__swap)');
  const box = (el) => {
    const r = el.getBoundingClientRect();
    return [r.left, r.top, r.width, r.height];
  };
  window.__start = box(badge());
  window.__frames = [];
  window.__badge_done = false;
  let calm = 0;
  const tick = () => {
    const now = badge();
    const clones = [...document.querySelectorAll('#starter-badge .rd-starter__swap')];
    const opacity = (el) => Number(getComputedStyle(el).opacity);
    window.__frames.push({
      awake: now.dataset.state !== 'dormant',
      box: box(now),
      clones: clones.map(box),
      top: Math.max(opacity(now), ...clones.map(opacity)),
    });
    calm = now.dataset.state !== 'dormant' && !clones.length ? calm + 1 : 0;
    if (calm > 20 || window.__frames.length > 600) window.__badge_done = true;
    else requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}"""


def test_the_header_badge_crossfades_in_place_on_a_page_without_the_motion_css(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="no-preference")
    _seed(base_url, db_path, page, entry_days_ago=None)
    page.goto(f"{base_url}/ledger")
    page.evaluate(_SAMPLE_BADGE)
    _wake_with_entry(base_url, db_path, page)
    page.wait_for_function("() => window.__badge_done", timeout=10000)
    start = page.evaluate("() => window.__start")
    frames = page.evaluate("() => window.__frames")
    assert any(f["awake"] for f in frames)
    assert any(f["clones"] for f in frames), "the old badge was never laid over the new one"
    for frame in frames:
        assert frame["top"] >= 0.95, frame
        # the new badge never moves, and the clone sits exactly on it
        assert all(abs(a - b) <= 1 for a, b in zip(frame["box"], start, strict=True)), frame
        for clone in frame["clones"]:
            assert all(abs(a - b) <= 1 for a, b in zip(clone, frame["box"], strict=True)), frame


def test_reduced_motion_swaps_the_wake_up_at_once_without_a_lid_blink(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="reduce")
    _seed(base_url, db_path, page, entry_days_ago=None)
    page.goto(f"{base_url}/today")
    page.evaluate(_WATCH_LID)
    _wake_with_entry(base_url, db_path, page)
    page.wait_for_function(_ART_AWAKE, timeout=1000)
    assert page.evaluate("() => window.__lid") == {}


def test_card_and_badge_show_one_state_after_a_check_in(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    page.emulate_media(reduced_motion="reduce")
    _seed(base_url, db_path, page, entry_days_ago=1)
    _sync_badge(base_url, page)
    page.goto(f"{base_url}/today")
    _check_in(page)
    page.wait_for_function(_BADGE_IS_FED)
    card = page.get_attribute("#starter-art", "data-state")
    assert card == page.get_attribute("#starter-badge .rd-starter", "data-state")


# every animation frame: the Today card art's opacity (a blank frame reads 0)
_SAMPLE_CARD_ART = """() => {
  window.__art = [];
  const tick = () => {
    const el = document.getElementById('starter-art');
    window.__art.push(el ? Number(getComputedStyle(el).opacity) : -1);
    if (window.__art.length < 120) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}"""


def test_the_card_art_never_blanks_after_the_drawer_closes(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    _seed(base_url, db_path, page, entry_days_ago=1)
    page.goto(f"{base_url}/today")  # the card art renders with the state of this moment
    # more activity after the page render: the drawer opens on a newer state than the card shows
    assert page.request.post(
        f"{base_url}/transactions",
        form={
            "operation_date": server_clock.today().isoformat(),
            "category_id": str(db_probe.category_id(db_path, "Groceries")),
            "account_id": str(db_probe.account_id(db_path, "Checking")),
            "amount": "1.00",
            "description": "more-activity",
        },
    ).ok
    to_playwright(page, starter_ui.badge).click()
    drawer = to_playwright(page, starter_ui.drawer)
    expect(drawer).to_be_visible()
    page.evaluate(_SAMPLE_CARD_ART)
    to_playwright(page, starter_ui.drawer_close).click()
    expect(drawer).to_be_hidden()
    page.wait_for_function("() => window.__art.length >= 120", timeout=10000)
    samples = page.evaluate("() => window.__art")  # the drawer art and the card art differ here
    assert min(samples) == 1.0


_ANY_UNDO = role("button", "Undo")  # an earlier day's undo: its name carries the weekday

# every check-in button of the Levi card: one line, 44 px tall, inside the card (T-MT93)
_CHECK_BUTTONS = """() => [...document.querySelectorAll('.rd-levi__check .rd-btn')].map((b) => {
  const r = b.getBoundingClientRect();
  const box = document.querySelector('.rd-levi').getBoundingClientRect();
  const height = Math.round(r.height);
  return {text: b.textContent.trim(), height, inside: r.right <= box.right + 1};
})"""


def _assert_buttons_one_line(page: Page, expected: set[str]) -> None:
    rows = page.evaluate(_CHECK_BUTTONS)
    assert {row["text"] for row in rows} >= expected
    for row in rows:
        assert row["height"] == 44, row
        assert row["inside"], row


@pytest.mark.parametrize("width", [375, 390])
def test_check_in_buttons_stay_one_line_44px_on_a_phone(
    live_server: tuple[str, Path], page: Page, width: int
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": 800})
    _seed(base_url, db_path, page, entry_days_ago=2)  # yesterday uncovered: the earlier-day link
    _sync_badge(base_url, page)
    page.goto(f"{base_url}/today")
    # open: the check-in button and the earlier-day link
    expect(to_playwright(page, starter_ui.check_in)).to_be_visible()
    _assert_buttons_one_line(page, {"[ nothing to log today ]"})
    # earlier day covered: open button, covered line, undo
    to_playwright(page, starter_ui.earlier_day).click()
    expect(to_playwright(page, _ANY_UNDO)).to_be_visible()
    _assert_buttons_one_line(page, {"[ nothing to log today ]", "undo"})
    # covered today with undo
    to_playwright(page, starter_ui.check_in).click()
    expect(to_playwright(page, starter_ui.undo)).to_be_visible()
    _assert_buttons_one_line(page, {"undo"})


@pytest.mark.parametrize("width", [375, 390])
def test_dormant_log_something_stays_one_line_44px_on_a_phone(
    live_server: tuple[str, Path], page: Page, width: int
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": width, "height": 800})
    _seed(base_url, db_path, page, entry_days_ago=None)
    page.goto(f"{base_url}/today")
    expect(to_playwright(page, starter_ui.log_something)).to_be_visible()
    _assert_buttons_one_line(page, {"[ log something ]"})
