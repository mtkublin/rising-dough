"""E2E: guide step 1, make it yours, on Settings > preferences (#343, ADR-0192)."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map.locator import by_id, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
DARK = role("button", "dark", exact=True)
KEEP = role("button", "keep these", exact=True).inside(CARD)


def test_theme_pick_ticks_the_task_and_keep_these_moves_on(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    page.goto(f"{base_url}/settings?tab=prefs")
    card = to_playwright(page, CARD)
    expect(card).to_contain_text("○ pick a theme")
    to_playwright(page, DARK).click()
    expect(card).to_contain_text("✓ pick a theme")
    tasks = db_probe.scalar(
        db_path,
        "SELECT tasks_json FROM guide_steps WHERE user_id = 1 AND step = 'make_it_yours'",
    )
    assert tasks == '["theme"]'
    to_playwright(page, KEEP).click()
    expect(card).to_contain_text("Add your first account")
    assert (
        db_probe.scalar(db_path, "SELECT current_step FROM guide_state WHERE user_id = 1")
        == "account"
    )
