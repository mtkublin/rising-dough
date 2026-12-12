"""Starter journey: check in on Today, undo it, open the drawer, meet Levi (T-GS25; ADR-0106).

``--target=mockup`` runs it over the goals-starter handoff pages. ``--target=app`` runs the same
steps on the live app once the Today card and the welcome dialog exist; until then the app run
skips. Delete ``_APP_PENDING`` when T-GS17b lands.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.mockup_target import Journey
from tests.ui_map.locator import to_playwright
from tests.ui_map.mockup_routes import GOALS_ROOT

pytestmark = pytest.mark.e2e

_APP_PENDING = True  # T-GS17 (#181) Today card + T-GS17b (#297) welcome in the app


def _open(journey: Journey, route: str, page: str) -> None:
    """Open an app ``route``; the mockup serves the goals-starter ``pages/<page>`` instead."""
    if journey.target == "mockup":
        journey.page.goto(f"{journey.base_url}/{GOALS_ROOT.name}/pages/{page}")
    else:
        journey.goto(route)


def test_check_in_undo_drawer_and_welcome(journey: Journey) -> None:
    if journey.target == "app" and _APP_PENDING:
        pytest.skip(
            "Today starter card and welcome land with T-GS17/T-GS17b; runs on --target=app then"
        )
    starter = journey.ui("starter")
    page = journey.page

    _open(journey, "/", "today/today.html")
    expect(to_playwright(page, starter.card_name)).to_be_visible()
    expect(to_playwright(page, starter.state_line("rising"))).to_be_visible()
    expect(to_playwright(page, starter.earlier_day)).to_be_visible()
    to_playwright(page, starter.check_in).click()
    # a status role takes no name from content, so match it by role and text in the browser
    expect(page.get_by_role("status").filter(has_text="✓ today's covered")).to_be_visible()
    if journey.target == "mockup":
        # today.html leads to the older today--covered (no undo); the undo state is its own page
        _open(journey, "/", "today/checkin-undo.html")
    expect(to_playwright(page, starter.undo)).to_be_visible()
    to_playwright(page, starter.undo).click()
    expect(to_playwright(page, starter.check_in)).to_be_visible()
    expect(to_playwright(page, starter.undo)).to_have_count(0)

    to_playwright(page, starter.badge).click()
    expect(to_playwright(page, starter.drawer)).to_be_visible()
    expect(to_playwright(page, starter.achievements_list).first).to_be_visible()

    _open(journey, "/?welcome=1", "today/today--welcome.html")
    expect(to_playwright(page, starter.welcome_title)).to_be_visible()
    expect(to_playwright(page, starter.say_hi)).to_be_visible()
    expect(to_playwright(page, starter.hide_it)).to_be_visible()

    _open(journey, "/settings?tab=preferences", "settings/preferences.html")
    expect(to_playwright(page, starter.starter_option("shown"))).to_be_visible()
    expect(to_playwright(page, starter.starter_name)).to_have_value("Levi")
