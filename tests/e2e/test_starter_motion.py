"""Levi motion respects prefers-reduced-motion (T-GS18d, ADR-0123).

App target only: the handoff mockup has no server to answer the check-in.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.mockup_target import Journey
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_BADGE_IS_FED = (
    "() => document.getElementById('starter-badge').firstElementChild.hasAttribute('data-fed')"
)


def test_reduced_motion_runs_no_animation_after_a_feed(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("the handoff mockup has no server to answer the check-in")
    starter = journey.ui("starter")
    page = journey.page
    page.emulate_media(reduced_motion="reduce")
    resp = page.request.post(
        f"{journey.base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "100.00"},
    )
    assert resp.ok, resp.status
    synced = page.request.get(f"{journey.base_url}/starter/badge", headers={"HX-Request": "true"})
    assert synced.ok, synced.status
    journey.goto("/today")
    with page.expect_response(lambda r: r.url.endswith("/starter/badge")):
        to_playwright(page, starter.check_in).click()
    page.wait_for_function(_BADGE_IS_FED)
    # the fed state is shown at once: no class, no running animation
    expect(to_playwright(page, starter.badge)).to_be_visible()
    assert page.evaluate("() => document.getAnimations().length") == 0
    assert (
        page.evaluate("() => document.querySelector('.rd-starter--fed, .rd-starter--waking')")
        is None
    )
