"""axe on the guide: 0 serious or critical violations on a started guide and each page tour (#357).

Each page tour is opened from the header menu ("tour this page") at 1440 and 375, light and dark
(``?theme=`` sets it, theme.js stores it). The started guide's card on /today is scanned the same
way. A second check pins the category chip's accessible name: the checked tick is drawn by CSS and
must not become part of the radio's name.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from budget_planner.web import guide_copy
from tests.e2e.crawl.engine import settle
from tests.ui_map.locator import by_id, role, to_playwright

pytestmark = pytest.mark.e2e

AXE = (Path(__file__).parent / "vendor" / "axe.min.js").read_text(encoding="utf-8")
VIEWPORTS = {"1440": {"width": 1440, "height": 900}, "375": {"width": 375, "height": 800}}
ROUTES = sorted(r for r in guide_copy.PAGE_TOURS if "{" not in r)
_RUN = """async () => {
  const r = await axe.run(document, {resultTypes: ['violations']});
  return r.violations.filter(v => v.impact === 'serious' || v.impact === 'critical')
    .map(v => `${v.id} ${v.impact} ${v.nodes.slice(0, 2).map(n => n.target.join(' ')).join('|')}`);
}"""
MENU = role("button", "Menu")
TOUR_ROW = role("menuitem", "tour this page").inside(by_id("help-menu"))
CARD = role("complementary", "Guide").inside(by_id("guide-card"))


def _axe(page: Page) -> list[str]:
    settle(page)
    page.evaluate(AXE)
    found: list[str] = page.evaluate(_RUN)
    return found


def _url(base: str, route: str, theme: str) -> str:
    return f"{base}{route}{'&' if '?' in route else '?'}theme={theme}"


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", sorted(VIEWPORTS))
def test_page_tours_have_no_serious_axe_violations(
    page: Page, live_server: tuple[str, Path], size: str, theme: str
) -> None:
    base_url, _ = live_server
    page.set_viewport_size(VIEWPORTS[size])  # type: ignore[arg-type]
    failing: list[str] = []
    for route in ROUTES:
        resp = page.goto(_url(base_url, route, theme))
        if resp is None or resp.status != 200:
            continue  # a page the seeded user does not get has no tour to scan
        to_playwright(page, MENU).click()
        row = to_playwright(page, TOUR_ROW)
        if row.count() == 0:
            continue
        row.click()
        expect(to_playwright(page, CARD)).to_be_visible()
        failing += [f"{route} @{size} {theme}: {v}" for v in _axe(page)]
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


def test_checked_category_chip_name_has_no_tick(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, _ = live_server
    page.goto(f"{base_url}/add?when=happened&dialog=1")
    chips = page.locator(".rd-chip-option:has(input[type=radio])")
    assert chips.count() > 0
    chips.first.click()
    radio = page.locator(".rd-chip-option input[type=radio]:checked")
    expect(radio).to_have_count(1)
    expect(radio).not_to_have_accessible_name(re.compile("✓"))
