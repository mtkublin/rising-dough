"""Ledger > Upcoming paid-by: link a transaction to a planned row and unlink it (T-LU24)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World, days_from_today
from tests.ui_map import ledger
from tests.ui_map.locator import role

pytestmark = pytest.mark.e2e

UPCOMING = "/ledger?view=upcoming&all=1"


def test_link_a_payment_then_unlink_it(world: World) -> None:
    account = world.account()
    category = world.category("Utilities")
    planned = world.planned(account, category, "25.00", "power-bill", days_from_today(2))
    txn = world.transaction(account, category, "27.50", "BLIK power")
    world.goto(UPCOMING)
    row = ledger.planned_row(planned)
    expect(world.find(row)).to_have_attribute("data-state", "upcoming")
    expect(world.find(row)).to_contain_text("25.00")

    world.find(ledger.planned_menu(planned)).click()
    world.find(role("menuitem", "paid by existing…", exact=True).inside(row)).click()
    dialog = role("dialog")
    expect(world.find(dialog)).to_be_visible()
    world.find(role("radio").inside(dialog)).first.check()
    world.find(role("button", "[ link ]").inside(dialog)).click()

    expect(world.find(dialog)).to_have_count(0)
    expect(world.find(row)).to_contain_text("27.50")
    expect(world.find(row)).to_contain_text("planned")
    expect(world.find(row)).to_contain_text("25.00")
    expect(world.find(row)).to_contain_text("linked")
    # the plan keeps its own amount; the payment is the transaction
    assert world.scalar("SELECT amount FROM planned_transactions WHERE id = ?", (planned,)) == 2500
    assert world.scalar("SELECT amount FROM transactions WHERE id = ?", (txn,)) == 2750

    world.find(ledger.planned_menu(planned)).click()
    world.find(role("menuitem", "unlink", exact=True).inside(row)).click()
    expect(world.find(row)).to_contain_text("25.00")
    expect(world.find(row)).not_to_contain_text("linked")
    expect(world.find(row)).to_have_attribute("data-state", "upcoming")
