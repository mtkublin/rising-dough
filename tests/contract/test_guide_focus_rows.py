"""Guide focus rows (#779): the pages mark the user's own rows the guide rings and pins."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.services import guide_facts
from tests.contract.conftest import covers

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _account_id(db: sqlite3.Connection, name: str) -> int:
    return int(db.execute("SELECT id FROM accounts WHERE name = ?", (name,)).fetchone()[0])


def _category_id(db: sqlite3.Connection, name: str) -> int:
    return int(db.execute("SELECT id FROM categories WHERE name = ?", (name,)).fetchone()[0])


def _account(client: TestClient, name: str) -> None:
    assert client.post(
        "/accounts", data={"name": name, "currency": "PLN", "opening_balance": "0.00"}
    ).is_success


@covers("GET /accounts")
def test_accounts_mark_each_own_row_and_pin_the_newest(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _account(client, "Old")
    _account(client, "New")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.execute("INSERT INTO accounts(user_id, name, currency) VALUES (2, 'Theirs', 'PLN')")
    db.commit()
    old, new = _account_id(db, "Old"), _account_id(db, "New")
    soup = _soup(client.get("/accounts").text)
    assert {r["data-guide-target"] for r in soup.select("tr[data-guide-target]")} == {
        f"account:{old}",
        f"account:{new}",
    }
    focused = soup.select("tr[data-guide-focus]")
    assert [r["data-guide-target"] for r in focused] == [f"account:{new}"]
    assert focused[0].select_one('[data-guide-pin="1"]') is not None
    assert soup.select(f'tr[data-guide-target="account:{old}"] [data-guide-pin]') == []


@covers("GET /accounts")
def test_accounts_without_rows_carry_no_row_marker(client: TestClient) -> None:
    soup = _soup(client.get("/accounts").text)
    assert soup.select("tr[data-guide-target]") == []
    assert soup.select("[data-guide-focus]") == []


def _entry(client: TestClient, db: sqlite3.Connection, description: str) -> None:
    resp = client.post(
        "/transactions",
        data={
            "operation_date": "2026-11-20",
            "amount": "10.00",
            "category_id": _category_id(db, "Groceries"),
            "account_id": _account_id(db, "Checking"),
            "description": description,
        },
    )
    assert resp.status_code == 200


@covers("GET /ledger")
def test_ledger_marks_rows_and_pins_the_newest_entry(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _account(client, "Checking")
    assert client.post("/categories", data={"name": "Groceries", "direction": "expense"}).is_success
    _entry(client, db, "first")
    _entry(client, db, "second")
    ids = [int(r[0]) for r in db.execute("SELECT id FROM transactions ORDER BY id")]
    soup = _soup(client.get("/ledger").text)
    assert {r["data-guide-target"] for r in soup.select("tr[data-guide-target]")} == {
        f"entry:{i}" for i in ids
    }
    focused = soup.select("tr[data-guide-focus]")
    assert [r["data-guide-target"] for r in focused] == [f"entry:{max(ids)}"]
    assert focused[0].select_one('[data-guide-pin="2"]') is not None


@covers("GET /ledger")
def test_ledger_without_entries_carries_no_row_marker(client: TestClient) -> None:
    soup = _soup(client.get("/ledger").text)
    assert soup.select("tr[data-guide-target]") == []


@covers("GET /plan")
def test_budget_rings_the_first_unbudgeted_category_by_name(
    client: TestClient, db: sqlite3.Connection
) -> None:
    for name in ("Rent", "Groceries"):
        assert client.post("/categories", data={"name": name, "direction": "expense"}).is_success
    soup = _soup(client.get("/plan?tab=budget").text)
    summary = soup.select_one("summary[data-guide-target]")
    assert summary is not None
    assert summary["data-guide-target"] == f"budget:{_category_id(db, 'Groceries')}"
    assert len(soup.select("tr[data-guide-target]")) == 2


def _guide_on(db: sqlite3.Connection, step: str) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (1, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET status = 'in_progress',"
        " current_step = excluded.current_step",
        (step,),
    )
    db.commit()


@covers("GET /plan")
def test_budget_ring_is_the_first_category_with_spending_and_view_equals_facts(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _account(client, "Checking")
    for name in ("Apple", "Banana"):
        assert client.post("/categories", data={"name": name, "direction": "expense"}).is_success
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.execute("INSERT INTO categories(user_id, name, direction) VALUES (2, 'Aardvark', 'expense')")
    db.commit()
    banana = _category_id(db, "Banana")
    apple = _category_id(db, "Apple")
    resp = client.post(
        "/transactions",
        data={
            "operation_date": "2026-11-20",
            "amount": "10.00",
            "category_id": banana,
            "account_id": _account_id(db, "Checking"),
        },
    )
    assert resp.status_code == 200
    _guide_on(db, "budget")
    soup = _soup(client.get("/plan?tab=budget").text)
    assert (
        soup.select_one("summary[data-guide-target]") is None
    )  # open list: the ring is on the row
    assert soup.select_one("details[open]") is not None
    button = soup.select_one("button[data-guide-target]")
    assert button is not None
    assert button["data-guide-target"] == f"budget:{banana}"
    assert guide_facts.build(db, 1, date(2026, 11, 21)).budget_category_id == banana
    markers = {r["data-guide-target"] for r in soup.select("tr[data-guide-target]")}
    assert markers == {f"budget-line:{apple}", f"budget-line:{banana}"}


@covers("GET /plan/rules")
def test_rules_pins_sit_on_the_guides_bill_rule_not_the_first_row(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _account(client, "Checking")
    for name in ("Rent", "Gym"):
        assert client.post("/categories", data={"name": name, "direction": "expense"}).is_success
    account = _account_id(db, "Checking")
    # the page lists monthly rules first; the facts take the earliest due: Rent
    for name, cadence, start in (
        ("Rent", "quarterly", "2026-11-03"),
        ("Gym", "monthly", "2026-11-25"),
    ):
        form = {
            "cadence": cadence,
            "start_date": start,
            "category_id": _category_id(db, name),
            "account_id": account,
            "default_amount": "50.00",
            "default_description": name,
        }
        assert client.post("/recurring", data=form).status_code == 200
    rent_rule = int(db.execute("SELECT MIN(id) FROM recurring_rules").fetchone()[0])
    assert guide_facts.build(db, 1, date(2026, 11, 21)).focus_bill_rule_id == rent_rule
    _guide_on(db, "rules")
    soup = _soup(client.get("/plan/rules").text)
    rows = {r["data-guide-target"]: r for r in soup.select("tr[data-guide-target]")}
    assert set(rows) == {f"rule:{rent_rule}", f"rule:{rent_rule + 1}"}
    assert rows[f"rule:{rent_rule}"].select_one("[data-guide-pin]") is not None
    assert rows[f"rule:{rent_rule + 1}"].select_one("[data-guide-pin]") is None


def _funded(client: TestClient, name: str) -> None:
    assert client.post(
        "/accounts", data={"name": name, "currency": "PLN", "opening_balance": "1000.00"}
    ).is_success


def _allocate(client: TestClient, goal_id: int, account_id: int) -> None:
    assert client.post(
        f"/goals/{goal_id}/allocate",
        data={"account_id": str(account_id), "amount": "500.00", "op_date": "2026-11-21"},
    ).is_success


def _aside_pin_owner(soup: BeautifulSoup) -> list[str]:
    return [
        str(row["data-guide-target"])
        for el in soup.select('[data-guide-pin="2"]')
        if (row := el.find_parent("tr")) is not None
    ]


@covers("GET /accounts")
def test_aside_point_moves_to_the_first_row_that_shows_it_and_back_to_the_focus(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _funded(client, "Old")
    _funded(client, "New")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.execute("INSERT INTO accounts(user_id, name, currency) VALUES (2, 'Theirs', 'PLN')")
    db.commit()
    form = {"kind": "envelope", "name": "Fund", "target_amount": "5000.00", "currency": "PLN"}
    assert client.post("/goals", data=form).is_success
    goal = int(db.execute("SELECT id FROM goals").fetchone()[0])
    old, new = _account_id(db, "Old"), _account_id(db, "New")
    _allocate(client, goal, old)
    soup = _soup(client.get("/accounts").text)
    assert _aside_pin_owner(soup) == [f"account:{old}"]
    assert [r["data-guide-target"] for r in soup.select("tr[data-guide-focus]")] == [
        f"account:{new}"
    ]
    assert soup.select(f'tr[data-guide-target="account:{_account_id(db, "Theirs")}"]') == []
    _allocate(client, goal, new)
    soup = _soup(client.get("/accounts").text)
    assert _aside_pin_owner(soup) == [f"account:{new}"]
