"""Today and the forecast leave out an account with no cached FX rate (T-UR100, ADR-0139, F7.4)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.repositories import accounts as accounts_repo
from tests.ui_map import _html, plan_forecast, today

NOTE = "rate unavailable for USD: left out of totals"


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


def _add(db: sqlite3.Connection, user_id: int, name: str, ccy: str, minor: int) -> None:
    accounts_repo.create(db, user_id, NewAccount(name=name, currency=ccy, opening_balance=minor))
    db.commit()


def _hero(client: TestClient) -> str:
    page = client.get("/plan?tab=forecast")
    assert page.status_code == 200
    return _html.text_of(page.text, plan_forecast.hero)


def test_today_skips_the_unconvertible_account_and_names_the_currency(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _add(db, 1, "Zloty", "PLN", 25000)
    _add(db, 1, "Dollars", "USD", 10000)
    page = client.get("/today")
    assert page.status_code == 200
    net = _html.text_of(page.text, today.net_worth)
    assert "250.00" in net
    assert "assets 250.00" in net
    assert "350.00" not in net
    assert _html.text_of(page.text, today.rate_note) == NOTE


def test_today_without_a_missing_rate_has_no_note(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _add(db, 1, "Zloty", "PLN", 25000)
    page = client.get("/today")
    assert page.status_code == 200
    assert not _html.exists(page.text, today.rate_note)


def test_forecast_skips_the_unconvertible_account(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _add(db, 1, "Zloty", "PLN", 25000)
    baseline = _hero(client)
    assert "250.00" in baseline
    _add(db, 1, "Dollars", "USD", 10000)
    page = client.get("/plan?tab=forecast")
    assert page.status_code == 200
    assert _html.text_of(page.text, plan_forecast.hero) == f"{baseline} {NOTE}"
    assert _html.text_of(page.text, plan_forecast.rate_note) == NOTE


def test_forecast_without_a_missing_rate_has_no_note(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _add(db, 1, "Zloty", "PLN", 25000)
    page = client.get("/plan?tab=forecast")
    assert page.status_code == 200
    assert not _html.exists(page.text, plan_forecast.rate_note)


def test_other_users_unconvertible_account_is_absent(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("INSERT INTO users(id, name) VALUES (2, 'other')")
    _add(db, 2, "Their Dollars", "USD", 99900)
    _add(db, 1, "Zloty", "PLN", 25000)
    today_page = client.get("/today")
    forecast_page = client.get("/plan?tab=forecast")
    assert today_page.status_code == forecast_page.status_code == 200
    assert not _html.exists(today_page.text, today.rate_note)
    assert not _html.exists(forecast_page.text, plan_forecast.rate_note)
