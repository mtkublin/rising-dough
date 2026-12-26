"""Shared seed for the accounts tour: two accounts with goal money on both (#786).

The tour's pins 2 (set aside) and 3 (over) draw only with goal money, so a test that needs all six
points seeds this first.
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page

from tests.e2e import db_probe

ACCOUNTS: tuple[dict[str, str | float | bool], ...] = (
    {"name": "Everyday", "currency": "PLN", "opening_balance": "4240.00"},
    {"name": "Savings", "currency": "PLN", "opening_balance": "12000.00"},
)


def seed_accounts_with_goal_money(base_url: str, db_path: Path, page: Page) -> None:
    """Two accounts; 100.00 set aside on Everyday (4240.00) and 10000.00 on Savings (12000.00),
    then Savings is reconciled down to 8000.00: it is over by 2000.00 (an allocation must fit the
    free balance, so over-holding is only reachable by lowering the balance afterwards). The tour's
    set-aside slot sits on Everyday, its over slot on Savings."""
    for form in ACCOUNTS:
        assert page.request.post(f"{base_url}/accounts", form=form).ok
    goal: dict[str, str | float | bool] = {
        "kind": "envelope",
        "name": "Trip",
        "target_amount": "50000.00",
        "currency": "PLN",
    }
    assert page.request.post(f"{base_url}/goals", form=goal).ok
    goal_id = db_probe.rows(db_path, "SELECT id FROM goals")[0][0]
    for name, amount in (("Everyday", "100.00"), ("Savings", "10000.00")):
        account_id = db_probe.rows(db_path, "SELECT id FROM accounts WHERE name = ?", name)[0][0]
        alloc: dict[str, str | float | bool] = {
            "account_id": str(account_id),
            "amount": amount,
            "op_date": "2026-01-05",
        }
        assert page.request.post(f"{base_url}/goals/{goal_id}/allocate", form=alloc).ok
    savings = db_probe.rows(db_path, "SELECT id FROM accounts WHERE name = 'Savings'")[0][0]
    reconcile: dict[str, str | float | bool] = {"actual_balance": "8000.00"}
    assert page.request.post(f"{base_url}/accounts/{savings}/reconcile", form=reconcile).ok
