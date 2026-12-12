"""Every mutation that can feed the starter sends ``starter-changed`` (T-GS15c, S1.8).

One assertion per route family, on the parsed ``HX-Trigger`` JSON, with the events each route
already sent kept exactly; a failed write and a non-feeding route send no ``starter-changed``.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    goals as goals_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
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


NO_BALANCE = {k: v for k, v in LEDGER_FAMILY.items() if k != "balance-stale"}
PROMOTE_EVENTS = {
    "ledger-stale": True,
    "forecast-stale": True,
    "balance-stale": True,
    "today-stale": True,
    STARTER: True,
}
STALE_THREE = {"balance-stale": True, "forecast-stale": True, "ledger-stale": True}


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


# --- T-GS15e: milestone sources and ledger edits ---------------------------------------------


def _events(response: object) -> dict[str, object]:
    """The HX-Trigger events without the toast payload (its text is asserted elsewhere)."""
    return {k: v for k, v in _triggers(response).items() if k != "toast"}


def _txn(db: sqlite3.Connection, acct: int, cat: int, settings: Settings) -> int:
    txn = transactions_repo.create(
        db,
        1,
        NewTransaction(
            operation_date=clock.today_local(settings),
            category_id=cat,
            account_id=acct,
            amount=1500,
            description="seed",
        ),
    )
    db.commit()
    return txn.id


@covers("POST /accounts")
def test_account_create_sends_starter_changed_with_its_stale_event(client: TestClient) -> None:
    r = client.post("/accounts", data={"name": "Cash", "currency": "PLN"}, headers=HX)
    assert r.status_code == 200
    assert _events(r) == {"balance-stale": True, STARTER: True}


@covers("POST /accounts")
def test_a_refused_account_create_sends_no_starter_changed(client: TestClient) -> None:
    r = client.post("/accounts", data={"name": "", "currency": "PLN"}, headers=HX)
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /goals")
def test_goal_create_sends_starter_changed_with_its_today_event(client: TestClient) -> None:
    form = {"kind": "envelope", "name": "Trip", "target_amount": "800.00", "currency": "PLN"}
    r = client.post("/goals", data=form, headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"today-stale": True, STARTER: True}


@covers("POST /goals")
def test_a_refused_goal_create_sends_no_starter_changed(client: TestClient) -> None:
    r = client.post("/goals", data={"kind": "envelope", "name": " "}, headers=HX)
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /categories")
def test_category_create_sends_starter_changed_with_its_stale_events(client: TestClient) -> None:
    r = client.post("/categories", data={"name": "Pets", "direction": "expense"}, headers=HX)
    assert r.status_code == 200
    assert _events(r) == {"budget-stale": True, "settings-categories-stale": True, STARTER: True}


@covers("POST /categories")
def test_a_refused_category_create_sends_no_starter_changed(client: TestClient) -> None:
    r = client.post("/categories", data={"name": " ", "direction": "expense"}, headers=HX)
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /categories/picker")
def test_picker_category_create_sends_starter_changed(client: TestClient) -> None:
    r = client.post("/categories/picker", data={"name": "Pets"}, headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {STARTER: True}


@covers("POST /recurring")
def test_recurring_rule_create_sends_starter_changed_with_its_stale_events(
    client: TestClient, db: sqlite3.Connection
) -> None:
    acct, cat = _account(db), _expense(db)
    form = {
        "cadence": "monthly",
        "start_date": "2026-02-01",
        "category_id": cat,
        "account_id": acct,
        "default_amount": "500",
        "default_description": "rule",
    }
    r = client.post("/recurring", data=form)
    assert r.status_code == 200
    assert _events(r) == NO_BALANCE | {STARTER: True}


@covers("POST /recurring")
def test_a_refused_recurring_create_sends_no_starter_changed(client: TestClient) -> None:
    r = client.post("/recurring", data={"cadence": "monthly"})
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /planned")
def test_planned_create_sends_starter_changed_with_its_stale_events(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    form = {
        "operation_date": (clock.today_local(_migrated) + timedelta(days=5)).isoformat(),
        "category_id": cat,
        "account_id": acct,
        "amount": "25.00",
        "description": "later",
    }
    r = client.post("/planned", data=form)
    assert r.status_code == 200
    assert _events(r) == NO_BALANCE | {STARTER: True}


@covers("POST /planned")
def test_a_refused_planned_create_sends_no_starter_changed(client: TestClient) -> None:
    r = client.post("/planned", data={"amount": "x"})
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /transactions/{txn_id}")
def test_transaction_edit_sends_starter_changed_with_its_stale_events(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    tid = _txn(db, acct, cat, _migrated)
    form = {
        "operation_date": clock.today_local(_migrated).isoformat(),
        "category_id": cat,
        "account_id": acct,
        "amount": "77.00",
        "description": "edited",
    }
    r = client.post(f"/transactions/{tid}", data=form)
    assert r.status_code == 200
    assert _triggers(r) == STALE_THREE | {STARTER: True}


@covers("POST /transactions/{txn_id}")
def test_a_refused_transaction_edit_sends_no_starter_changed(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    tid = _txn(db, acct, cat, _migrated)
    form = {"operation_date": "2026-12-01", "category_id": cat, "account_id": acct, "amount": "0"}
    r = client.post(f"/transactions/{tid}", data=form)
    assert r.status_code == 422
    assert STARTER not in _triggers(r)


@covers("POST /transactions/{txn_id}/delete", "POST /transactions/{txn_id}/restore")
def test_transaction_delete_and_restore_send_starter_changed(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    tid = _txn(db, acct, cat, _migrated)
    deleted = client.post(f"/transactions/{tid}/delete")
    assert deleted.status_code == 200
    assert _events(deleted) == STALE_THREE | {STARTER: True}
    restored = client.post(f"/transactions/{tid}/restore")
    assert restored.status_code == 200
    assert _events(restored) == {
        "balance-stale": True,
        "forecast-stale": True,
        "ledger-stale": True,
        STARTER: True,
    }


@covers("POST /transactions/{txn_id}/restore")
def test_a_refused_transaction_restore_sends_no_starter_changed(client: TestClient) -> None:
    r = client.post("/transactions/99999/restore")
    assert r.status_code == 404
    assert STARTER not in _triggers(r)


@covers("POST /planned/batch/promote-due", "POST /planned/batch/undo")
def test_planned_batch_promote_and_undo_send_starter_changed(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acct, cat = _account(db), _expense(db)
    today = clock.today_local(_migrated)
    planned_repo.create(
        db,
        1,
        NewPlannedTransaction(
            operation_date=today, category_id=cat, account_id=acct, amount=2500, description="due"
        ),
    )
    db.commit()
    r = client.post("/planned/batch/promote-due")
    assert r.status_code == 204
    planned = db.execute("SELECT id FROM planned_transactions").fetchone()[0]
    assert _triggers(r) == {
        **PROMOTE_EVENTS,
        "toast": {
            "variant": "success",
            "message": "Promoted 1 planned row(s)",
            "undo_url": "/planned/batch/undo",
            "undo_payload": {"promoted_txn_ids": [1], "promoted_planned_ids": [planned]},
        },
    }
    payload = json.loads(r.headers["HX-Trigger"])["toast"]["undo_payload"]
    undo = client.post(
        "/planned/batch/undo",
        data={
            "promoted_txn_ids": ",".join(map(str, payload["promoted_txn_ids"])),
            "promoted_planned_ids": ",".join(map(str, payload["promoted_planned_ids"])),
        },
    )
    assert undo.status_code == 204
    assert _triggers(undo) == {
        **PROMOTE_EVENTS,
        "toast": {"variant": "info", "message": "Undone"},
    }


def test_passkeys_js_dispatches_starter_changed_on_body_after_a_successful_add() -> None:
    source = Path("src/budget_planner/web/static/rd/js/passkeys.js").read_text()
    add_flow = source.split("function bindRegister", 1)[1]
    dispatch = 'document.body.dispatchEvent(new CustomEvent("starter-changed", { bubbles: true }))'
    assert add_flow.index("throw new Error(res.data.error") < add_flow.index(dispatch)
    assert add_flow.index(dispatch) < add_flow.index("goTo(res.data.redirect)")
