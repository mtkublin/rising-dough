"""Undo from a toast keeps the server's confirmation toast and the restored row (#796)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World
from tests.ui_map import goals, rd_shell
from tests.ui_map.locator import role

pytestmark = pytest.mark.e2e


def test_undo_of_a_removed_set_aside_shows_restored_and_lists_the_row(world: World) -> None:
    account = world.account(opening="1000.00")
    world.post(
        "/goals",
        {"kind": "envelope", "name": "Bike", "target_amount": "500.00", "currency": "PLN"},
    )
    goal = int(world.scalar("SELECT id FROM goals WHERE name = 'Bike'"))
    world.post(
        f"/goals/{goal}/allocate",
        {"account_id": str(account), "amount": "200.00", "op_date": ""},
    )
    alloc = int(world.scalar("SELECT id FROM goal_allocations WHERE goal_id = ?", (goal,)))
    world.goto(f"/goals/{goal}")
    expect(world.find(goals.history_rows)).to_have_count(1)

    world.find(role("button", "Row menu").inside(goals.history)).click()
    world.find(role("menuitem", "delete", exact=True).inside(goals.history)).click()
    expect(world.find(goals.history_rows)).to_have_count(0)
    assert world.scalar("SELECT deleted_at FROM goal_allocations WHERE id = ?", (alloc,))

    world.find(role("button", "undo").inside(rd_shell.toast_root)).click()

    expect(world.find(rd_shell.toast_root)).to_contain_text("Restored")
    expect(world.find(goals.history_rows)).to_have_count(1)
    assert world.scalar("SELECT deleted_at FROM goal_allocations WHERE id = ?", (alloc,)) is None
