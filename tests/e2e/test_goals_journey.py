"""Goals journey: create a goal, then allocate money to it (T-GS06b; ADR-0106).

``--target=mockup`` runs it against the goals handoff pages (``pages/goals/list.html``,
``new.html``, ``allocate.html``). The app target is skipped until the goals templates land
(T-GS06f); delete ``_APP_PENDING`` there and the same journey runs on ``--target=app``.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.mockup_target import Journey
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_APP_PENDING = True  # T-GS06f: goals UI in the app


def test_create_and_allocate(journey: Journey) -> None:
    if journey.target == "app" and _APP_PENDING:
        pytest.skip("goals UI in the app lands with T-GS06f; runs on --target=app then")
    goals = journey.ui("goals")
    page = journey.page

    journey.goto("/plan?tab=goals")
    expect(to_playwright(page, goals.goal_list)).to_be_visible()
    expect(to_playwright(page, goals.new_goal)).to_be_visible()
    expect(to_playwright(page, goals.reorder_handle("Vacation"))).to_be_visible()

    try:
        journey.goto("/goals/new")
    except KeyError:
        pytest.skip("new.html arrives with T-GS33")
    expect(to_playwright(page, goals.new_dialog)).to_be_visible()
    to_playwright(page, goals.name).fill("Bike")
    to_playwright(page, goals.target).fill("2000.00")
    expect(to_playwright(page, goals.name)).to_have_value("Bike")

    try:
        journey.goto("/goals/12/allocate")
    except KeyError:
        pytest.skip("allocate.html arrives with T-GS33")
    expect(to_playwright(page, goals.allocate_dialog)).to_be_visible()
    to_playwright(page, goals.amount).fill("500.00")
    expect(to_playwright(page, goals.amount)).to_have_value("500.00")
