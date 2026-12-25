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
