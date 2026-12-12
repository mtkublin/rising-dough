"""Every mutation that can feed the starter sends ``starter-changed`` (T-GS15c, S1.8).

One assertion per route family, on the parsed ``HX-Trigger`` JSON, with the events each route
already sent kept exactly; a failed write and a non-feeding route send no ``starter-changed``.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import timedelta

from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    goals as goals_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04e import HX

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

STARTER = "starter-changed"
LEDGER_FAMILY = {
    "balance-stale": True,
    "forecast-stale": True,
    "ledger-stale": True,
    "today-stale": True,
    "budget-stale": True,
}


def _triggers(response: object) -> dict[str, object]:
    raw = response.headers.get("HX-Trigger")  # type: ignore[attr-defined]  # httpx Response
    return json.loads(raw) if raw else {}


def _account(db: sqlite3.Connection) -> int:
    account = accounts_repo.create(
        db, 1, NewAccount(name="Main", currency="PLN", opening_balance=140_000)
    )
    db.commit()
    return account.id


def _expense(db: sqlite3.Connection) -> int:
    cat = categories_repo.create(db, 1, NewCategory(name="Food", direction=Direction.EXPENSE))
    db.commit()
    return cat.id


def _goal(db: sqlite3.Connection) -> int:
    goal = goals_repo.insert_goal(
        db, 1, NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=800_000, currency="PLN")
    )
    db.commit()
    return goal.id


def _alloc_form(account_id: int, amount: str) -> dict[str, str]:
    return {"account_id": str(account_id), "amount": amount, "op_date": "2026-12-01"}


@covers("POST /goals/{goal_id}/allocate")
def test_allocate_sends_starter_changed_with_its_today_event(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid, acct = _goal(db), _account(db)
    r = client.post(f"/goals/{gid}/allocate", data=_alloc_form(acct, "300.00"), headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"today-stale": True, STARTER: True}


@covers("POST /goals/{goal_id}/release")
def test_release_sends_starter_changed_with_its_today_event(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid, acct = _goal(db), _account(db)
    client.post(f"/goals/{gid}/allocate", data=_alloc_form(acct, "300.00"), headers=HX)
    r = client.post(f"/goals/{gid}/release", data=_alloc_form(acct, "100.00"), headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"today-stale": True, STARTER: True}


@covers("POST /goals/{goal_id}/allocate")
def test_a_refused_allocation_sends_no_starter_changed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid, acct = _goal(db), _account(db)
    r = client.post(f"/goals/{gid}/allocate", data=_alloc_form(acct, "999999.00"), headers=HX)
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /goals/{goal_id}")
def test_goal_edit_sends_starter_changed_with_its_today_event(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid = _goal(db)
    form = {
        "kind": "envelope",
        "name": "Trip 2",
        "target_amount": "900.00",
        "deadline": "",
        "color": "",
        "note": "",
    }
    r = client.post(f"/goals/{gid}", data=form, headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"today-stale": True, STARTER: True}


@covers("POST /accounts/{account_id}/reconcile")
def test_reconcile_sends_starter_changed_with_its_stale_events(
    client: TestClient, db: sqlite3.Connection
) -> None:
    acct = _account(db)
    r = client.post(f"/accounts/{acct}/reconcile", data={"actual_balance": "123.45"})
    assert r.status_code == 200
    assert _triggers(r) == {"balance-stale": True, "forecast-stale": True, STARTER: True}


@covers("POST /transactions")
def test_transaction_create_sends_starter_changed_with_its_stale_events(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    form = {
        "operation_date": clock.today_local(_migrated).isoformat(),
        "category_id": cat,
        "account_id": acct,
        "amount": "12.34",
        "description": "starter",
    }
    r = client.post("/transactions", data=form)
    assert r.status_code == 200
    assert _triggers(r) == {**LEDGER_FAMILY, STARTER: True}


@covers("POST /planned/{planned_id}/promote")
def test_planned_promote_sends_starter_changed_with_its_stale_events(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    today = clock.today_local(_migrated)
    planned = planned_repo.create(
        db,
        1,
        NewPlannedTransaction(
            operation_date=today + timedelta(days=5),
            category_id=cat,
            account_id=acct,
            amount=2500,
            description="planned",
        ),
    )
    db.commit()
    r = client.post(
        f"/planned/{planned.id}/promote",
        data={"operation_date": today.isoformat(), "amount": "25.00", "description": "p"},
    )
    assert r.status_code == 200
    assert _triggers(r) == {**LEDGER_FAMILY, STARTER: True}


@covers("POST /recurring/{rule_id}/promote")
def test_recurring_promote_sends_starter_changed_with_its_stale_events(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    today = clock.today_local(_migrated)
    rule = recurring_repo.create_rule(
        db,
        1,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=today - timedelta(days=40),
            category_id=cat,
            account_id=acct,
            default_amount=50_000,
            default_description="rule",
        ),
    )
    db.commit()
    r = client.post(
        f"/recurring/{rule.id}/promote",
        data={"operation_date": today.isoformat(), "amount": "33", "description": "r"},
    )
    assert r.status_code == 200
    expected = {k: v for k, v in LEDGER_FAMILY.items() if k != "balance-stale"}
    assert _triggers(r) == {**expected, STARTER: True}


@covers("POST /budget/defaults/{category_id}")
def test_budget_default_write_sends_starter_changed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat = _expense(db)
    r = client.post(f"/budget/defaults/{cat}", data={"amount": "15.50"})
    assert r.status_code == 200
    assert _triggers(r) == {"budget-stale": True, STARTER: True}


@covers("POST /budget/rules/{category_id}/overrides")
def test_budget_override_write_sends_starter_changed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat = _expense(db)
    r = client.post(
        f"/budget/rules/{cat}/overrides", data={"tier": "recurring", "month": "6", "amount": "250"}
    )
    assert r.status_code == 200
    assert _triggers(r) == {"budget-stale": True, STARTER: True}


@covers("POST /budget/defaults/{category_id}")
def test_a_refused_budget_default_sends_no_starter_changed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat = _expense(db)
    r = client.post(f"/budget/defaults/{cat}", data={"amount": "not money"})
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /categories/{category_id}")
def test_category_rename_sends_no_starter_changed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat = _expense(db)
    r = client.post(f"/categories/{cat}", data={"name": "Groceries"}, headers=HX)
    assert r.status_code == 200
    assert STARTER not in _triggers(r)


@covers("POST /budget/preferences/income-anchor")
def test_income_anchor_preference_sends_no_starter_changed(client: TestClient) -> None:
    r = client.post("/budget/preferences/income-anchor", data={"category_id": ""})
    assert r.status_code == 200
    assert _triggers(r) == {"budget-stale": True}
