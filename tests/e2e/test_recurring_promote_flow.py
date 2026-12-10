"""E2E: add recurring rule → add one-off planned → promote the planned row.

Ledger > Upcoming (T-LU15) lists planned items and rule occurrences together. This
test exercises the persisted planned promotion path from its row (rule occurrences
carry the same promote button; their dialog is covered elsewhere).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.e2e.forms import PANEL, wait_for_htmx
from tests.e2e.ui_actions import fill_stable, submit_ok
from tests.ui_map import ledger
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e


def test_recurring_rule_and_planned_promote_cycle(
    live_server: tuple[str, Path],
    page: Page,
) -> None:
    base_url, db_path = live_server

    # Seed account + category.
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    assert page.request.post(
        f"{base_url}/categories",
        form={"name": "Rent", "direction": "expense"},
    ).ok

    account_id = db_probe.account_id(db_path, "Checking")
    category_id = db_probe.category_id(db_path, "Rent")

    # Create a monthly recurring rule starting 2026-01-15 for 50.00. The rule
    # surfaces as rule rows of Upcoming.
    assert page.request.post(
        f"{base_url}/recurring",
        form={
            "cadence": "monthly",
            "start_date": "2026-01-15",
            "category_id": str(category_id),
            "account_id": str(account_id),
            "default_amount": "50.00",
            "default_description": "rent",
        },
    ).ok
    rule_id = db_probe.rule_id(db_path, "rent")

    # Upcoming lists the rule's occurrences as rule rows, never as planned rows.
    upcoming = f"{base_url}/ledger?view=upcoming&all=1"
    page.goto(upcoming)
    expect(to_playwright(page, ledger.recurring_row(rule_id)).first).to_be_visible()
    expect(to_playwright(page, ledger.any_planned_row)).to_have_count(0)

    # Create a one-off planned so promotion is a real router call.
    planned_resp = page.request.post(
        f"{base_url}/planned",
        form={
            "operation_date": "2026-01-20",
            "category_id": str(category_id),
            "account_id": str(account_id),
            "amount": "25.00",
            "description": "one-off",
        },
    )
    assert planned_resp.ok, planned_resp.text()

    # The persisted row shows in the Planned tab.
    planned_id = db_probe.planned_id(db_path, "one-off")
    page.goto(upcoming)
    expect(to_playwright(page, ledger.planned_row(planned_id))).to_be_visible()

    # Promote through the row's promote dialog (link opens #modal-root, T-UR24), edited amount.
    wait_for_htmx(page)
    to_playwright(page, ledger.planned_promote(planned_id)).click()
    expect(to_playwright(page, PANEL)).to_be_visible()
    fill_stable(to_playwright(page, ledger.overlay_field(ledger.field_date)), "2026-01-22")
    fill_stable(to_playwright(page, ledger.overlay_field(ledger.field_amount)), "27.50")
    fill_stable(to_playwright(page, ledger.overlay_field(ledger.field_note)), "promoted one-off")
    # The typed values must still be in the form when it posts (a re-render would reset them).
    expect(to_playwright(page, ledger.overlay_field(ledger.field_amount))).to_have_value("27.50")
    expect(to_playwright(page, ledger.overlay_field(ledger.field_note))).to_have_value(
        "promoted one-off"
    )
    submit_ok(page, ledger.overlay_promote, path=f"/planned/{planned_id}/promote")

    # DB: the planned row points at the new transaction, with the edited amount.
    assert db_probe.txn_amounts(db_path, "promoted one-off") == [2750]
    assert db_probe.scalar(
        db_path, "SELECT promoted_to_txn_id FROM planned_transactions WHERE id = ?", planned_id
    )

    # Verify the transaction appears on the unified ledger (Phase 6 — T-064
    # collapsed /transactions, /planned, /recurring into /ledger?view=…).
    page.goto(f"{base_url}/ledger?view=actual")
    expect(to_playwright(page, ledger.table_container)).to_contain_text("27.50")
