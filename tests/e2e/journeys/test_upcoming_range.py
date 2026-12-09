"""Ledger > Upcoming range bar: step forward and back, return to this period, clear (T-LU24)."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World
from tests.ui_map import ledger
from tests.ui_map.locator import role

pytestmark = pytest.mark.e2e

UPCOMING_NOW = "/ledger?view=upcoming"
# the range label button reads "<name> <span>", e.g. "oct 07 oct - 06 nov"
range_label = role("button", re.compile(r"\d{2} [a-z]{3}", re.IGNORECASE)).inside(ledger.range_bar)
clear_range = role("link", "clear · show all").inside(ledger.range_bar)
next_disabled = role("button", "Next period").inside(ledger.range_bar)


def test_step_the_range_forward_back_and_clear_it(world: World) -> None:
    account = world.account()
    world.rule(account, world.category(), "40.00", "range-rule")
    world.goto(UPCOMING_NOW)
    first = world.find(range_label).inner_text()
    expect(world.find(ledger.this_period)).to_have_count(0)

    world.find(ledger.next_period).click()
    expect(world.page).to_have_url(re.compile(r"step=1"))
    expect(world.find(range_label)).not_to_have_text(first)
    stepped = world.find(range_label).inner_text()
    assert stepped != first
    expect(world.find(ledger.this_period)).to_be_visible()

    world.find(ledger.prev_period).click()
    expect(world.page).not_to_have_url(re.compile(r"step=1"))
    expect(world.find(range_label)).to_have_text(first)

    world.find(ledger.prev_period).click()
    expect(world.page).to_have_url(re.compile(r"step=-1"))
    world.find(ledger.this_period).click()
    expect(world.find(range_label)).to_have_text(first)

    world.find(range_label).click()
    expect(world.find(ledger.range_picker)).to_be_visible()
    world.find(clear_range).click()
    expect(world.page).to_have_url(re.compile(r"all=1"))
    expect(world.find(range_label)).to_contain_text("all")
    expect(world.find(next_disabled)).to_be_disabled()
    expect(world.find(ledger.this_period)).to_be_visible()
