"""Undo from a toast keeps the server's confirmation toast and the restored row (#796)."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World
from tests.ui_map import goals, ledger, rd_shell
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


def _undo_and_expect_one_toast(world: World, text: str) -> None:
    world.page.once("dialog", lambda d: d.accept())
    undo = world.find(role("button", "undo").inside(rd_shell.toast_root))
    undo.click()
    # Unrelated toasts (e.g. the first-entry milestone) may share the root: count
    # only the toast carrying the expected text.
    expected = world.find(role("status").inside(rd_shell.toast_root)).filter(
        has_text=re.compile(re.escape(text))
    )
    expect(expected).to_have_count(1)
    expect(undo).to_have_count(0)


def test_undo_of_a_deleted_transaction_shows_one_restored_toast(world: World) -> None:
    txn = world.transaction(world.account(), world.category(), "7.00", "undo-me")
    world.goto("/ledger?view=actual&date_from=2000-01-01&date_to=2099-12-31")
    world.page.once("dialog", lambda d: d.accept())
    world.find(ledger.row_menu(txn)).click()
    world.find(ledger.row_action("delete")).click()
    expect(world.find(ledger.row(txn))).to_have_count(0)

    _undo_and_expect_one_toast(world, "Transaction restored")
    world.wait_rows("SELECT 1 FROM transactions WHERE id = ? AND deleted_at IS NULL", (txn,))


def test_undo_of_a_deleted_planned_entry_shows_one_restored_toast(world: World) -> None:
    planned = world.planned(world.account(), world.category(), "25.00", "planned-undo")
    world.goto("/ledger?view=upcoming&all=1")
    world.page.once("dialog", lambda d: d.accept())
    world.find(ledger.planned_menu(planned)).click()
    world.find(ledger.row_action("delete")).click()
    expect(world.find(ledger.planned_row(planned))).to_have_count(0)

    _undo_and_expect_one_toast(world, "Planned entry restored")
    world.wait_rows(
        "SELECT 1 FROM planned_transactions WHERE id = ? AND deleted_at IS NULL", (planned,)
    )


def test_failed_undo_keeps_the_undo_button(world: World) -> None:
    txn = world.transaction(world.account(), world.category(), "7.00", "undo-fails")
    world.goto("/ledger?view=actual&date_from=2000-01-01&date_to=2099-12-31")
    world.page.once("dialog", lambda d: d.accept())
    world.find(ledger.row_menu(txn)).click()
    world.find(ledger.row_action("delete")).click()
    expect(world.find(ledger.row(txn))).to_have_count(0)

    world.page.route("**/restore", lambda route: route.fulfill(status=500, body="boom"))
    undo = world.find(role("button", "undo").inside(rd_shell.toast_root))
    undo.click()

    expect(world.find(rd_shell.flash_region)).to_contain_text("went wrong")
    expect(undo).to_have_count(1)
    assert world.scalar("SELECT deleted_at FROM transactions WHERE id = ?", (txn,))
