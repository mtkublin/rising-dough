"""Starter milestone toasts: the first reconciliation and first check-in toast once (T-GS18c).

App target only: the toast comes from the badge refetch (``HX-Trigger`` ``toast``), which the
handoff mockup does not run. The toast carries a ``milestones`` link to the drawer.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.e2e.forms import wait_for_htmx
from tests.e2e.journeys import _world
from tests.ui_map import accounts, shell, starter
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_BALANCED = "Balanced. First reconciliation, Levi's fed."
_NO_SPEND = "Nothing to log. First no-spend check-in, Levi's fed."


def _launch_levi(page: Page, base_url: str, db_path: Path) -> int:
    """Seed an account and an entry 3 days back, then launch Levi with a badge sync.

    A full-page render only reads the starter: it launches on the first badge sync. Launching
    first makes the unlocks so far retroactive, so only a later milestone toasts. The entry keeps
    Levi awake and leaves today open for a check-in. Returns the account id.
    """
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "100.00"},
    ).ok
    assert page.request.post(
        f"{base_url}/categories", form={"name": "Food", "direction": "expense"}
    ).ok
    account_id = db_probe.account_id(db_path, "Checking")
    category_id = db_probe.rows(db_path, "SELECT id FROM categories WHERE name = 'Food'")[0][0]
    assert page.request.post(
        f"{base_url}/transactions",
        form={
            "operation_date": (_world.today() - timedelta(days=3)).isoformat(),
            "category_id": str(category_id),
            "account_id": str(account_id),
            "amount": "30.00",
            "description": "bun",
        },
    ).ok
    assert page.request.get(f"{base_url}/starter/badge", headers={"HX-Request": "true"}).ok
    return account_id


def _reconcile(page: Page, account_id: int, actual: str) -> None:
    to_playwright(page, accounts.reconcile_button(account_id)).click()
    expect(to_playwright(page, accounts.reconcile_dialog)).to_be_visible()
    to_playwright(page, accounts.reconcile_actual).fill(actual)
    with page.expect_response(
        lambda r: r.url.endswith("/reconcile") and r.request.method == "POST"
    ) as resp:
        to_playwright(page, accounts.reconcile_record).click()
    assert resp.value.ok, resp.value.text()


def test_first_reconciliation_toasts_once_with_a_drawer_link(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    account_id = _launch_levi(page, base_url, db_path)
    page.goto(f"{base_url}/accounts")
    wait_for_htmx(page)
    toasts = to_playwright(page, shell.toast_root).get_by_role("status")

    _reconcile(page, account_id, "70.00")
    expect(toasts).to_have_count(1)
    expect(toasts).to_contain_text(_BALANCED)
    link = to_playwright(page, starter.toast_milestones)
    expect(link).to_have_attribute("href", "/starter")
    link.click()
    expect(to_playwright(page, starter.drawer)).to_be_visible()
    assert page.url == f"{base_url}/accounts"  # opened as the dialog, not the full page
    expect(to_playwright(page, starter.drawer.inside(shell.modal_root))).to_have_count(1)
    expect(toasts).to_have_count(0)
    page.keyboard.press("Escape")
    expect(to_playwright(page, starter.drawer.inside(shell.modal_root))).to_have_count(0)

    page.goto(f"{base_url}/accounts")
    wait_for_htmx(page)
    _reconcile(page, account_id, "80.00")
    page.wait_for_timeout(1500)  # the badge refetch has answered by now
    expect(toasts).to_have_count(0)
    announced = db_probe.rows(
        db_path,
        "SELECT milestone FROM starter_milestones WHERE announced_at IS NOT NULL"
        " AND milestone = 'first_reconciliation'",
    )
    assert announced == [("first_reconciliation",)]


def test_only_the_first_check_in_toasts_its_milestone(
    live_server: tuple[str, Path], page: Page
) -> None:
    """The first no-spend check-in is a milestone (one toast); a routine one after it is not."""
    base_url, db_path = live_server
    _launch_levi(page, base_url, db_path)
    page.goto(f"{base_url}/today")
    wait_for_htmx(page)
    toasts = to_playwright(page, shell.toast_root).get_by_role("status")
    to_playwright(page, starter.check_in).click()
    expect(toasts).to_have_count(1)
    expect(toasts).to_contain_text(_NO_SPEND)
    to_playwright(page, starter.undo).click()
    expect(to_playwright(page, starter.check_in)).to_be_visible()
    to_playwright(page, starter.check_in).click()
    expect(page.get_by_role("status").filter(has_text="✓ today's covered")).to_be_visible()
    page.wait_for_timeout(1500)  # the badge refetch has answered by now
    expect(toasts).to_have_count(1)  # still only the milestone toast
