"""#800: a failed save outside the feedback dialog never shows the dialog's "Couldn't send" line."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, Request, Route, expect

from tests.e2e.journeys._world import World
from tests.ui_map import feedback, shell

pytestmark = pytest.mark.e2e

FAILED = "Couldn" + chr(0x2019) + "t send. Your report is still here."
_POST = "(url) => window.htmx.ajax('POST', url, {target: '#flash-region', swap: 'none'})"


@pytest.fixture
def world(page: Page, live_server: tuple[str, Path]) -> World:
    base_url, db_path = live_server
    return World(page=page, base_url=base_url, db_path=db_path)


def test_failed_anchor_save_shows_only_its_own_error(world: World) -> None:
    world.goto("/ledger")
    world.page.route("**/guide/anchor", lambda r: r.fulfill(status=409, body=""))
    world.page.evaluate(_POST, "/guide/anchor")

    expect(world.find(shell.flash_region)).to_contain_text("That item changed in the meantime")
    # the dialog's line is empty until a send fails: no page-wide copy of it to surface or announce
    expect(world.page.get_by_text(FAILED)).to_have_count(0)
    expect(world.find(feedback.alert)).to_have_count(0)  # no visible alert from the dialog


def test_failed_feedback_send_still_shows_the_line(world: World) -> None:
    world.goto("/today")
    world.page.evaluate("document.getElementById('feedback').showModal()")
    world.find(feedback.title).fill("Bar does not move")
    world.find(feedback.details).fill("It stays put after an edit.")
    seen: list[Request] = []

    def handle(route: Route) -> None:
        seen.append(route.request)
        route.fulfill(status=503, content_type="application/json", body='{"errors": {}}')

    world.page.route("**/feedback", handle)
    world.find(feedback.send).click()
    expect(world.find(feedback.alert)).to_contain_text(FAILED)
    assert len(seen) == 1


_PHONE = {"width": 375, "height": 800}
# the element at retry's centre is retry itself (or inside it), not the sticky [ send ] foot
_HIT_TEST = (
    "(el) => { const r = el.getBoundingClientRect();"
    " const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);"
    " return top !== null && el.contains(top); }"
)
# the message span (the alert's first child) lies within the alert's box, top and bottom
_TEXT_INSIDE = (
    "(el) => { const t = el.querySelector(':scope > span').getBoundingClientRect();"
    " const a = el.getBoundingClientRect();"
    " return t.top >= a.top && t.bottom <= a.bottom; }"
)


def test_failed_send_at_phone_width_leaves_retry_tappable(world: World) -> None:
    world.page.set_viewport_size(_PHONE)  # type: ignore[arg-type]  # dict is a ViewportSize
    world.goto("/today")
    world.page.evaluate("document.getElementById('feedback').showModal()")
    world.find(feedback.title).fill("Bar does not move")
    world.find(feedback.details).fill("It stays put after an edit.")
    world.page.route(
        "**/feedback",
        lambda route: route.fulfill(
            status=503, content_type="application/json", body='{"errors": {}}'
        ),
    )
    world.find(feedback.send).click()
    expect(world.find(feedback.alert)).to_contain_text(FAILED)
    expect(world.find(feedback.retry)).to_be_visible()
    # #802: retry is the element a tap lands on, and it sits inside the alert's own box
    assert world.find(feedback.retry).evaluate(_HIT_TEST) is True
    alert_box = world.find(feedback.alert).bounding_box()
    retry_box = world.find(feedback.retry).bounding_box()
    assert alert_box is not None
    assert retry_box is not None
    assert alert_box["y"] <= retry_box["y"]
    assert retry_box["y"] + retry_box["height"] <= alert_box["y"] + alert_box["height"]
    assert alert_box["x"] <= retry_box["x"]
    assert retry_box["x"] + retry_box["width"] <= alert_box["x"] + alert_box["width"]
    # the message's last line sits inside the alert too (the text span is its first child)
    assert world.find(feedback.alert).evaluate(_TEXT_INSIDE) is True
