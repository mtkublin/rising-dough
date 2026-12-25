"""E2E: guide chapters 5 and 6, steps 13 to 15 (#348, #775, ADR-0192, docs/design/guide).

Step 10: the ripple slots on the budget hero, the ring on the forecast tab, the forecast open
recording the step. Step 11: the ring on the goal control, a real goal ticking the step. Step 12:
the Today slots and `finish` showing the summary. The page fixture serves the prod CSP and fails
on any violation.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.e2e.forms import wait_for_htmx
from tests.ui_map.locator import Locator, by_id, by_testid, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
RING = re.compile(r"\brd-guide-ring\b")
FORECAST_TAB = role("link", "forecast", exact=True)
NEW_GOAL = role("link", "[ new goal ]", exact=True)
FINISH = role("button", "finish", exact=True).inside(ASIDE)
SUMMARY_TITLE = role("heading", "You're set up.").inside(ASIDE)
DONE_LINK = role("link", "done", exact=True).inside(ASIDE)


def hole(slot: int) -> Locator:
    """The spotlight hole the page draws for a numbered slot."""
    return by_testid(f"guide-hole-{slot}")


DONE_STEPS = "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE status = 'done'"


def _on_step(base_url: str, page: Page, *, skips: int, path: str, step: str) -> None:
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "1000.00"},
    ).ok
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}{path}")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", step)
    wait_for_htmx(page)


def test_opening_the_forecast_records_step_13_and_shows_the_forecast_slots(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=11, path="/plan?tab=budget", step="ripple")
    tab = to_playwright(page, FORECAST_TAB)
    expect(tab).to_have_class(RING)
    # spent, committed, left: 1 to 3; point 3 lights when stepped to (a neighbour may hide)
    to_playwright(page, role("button", "Next point").inside(ASIDE)).click()
    to_playwright(page, role("button", "Next point").inside(ASIDE)).click()
    expect(to_playwright(page, hole(3))).to_have_count(1)
    assert ("ripple", "done", 1) not in db_probe.rows(db_path, DONE_STEPS)

    tab.click()
    expect(page).to_have_url(re.compile(r"tab=forecast"))
    expect(to_playwright(page, hole(2))).to_have_count(1)  # the projection and each tooth
    expect(to_playwright(page, hole(3))).to_have_count(0)
    assert ("ripple", "done", 1) in db_probe.rows(db_path, DONE_STEPS)


def test_a_first_goal_ticks_step_14(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=12, path="/plan?tab=goals", step="goal")
    expect(to_playwright(page, NEW_GOAL)).to_have_class(RING)
    # the goals page layer once reset box-shadow on this button, which hid the filled ring
    shadow = to_playwright(page, NEW_GOAL).evaluate("el => getComputedStyle(el).boxShadow")
    assert shadow != "none"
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
    assert db_probe.rows(db_path, "SELECT name, target_amount FROM goals") == [
        ("Emergency fund", 500000)
    ]
    assert ("goal", "done", 1) in db_probe.rows(db_path, DONE_STEPS)
    page.reload()
    expect(to_playwright(page, by_testid("guide-fed"))).to_have_text(
        "Something to rise for · Levi is fed"
    )


def test_finish_shows_the_summary_and_closes_the_run(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _on_step(base_url, page, skips=13, path="/today", step="today")
    for slot in range(1, 7):
        expect(to_playwright(page, hole(slot))).to_have_count(1)
    to_playwright(page, FINISH).click()
    expect(to_playwright(page, SUMMARY_TITLE)).to_be_visible()
    expect(to_playwright(page, DONE_LINK)).to_have_attribute("href", "/today")
    assert db_probe.rows(
        db_path, "SELECT status, current_step, version, finished_at IS NOT NULL FROM guide_state"
    ) == [("finished", None, 2, 1)]  # finishing stores GUIDE_VERSION 2
