"""E2E: first-visit page tours, the Settings switch and reset (#784, ADR-0192).

A fresh user opens /accounts and the tour opens by itself; a reload does not reopen it. With the
switch off nothing opens on /plan; reset brings the tours back.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.e2e.forms import wait_for_htmx
from tests.ui_map.locator import by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
SWITCH_OFF = role("radio", "off", exact=True).inside(by_id("guide-tours-auto"))
SWITCH_ON = role("radio", "on", exact=True).inside(by_id("guide-tours-auto"))
RESET = role("button", "reset tours", exact=True)
RESET_DONE = by_testid("guide-tours-reset-done")
SEEN = "SELECT tour_id FROM guide_tours_seen ORDER BY id"


@pytest.mark.parametrize("size", [(1440, 900), (375, 812)], ids=["desktop", "phone"])
def test_first_visit_opens_once_switch_off_and_reset(
    page: Page, live_server: tuple[str, Path], size: tuple[int, int]
) -> None:
    base_url, db_path = live_server
    with sqlite3.connect(db_path) as seed:  # ready: an account, so the Accounts tour has data
        seed.execute("INSERT INTO accounts(user_id, name, currency) VALUES (1, 'Main', 'PLN')")
        # the suite's user has tours off: turn them on, and mark the prefs tour seen so its card
        # does not sit on the switch (B1)
        seed.execute("UPDATE user_preferences SET value = 'true' WHERE key = 'guide_tours_auto'")
        seed.execute(
            "INSERT INTO guide_tours_seen (user_id, tour_id) VALUES (1, '/settings?tab=prefs')"
        )
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.goto(f"{base_url}/accounts")
    expect(to_playwright(page, ASIDE)).to_contain_text("first visit")
    wait_for_htmx(page)  # the card's load post marks the tour seen
    assert db_probe.rows(db_path, SEEN) == [("/settings?tab=prefs",), ("/accounts",)]
    page.reload()
    expect(to_playwright(page, ASIDE)).to_have_count(0)
    page.goto(f"{base_url}/settings?tab=prefs")
    to_playwright(page, SWITCH_OFF).check(force=True)
    wait_for_htmx(page)
    page.goto(f"{base_url}/settings?tab=fx")
    expect(to_playwright(page, ASIDE)).to_have_count(0)
    assert db_probe.rows(db_path, SEEN) == [("/settings?tab=prefs",), ("/accounts",)]
    page.goto(f"{base_url}/settings?tab=prefs")
    to_playwright(page, RESET).click()
    expect(to_playwright(page, RESET_DONE)).to_be_visible()
    assert db_probe.rows(db_path, SEEN) == []
    to_playwright(page, SWITCH_ON).check(force=True)
    wait_for_htmx(page)
    page.goto(f"{base_url}/accounts")
    expect(to_playwright(page, ASIDE)).to_contain_text("first visit")
