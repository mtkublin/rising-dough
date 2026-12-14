"""Journey: the category picker input mirrors the opener's aria-expanded (#730)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World
from tests.e2e.ui_actions import open_new_entry, quiesce, wait_lazy_ready
from tests.ui_map import entries
from tests.ui_map.locator import label, to_playwright

pytestmark = pytest.mark.e2e

_input = label("Search categories", exact=True).inside(entries.dialog)


def _both(world: World, value: str) -> None:
    expect(to_playwright(world.page, entries.category_search)).to_have_attribute(
        "aria-expanded", value
    )
    # The input is hidden while closed, so the role locator cannot reach it: address it by label.
    expect(to_playwright(world.page, _input)).to_have_attribute("aria-expanded", value)


def test_input_and_opener_report_the_same_expanded_state(world: World) -> None:
    world.account("Checking")
    world.goto("/today")
    open_new_entry(world.page)
    wait_lazy_ready(world.page, "combobox")
    _both(world, "false")

    to_playwright(world.page, entries.category_search).click()
    _both(world, "true")

    to_playwright(world.page, entries.category_query).press("Escape")
    _both(world, "false")

    to_playwright(world.page, entries.category_search).click()
    _both(world, "true")
    to_playwright(world.page, entries.category_query).press("Enter")
    _both(world, "false")
    quiesce(world.page)
    _both(world, "false")
