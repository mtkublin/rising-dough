"""axe on the guide: 0 serious or critical violations on a started guide and each page tour (#357).

Each page tour is opened from the header menu ("tour this page") at 1440 and 375, light and dark
(``?theme=`` sets it, theme.js stores it). The started guide's card on /today is scanned the same
way.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from budget_planner.domain import guide
from budget_planner.web import guide_copy
from tests.e2e.crawl.engine import settle
from tests.e2e.journeys._world import World, days_from_today
from tests.ui_map import ledger
from tests.ui_map.locator import by_id, role, to_playwright

pytestmark = pytest.mark.e2e

AXE = (Path(__file__).parent / "vendor" / "axe.min.js").read_text(encoding="utf-8")
VIEWPORTS = {"1440": {"width": 1440, "height": 900}, "375": {"width": 375, "height": 800}}
ROUTES = sorted(r for r in guide_copy.PAGE_TOURS if "{" not in r)
ADMIN_ONLY = {r for r in ROUTES if guide_copy.PAGE_TOURS[r].admin_only}
# the ASCII loaf: aria-hidden pure decoration (WCAG 1.4.3 exempts it), dimmed by the veil
DECOR = ".rd-empty__loaf, .rd-hero__loaf"
_RUN = """async (decor) => {
  const r = await axe.run({exclude: [[decor]]}, {resultTypes: ['violations']});
  return r.violations.filter(v => v.impact === 'serious' || v.impact === 'critical')
    .map(v => `${v.id} ${v.impact} ${v.nodes.slice(0, 2).map(n => n.target.join(' ')).join('|')}`);
}"""
MENU = role("button", "Menu")
# the rows sit in the header menu on desktop and in the menu sheet below 768 px (help-menu.js)
TOUR_ROWS = {
    "1440": role("menuitem", "tour this page").inside(by_id("help-menu")),
    "375": role("menuitem", "tour this page").inside(by_id("help-sheet")),
}
CARD = role("complementary", "Guide").inside(by_id("guide-card"))


def _axe(page: Page) -> list[str]:
    settle(page)
    page.evaluate(AXE)
    found: list[str] = page.evaluate(_RUN, DECOR)
    return found


def _url(base: str, route: str, theme: str) -> str:
    return f"{base}{route}{'&' if '?' in route else '?'}theme={theme}"


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", sorted(VIEWPORTS))
def test_page_tours_have_no_serious_axe_violations(
    page: Page, live_server: tuple[str, Path], size: str, theme: str
) -> None:
    base_url, db_path = live_server
    with closing(sqlite3.connect(db_path)) as conn:
        is_admin = bool(conn.execute("SELECT is_admin FROM users WHERE id = 1").fetchone()[0])
    expected = set(ROUTES) if is_admin else set(ROUTES) - ADMIN_ONLY
    page.set_viewport_size(VIEWPORTS[size])  # type: ignore[arg-type]
    failing: list[str] = []
    scanned: set[str] = set()
    for route in sorted(expected):
        resp = page.goto(_url(base_url, route, theme))
        if resp is None or resp.status != 200:
            continue
        to_playwright(page, MENU).click()
        row = to_playwright(page, TOUR_ROWS[size])
        if row.count() == 0:
            continue
        row.click()
        expect(to_playwright(page, CARD)).to_be_visible()
        scanned.add(route)
        failing += [f"{route} @{size} {theme}: {v}" for v in _axe(page)]
    assert sorted(expected - scanned) == [], "routes with no tour scanned (non-200 or no menu row)"
    assert failing == []


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", sorted(VIEWPORTS))
def test_started_guide_card_has_no_serious_axe_violations(
    page: Page, live_server: tuple[str, Path], size: str, theme: str
) -> None:
    base_url, _ = live_server
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    page.set_viewport_size(VIEWPORTS[size])  # type: ignore[arg-type]
    page.goto(_url(base_url, "/today", theme))
    expect(to_playwright(page, CARD)).to_be_visible()
    assert [f"{size} {theme}: {v}" for v in _axe(page)] == []


def _overlay_axe(page: Page, dialog_id: str, tag: str) -> list[str]:
    dialog = by_id(dialog_id)
    expect(to_playwright(page, dialog)).to_be_visible()
    to_playwright(page, role("link", "tour").inside(dialog)).click()
    expect(to_playwright(page, CARD)).to_be_visible()
    return [f"{tag}: {v}" for v in _axe(page)]


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", sorted(VIEWPORTS))
def test_overlay_tours_have_no_serious_axe_violations(
    page: Page, live_server: tuple[str, Path], size: str, theme: str
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size(VIEWPORTS[size])  # type: ignore[arg-type]
    world = World(page=page, base_url=base_url, db_path=db_path)
    account = world.account()
    category = world.category("Utilities")
    planned = world.planned(account, category, "25.00", "power-bill", days_from_today(2))
    world.transaction(account, category, "27.50", "BLIK power")
    failing: list[str] = []
    page.goto(_url(base_url, "/today", theme))
    page.keyboard.press("n")
    failing += _overlay_axe(page, "new-entry-dialog", f"new-entry @{size} {theme}")
    page.goto(_url(base_url, "/today", theme))
    page.keyboard.press("f")
    failing += _overlay_axe(page, "feedback", f"feedback @{size} {theme}")
    page.goto(_url(base_url, "/today", theme))
    to_playwright(page, by_id("starter-badge")).click()
    failing += _overlay_axe(page, "starter-drawer", f"starter-drawer @{size} {theme}")
    page.goto(_url(base_url, "/ledger?view=upcoming&all=1", theme))
    to_playwright(page, ledger.planned_menu(planned)).click()
    row = ledger.planned_row(planned)
    to_playwright(page, role("menuitem", "paid by existing…", exact=True).inside(row)).click()
    failing += _overlay_axe(page, "paid-by-dialog", f"paid-by @{size} {theme}")
    assert failing == []


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", sorted(VIEWPORTS))
def test_twelve_step_routes_with_the_card_have_no_serious_axe_violations(
    page: Page, live_server: tuple[str, Path], size: str, theme: str
) -> None:
    base_url, _ = live_server
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    page.set_viewport_size(VIEWPORTS[size])  # type: ignore[arg-type]
    failing: list[str] = []
    for step in guide.STEPS:  # the card is on step k after k skips; each step's own page
        page.goto(_url(base_url, step.route, theme))
        expect(to_playwright(page, CARD)).to_have_attribute("data-guide-step", step.key)
        failing += [f"{step.key} @{size} {theme}: {v}" for v in _axe(page)]
        assert page.request.post(f"{base_url}/guide/skip").ok
    assert failing == []
