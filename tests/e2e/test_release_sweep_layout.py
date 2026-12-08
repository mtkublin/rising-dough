"""E2E: release-sweep layout fixes (SWEEPCSS, T-UR16 follow-up).

At 768 and 1024 the amount column of every wide table is inside its scroll region without
scrolling; at 320 the decorative auth loaf neither overlaps the greeting nor leaves the viewport;
at 320 and 375 the forecast chart and the new-entry recent-chip strip stay inside their containers.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from playwright.sync_api import (
    Browser,
    BrowserContext,
    FloatRect,
    Page,
    StorageState,
    ViewportSize,
)

from tests.e2e import db_probe
from tests.ui_map import entries, ledger, plan_forecast, rd_shell
from tests.ui_map.locator import Locator as UiLocator, role, to_playwright

pytestmark = pytest.mark.e2e

# Every wide table sits in a labelled scroll region; the forecast chart has its own (excluded).
TABLE_REGION = role("region", re.compile(r"^(?!Chart).*\(scrolls sideways\)$"))
AMOUNT_HEADER = re.compile(r"^(amount|balance|net|spent [/] budget|expires)$", re.IGNORECASE)
TABLE_ROUTES = ("/ledger", "/plan", "/forecast", "/accounts", "/settings/security")
CATEGORIES = ("Groceries", "Transport", "Restaurants and takeaway", "Subscriptions", "Savings")
TOLERANCE_PX = 1.0
PROMOTE_LINK = role("link", "promote", exact=True)  # the row's main action (ui_map planned_promote)


def _viewport(width: int) -> ViewportSize:
    return {"width": width, "height": 900}


def _seed(base_url: str, db_path: Path, page: Page) -> None:
    post = page.request.post
    assert post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "1000.00"},
    ).ok
    acc = db_probe.account_id(db_path, "Checking")
    today = datetime.now(tz=UTC).date().isoformat()
    for name in CATEGORIES:
        assert post(f"{base_url}/categories", form={"name": name, "direction": "expense"}).ok
        cat = db_probe.category_id(db_path, name)
        assert post(f"{base_url}/budget/defaults/{cat}", form={"amount": "500.00"}).ok
        assert post(
            f"{base_url}/transactions",
            form={
                "operation_date": today,
                "category_id": cat,
                "account_id": acc,
                "amount": "12.34",
                "description": f"sweep {name}",
            },
        ).ok
    sub = db_probe.category_id(db_path, "Subscriptions")
    due = (datetime.now(tz=UTC).date() + timedelta(days=17)).isoformat()
    assert post(
        f"{base_url}/planned",
        form={
            "operation_date": due,
            "category_id": sub,
            "account_id": acc,
            "amount": "2239.80",
            "description": "sweep planned",
        },
    ).ok
    assert post(
        f"{base_url}/recurring",
        form={
            "cadence": "monthly",
            "start_date": today,
            "category_id": sub,
            "account_id": acc,
            "default_amount": "20.00",
            "default_description": "sweep rule",
        },
    ).ok
    assert post(
        f"{base_url}/recurring",
        form={
            "cadence": "monthly",
            "start_date": today,
            "category_id": sub,
            "account_id": acc,
            "default_amount": "11.31",
            "default_description": "Subscriptions",
        },
    ).ok


@pytest.fixture
def signed_in(
    live_server: tuple[str, Path], page: Page
) -> Iterator[tuple[str, Browser, StorageState]]:
    base_url, db_path = live_server
    _seed(base_url, db_path, page)
    browser = page.context.browser
    assert browser is not None
    yield base_url, browser, page.context.storage_state()


def _context(browser: Browser, width: int, state: StorageState | None) -> BrowserContext:
    if state is None:
        return browser.new_context(viewport=_viewport(width))
    return browser.new_context(viewport=_viewport(width), storage_state=state)


def _box(page: Page, target: UiLocator) -> FloatRect:
    box: FloatRect | None = to_playwright(page, target).first.bounding_box()
    assert box is not None, target
    return box


@pytest.mark.parametrize("width", [768, 1024])
@pytest.mark.parametrize("route", TABLE_ROUTES)
def test_amount_column_is_visible_without_scrolling(
    signed_in: tuple[str, Browser, StorageState], route: str, width: int
) -> None:
    base_url, browser, state = signed_in
    context = _context(browser, width, state)
    try:
        tab = context.new_page()
        tab.goto(f"{base_url}{route}")
        regions = to_playwright(tab, TABLE_REGION)
        assert regions.count() >= 1, route
        for index in range(regions.count()):
            region = regions.nth(index)
            if not region.is_visible():
                continue
            region_box = region.bounding_box()
            assert region_box is not None
            fits = region.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
            assert fits, f"{route} at {width}: table wider than its scroll region"
            headers = region.get_by_role("columnheader", name=AMOUNT_HEADER)
            assert headers.count() >= 1, f"{route}: no amount-like column header"
            for h in range(headers.count()):
                box = headers.nth(h).bounding_box()
                assert box is not None
                assert (
                    box["x"] + box["width"] <= region_box["x"] + region_box["width"] + TOLERANCE_PX
                )
    finally:
        context.close()


def test_auth_loaf_clears_the_greeting_at_320(live_server: tuple[str, Path], page: Page) -> None:
    base_url, _db_path = live_server
    browser = page.context.browser
    assert browser is not None
    context = _context(browser, 320, None)
    try:
        guest = context.new_page()
        guest.goto(f"{base_url}/auth/login")
        greeting = guest.get_by_text("Hello", exact=False).first.bounding_box()
        assert greeting is not None
        # The loaf is aria-hidden art with no role or label, so it is read through the DOM.
        loaf = guest.evaluate(
            """() => {
              const el = document.querySelector('[aria-hidden="true"][class*="loaf"]');
              if (!el || el.getClientRects().length === 0) return null;
              const r = el.getBoundingClientRect();
              return { x: r.x, y: r.y, width: r.width, height: r.height };
            }"""
        )
        if loaf is not None:
            box = loaf
            assert box["x"] + box["width"] <= 320 + TOLERANCE_PX
            overlap_x = (
                box["x"] < greeting["x"] + greeting["width"]
                and greeting["x"] < box["x"] + box["width"]
            )
            overlap_y = (
                box["y"] < greeting["y"] + greeting["height"]
                and greeting["y"] < box["y"] + box["height"]
            )
            assert not (overlap_x and overlap_y)
        assert guest.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    finally:
        context.close()


def test_planned_status_clears_the_promote_button_at_768(
    signed_in: tuple[str, Browser, StorageState],
) -> None:
    base_url, browser, state = signed_in
    context = _context(browser, 768, state)
    try:
        tab = context.new_page()
        tab.goto(f"{base_url}/ledger?view=upcoming&all=1")
        row = to_playwright(tab, ledger.any_planned_row).first
        promote = to_playwright(tab, PROMOTE_LINK.inside(ledger.any_planned_row)).first
        promote_box = promote.bounding_box()
        assert promote_box is not None
        # The status is the fourth cell; its content (text and children) must end before the button.
        status_right: float = row.evaluate(
            """(el) => {
              const cell = el.children[3];
              const range = document.createRange();
              range.selectNodeContents(cell);
              const rights = [range.getBoundingClientRect().right];
              for (const c of cell.querySelectorAll('*')) {
                rights.push(c.getBoundingClientRect().right);
              }
              return Math.max(...rights);
            }"""
        )
        assert status_right <= promote_box["x"] + TOLERANCE_PX
    finally:
        context.close()


def test_category_chips_do_not_clip_in_the_upcoming_table_at_768(
    signed_in: tuple[str, Browser, StorageState],
) -> None:
    base_url, browser, state = signed_in
    context = _context(browser, 768, state)
    try:
        tab = context.new_page()
        tab.goto(f"{base_url}/ledger?view=upcoming&all=1")
        region = to_playwright(tab, TABLE_REGION).first
        clipped: list[str] = region.evaluate(
            """(el) => [...el.querySelectorAll('tbody td span, tbody td a')]
              .filter((c) => c.getClientRects().length && c.scrollWidth > c.clientWidth + 1)
              .map((c) => c.textContent.trim())"""
        )
        assert clipped == []
        names: list[str] = region.evaluate(
            "(el) => [...el.querySelectorAll('tbody tr')].map((r) => r.textContent)"
        )
        assert any("Subscriptions" in n for n in names)
    finally:
        context.close()


def test_forecast_chart_keeps_readable_labels_and_scrolls_inside_its_card(
    signed_in: tuple[str, Browser, StorageState],
) -> None:
    base_url, browser, state = signed_in
    context = _context(browser, 375, state)
    try:
        tab = context.new_page()
        tab.goto(f"{base_url}/forecast")
        container = to_playwright(tab, plan_forecast.chart_scroll)
        container_box = container.bounding_box()
        assert container_box is not None
        assert container_box["x"] + container_box["width"] <= 375 + TOLERANCE_PX
        scroll = container.evaluate(
            "(el) => ({ overflowX: getComputedStyle(el).overflowX,"
            " wide: el.scrollWidth > el.clientWidth })"
        )
        assert scroll == {"overflowX": "auto", "wide": True}
        label_height: float = to_playwright(tab, plan_forecast.chart).evaluate(
            "(el) => el.querySelector('text').getBoundingClientRect().height"
        )
        assert label_height >= 10
    finally:
        context.close()


@pytest.mark.parametrize("width", [320, 375])
def test_recent_chip_strip_stays_inside_the_dialog(
    signed_in: tuple[str, Browser, StorageState], width: int
) -> None:
    base_url, browser, state = signed_in
    context = _context(browser, width, state)
    try:
        tab = context.new_page()
        tab.goto(f"{base_url}/today")
        tab.wait_for_function("typeof window.htmx === 'object'")
        to_playwright(tab, rd_shell.tabbar_new_entry).click()
        group = to_playwright(tab, entries.category_group)
        group.wait_for(state="visible")
        group_box = group.bounding_box()
        assert group_box is not None
        # The recent-category strip is the group's first box.
        strip = group.evaluate(
            """(el) => {
              const box = el.querySelector('div');
              const r = box.getBoundingClientRect();
              return { right: r.right, overflowX: getComputedStyle(box).overflowX };
            }"""
        )
        assert strip["right"] <= group_box["x"] + group_box["width"] + TOLERANCE_PX
        assert strip["right"] <= width + TOLERANCE_PX
        assert strip["overflowX"] == "auto"
    finally:
        context.close()


def test_upcoming_descriptions_do_not_break_mid_word_at_768(
    signed_in: tuple[str, Browser, StorageState],
) -> None:
    base_url, browser, state = signed_in
    context = _context(browser, 768, state)
    try:
        tab = context.new_page()
        tab.goto(f"{base_url}/ledger?view=upcoming&all=1")
        region = to_playwright(tab, TABLE_REGION).first
        broken: list[str] = region.evaluate(
            """(el) => {
              const out = [];
              for (const cell of el.querySelectorAll('tbody tr td:nth-child(1)')) {
                const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
                for (let n = walker.nextNode(); n; n = walker.nextNode()) {
                  for (const m of n.textContent.matchAll(/\\S{8,}/g)) {
                    const range = document.createRange();
                    range.setStart(n, m.index);
                    range.setEnd(n, m.index + m[0].length);
                    const tops = new Set([...range.getClientRects()].map((q) => Math.round(q.top)));
                    if (tops.size > 1) out.push(m[0]);
                  }
                }
              }
              return out;
            }"""
        )
        assert broken == []
        seen: list[str] = region.evaluate(
            "(el) => [...el.querySelectorAll('tbody tr td:nth-child(1)')].map((c) => c.textContent)"
        )
        assert any("Subscriptions" in text for text in seen)
    finally:
        context.close()


# Text-bearing boxes of one row that must never overlap on a phone (chip, sub line, title, figure).
_ROW_OVERLAPS_JS = """
() => {
  const out = [];
  const sel = '.rd-chip, .rd-row__sub, .rd-row__title, .rd-amount, .rd-budget__status';
  for (const row of document.querySelectorAll('tr.rd-row')) {
    if (row.getClientRects().length === 0) continue;
    const els = [...row.querySelectorAll(sel)].filter((e) => e.getClientRects().length > 0);
    for (let i = 0; i < els.length; i++) {
      for (let j = i + 1; j < els.length; j++) {
        if (els[i].contains(els[j]) || els[j].contains(els[i])) continue;
        const a = els[i].getBoundingClientRect();
        const b = els[j].getBoundingClientRect();
        const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ox > 1 && oy > 1) {
          out.push(els[i].textContent.trim() + ' / ' + els[j].textContent.trim());
        }
      }
    }
  }
  return out;
}
"""


@pytest.mark.parametrize("route", ["/accounts", "/plan", "/ledger"])
def test_phone_rows_do_not_overlap_at_320(
    signed_in: tuple[str, Browser, StorageState], route: str
) -> None:
    base_url, browser, state = signed_in
    context = _context(browser, 320, state)
    try:
        tab = context.new_page()
        tab.goto(f"{base_url}{route}")
        overlaps: list[str] = tab.evaluate(_ROW_OVERLAPS_JS)
        assert overlaps == []
    finally:
        context.close()


def test_recently_deleted_tables_fit_their_region_at_1024(
    signed_in: tuple[str, Browser, StorageState], live_server: tuple[str, Path], page: Page
) -> None:
    base_url, browser, state = signed_in
    db_path = live_server[1]
    context = _context(browser, 1024, state)
    try:
        post = page.request.post
        # Soft-delete one transaction and the planned entry so both deleted tables render rows.
        txn = db_probe.txn_id(db_path, "sweep Groceries")
        assert post(f"{base_url}/transactions/{txn}/delete").ok
        planned = db_probe.planned_id(db_path, "sweep planned")
        assert post(f"{base_url}/planned/{planned}/delete").ok
        tab = context.new_page()
        tab.goto(f"{base_url}/ledger/recently-deleted")
        regions = to_playwright(tab, TABLE_REGION)
        assert regions.count() >= 2
        for index in range(regions.count()):
            region = regions.nth(index)
            assert region.is_visible(), index
            assert region.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1"), index
            headers = region.get_by_role("columnheader", name=AMOUNT_HEADER)
            region_box = region.bounding_box()
            assert region_box is not None
            for h in range(headers.count()):
                box = headers.nth(h).bounding_box()
                assert box is not None
                assert (
                    box["x"] + box["width"] <= region_box["x"] + region_box["width"] + TOLERANCE_PX
                )
    finally:
        context.close()


def test_ledger_row_kebabs_share_one_x_at_320(
    signed_in: tuple[str, Browser, StorageState], live_server: tuple[str, Path], page: Page
) -> None:
    base_url, browser, state = signed_in
    db_path = live_server[1]
    context = _context(browser, 320, state)
    try:
        # A reconcile off the balance books a "Reconciliation" row (the long chip).
        acc = db_probe.account_id(db_path, "Checking")
        assert page.request.post(
            f"{base_url}/accounts/{acc}/reconcile", form={"actual_balance": "900.00"}
        ).ok
        tab = context.new_page()
        tab.goto(f"{base_url}/ledger")
        # The actions cell holds the row kebab: its left edge is the kebab's column.
        lefts: list[float] = tab.evaluate(
            """() => [...document.querySelectorAll('tr.rd-row > .rd-row__actions')]
              .filter((c) => c.getClientRects().length)
              .map((c) => c.getBoundingClientRect().left)"""
        )
        chips: list[str] = tab.evaluate(
            "() => [...document.querySelectorAll('tr.rd-row .rd-chip')]"
            ".map((c) => c.textContent.trim())"
        )
        assert any("econciliation" in c for c in chips)
        assert len(lefts) >= 2
        assert max(lefts) - min(lefts) <= 1.0, lefts
    finally:
        context.close()
