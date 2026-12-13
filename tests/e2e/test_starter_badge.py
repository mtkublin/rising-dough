"""The header starter badge refetches once after a check-in and carries data-fed (T-GS18, S1.8).

App target only: the handoff mockup has no server to answer ``GET /starter/badge``.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.mockup_target import Journey
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_BADGE_PATH = "/starter/badge"
_BADGE_IS_FED = (
    "() => document.getElementById('starter-badge').firstElementChild.hasAttribute('data-fed')"
)


def test_check_in_refetches_the_badge_once_and_feeds_it(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("the handoff mockup has no server to answer the badge refetch")
    starter = journey.ui("starter")
    page = journey.page
    # an account wakes the starter, so the card offers the check-in
    resp = page.request.post(
        f"{journey.base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "100.00"},
    )
    assert resp.ok, resp.status
    # a page render syncs nothing (D-BADGE): the badge refetch does, and wakes the starter
    synced = page.request.get(f"{journey.base_url}/starter/badge", headers={"HX-Request": "true"})
    assert synced.ok, synced.status
    journey.goto("/today")
    badge = to_playwright(page, starter.badge)
    expect(badge).to_be_visible()
    expect(badge).to_have_attribute("aria-label", re.compile(r"^Levi is \w+\. Open starter$"))

    fetched: list[str] = []

    def _record(request: Request) -> None:
        if request.url.endswith(_BADGE_PATH):
            fetched.append(request.url)

    page.on("request", _record)
    with page.expect_response(lambda r: r.url.endswith(_BADGE_PATH)):
        to_playwright(page, starter.check_in).click()

    page.wait_for_function(_BADGE_IS_FED)
    assert len(fetched) == 1


def test_hiding_the_starter_in_settings_removes_the_badge_without_a_reload(
    journey: Journey,
) -> None:
    if journey.target == "mockup":
        pytest.skip("the handoff mockup has no server to save the preference")
    starter = journey.ui("starter")
    page = journey.page
    journey.goto("/settings?tab=prefs")
    expect(to_playwright(page, starter.badge)).to_be_visible()
    with page.expect_response(lambda r: r.url.endswith(_BADGE_PATH)):
        to_playwright(page, starter.starter_option("hidden")).check(
            force=True
        )  # the radio sits under its label
    expect(to_playwright(page, starter.badge)).to_have_count(0)
