"""Guide focus rows (#779): the pages mark the user's own rows the guide rings and pins."""

from __future__ import annotations

import sqlite3

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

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
