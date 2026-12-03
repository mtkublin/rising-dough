"""ADR-0139: a missing FX rate never fetches on render; unrated accounts are left out or 503.

ADR-0139 amendment 2026-12-03 (T-UR100, F7.4) splits the pages in two groups:

- Skip-with-note pages (200): Today and the forecast (``/today``, ``/forecast``,
  ``/plan?tab=forecast``) leave the unrated account out of totals and name the currency
  in a note. An opening balance alone is enough to show this.
- Still-need-the-rate pages (503): Plan budget (``/plan?tab=budget``) converts every
  transaction in the month, so a transaction in an unrated currency answers 503 with the
  missing pair named. An opening balance alone does not reach it. Plan year is not in this
  group: its grid reads budget tables only and never converts a transaction.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.adapters.fx import nbp
from budget_planner.cli import refresh_fx
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    fx as fx_repo,
    transactions as transactions_repo,
)
from tests.ui_map import _html

USER_ID = 1


def _eur_account(settings: Settings) -> None:
    conn = get_connection(settings)
    try:
        accounts_repo.create(
            conn, USER_ID, NewAccount(name="Euro", currency="EUR", opening_balance=100_000)
        )
    finally:
        conn.close()


def _eur_spend_in_budgeted_category(settings: Settings) -> None:
    """A EUR account with an expense this month in a category that has a budget."""
    conn = get_connection(settings)
    try:
        food = categories_repo.create(
            conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
        ).id
        budgets_repo.set_default(conn, USER_ID, NewBudgetDefault(category_id=food, amount=100_000))
        euro = accounts_repo.create(
            conn, USER_ID, NewAccount(name="Euro", currency="EUR", opening_balance=100_000)
        ).id
        transactions_repo.create(
            conn,
            USER_ID,
            NewTransaction(
                operation_date=clock.today_local(settings),
                category_id=food,
                account_id=euro,
                amount=3_000,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def test_plan_budget_with_eur_spend_and_no_rate_is_503_without_network(
    client: TestClient,
    _migrated: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _boom(*_a: object, **_k: object) -> None:
        raise AssertionError("network FX fetch during page render")

    monkeypatch.setattr(nbp.NbpRateSource, "latest_table", _boom)
    monkeypatch.setattr(nbp, "make_client", _boom)
    _eur_spend_in_budgeted_category(_migrated)
    response = client.get("/plan?tab=budget")
    assert response.status_code == 503
    assert "EUR->PLN" in _html.page_text(response.text)


@pytest.mark.parametrize("route", ["/today", "/forecast", "/plan?tab=forecast"])
def test_page_with_foreign_account_and_no_rate_is_left_out_without_network(
    client: TestClient,
    _migrated: Settings,
    monkeypatch: pytest.MonkeyPatch,
    route: str,
) -> None:
    def _boom(*_a: object, **_k: object) -> None:
        raise AssertionError("network FX fetch during page render")

    monkeypatch.setattr(nbp.NbpRateSource, "latest_table", _boom)
    monkeypatch.setattr(nbp, "make_client", _boom)
    _eur_account(_migrated)
    response = client.get(route)
    assert response.status_code == 200
    assert "rate unavailable for EUR: left out of totals" in _html.page_text(response.text)


def test_refresh_cli_caches_rate_and_page_then_renders(
    client: TestClient, _migrated: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    _eur_account(_migrated)
    day = clock.today_local(_migrated).isoformat()  # a table must not be stale (ADR-0145)
    payload = [
        {
            "table": "A",
            "effectiveDate": day,
            "rates": [{"currency": "euro", "code": "EUR", "mid": 4.2}],
        }
    ]
    transport = httpx.MockTransport(lambda _r: httpx.Response(200, json=payload))
    db_path = _migrated.database_url.removeprefix("sqlite:///")
    rc = refresh_fx.main(["--db", db_path, "--currency", "EUR"], transport=transport)
    assert rc == 0
    assert f"{day}: inserted 1, updated 0, unchanged 0" in capsys.readouterr().out
    conn = get_connection(_migrated)
    try:
        assert [
            (str(r.date), r.from_ccy, str(r.rate)) for r in fx_repo.list_rates_to(conn, "PLN")
        ] == [(day, "EUR", "4.2")]
    finally:
        conn.close()
    assert client.get("/today").status_code == 200
