"""T-LU23: "new entry" opens on the tab of its page; a planned or repeating save links to Upcoming.

The frozen suite clock is sat 21 nov 2026 and no income anchor is set, so the pay period is the
calendar month. Dates are seeded relative to ``TODAY``.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.repositories import accounts as accounts_repo, categories as categories_repo
from tests.ui_map import _html, rd_shell
from tests.ui_map.locator import Locator, by_id, role

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("pinned_default_clock")]

USER_ID = 1
TODAY = date(2026, 11, 21)
HX = {"HX-Request": "true", "HX-Target": "modal-root"}


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def ids(db: sqlite3.Connection) -> dict[str, int]:
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN")).id
    cat = categories_repo.create(
        db, USER_ID, NewCategory(name="Groceries", direction=Direction.EXPENSE)
    ).id
    return {"acc": acc, "cat": cat}


def _hrefs(html: str, loc: Locator) -> list[tuple[str | None, str | None]]:
    """(href, hx-get) of every link the locator finds."""
    return [(str(el.get("href")), str(el.get("hx-get"))) for el in _html.resolve(html, loc)]


def _entry(tab: str) -> tuple[str, str]:
    url = f"/add?when={tab}&dialog=1"
    return (url, url)


def test_upcoming_new_entry_opens_planned(client: TestClient) -> None:
    html = client.get("/ledger?view=upcoming").text
    assert _hrefs(html, rd_shell.new_entry) == [_entry("planned")]


def test_upcoming_empty_state_new_entry_opens_planned(client: TestClient) -> None:
    html = client.get("/ledger?view=upcoming").text
    link = role("link", "[ new entry ]", exact=True).inside(by_id("upcoming-empty"))
    assert _hrefs(html, link) == [_entry("planned")]


def test_rules_new_rule_and_empty_state_open_repeats(client: TestClient) -> None:
    html = client.get("/plan/rules").text
    assert _hrefs(html, role("link", "+ new rule", exact=True)) == [_entry("repeats")]
    empty = role("link", "[ new entry ]", exact=True).inside(by_id("rules-results"))
    assert _hrefs(html, empty) == [_entry("repeats")]
    assert _hrefs(html, rd_shell.new_entry) == [_entry("repeats")]
    assert _hrefs(html, rd_shell.tabbar_new_entry) == [_entry("repeats")]


@pytest.mark.parametrize("page", ["/today", "/ledger", "/ledger?view=actual"])
def test_other_pages_open_happened(client: TestClient, page: str) -> None:
    html = client.get(page).text
    assert _hrefs(html, rd_shell.new_entry) == [_entry("happened")]


def test_planned_save_toast_links_to_its_period(
    client: TestClient, ids: dict[str, int], db: sqlite3.Connection
) -> None:
    due = TODAY + timedelta(days=10)  # tue 01 dec 2026: the december period
    r = client.post(
        "/planned",
        data={
            "category": str(ids["cat"]),
            "account_id": str(ids["acc"]),
            "amount": "12.34",
            "operation_date": due.isoformat(),
            "description": "Tax refund",
        },
        headers={**HX, "HX-Current-URL": "http://testserver/plan/rules"},
    )
    assert r.status_code == 200
    toast = json.loads(r.headers["HX-Trigger"])["toast"]
    assert toast == {
        "variant": "success",
        "message": "planned · Tax refund saved for tue 01 dec",
        "action_url": "/ledger?view=upcoming&from=2026-12-01&to=2026-12-31",
        "action_label": "view →",
    }
    assert not _html.exists(r.text, rd_shell.flash_saved)
    assert _html.text_of(r.text, rd_shell.modal_root) == ""
    row = db.execute("SELECT amount, description FROM planned_transactions").fetchone()
    assert (row[0], row[1]) == (1234, "Tax refund")


def test_rule_save_toast_links_to_the_first_occurrence_period(
    client: TestClient, ids: dict[str, int]
) -> None:
    start = TODAY + timedelta(days=16)  # mon 07 dec 2026
    r = client.post(
        "/recurring",
        data={
            "cadence": "monthly",
            "start_date": start.isoformat(),
            "category_id": ids["cat"],
            "account_id": ids["acc"],
            "default_amount": "500",
            "default_description": "Gym",
        },
        headers={**HX, "HX-Current-URL": "http://testserver/plan/rules"},
    )
    assert r.status_code == 200
    toast = json.loads(r.headers["HX-Trigger"])["toast"]
    assert toast == {
        "variant": "success",
        "message": "repeats · Gym saved · first on mon 07 dec",
        "action_url": "/ledger?view=upcoming&from=2026-12-01&to=2026-12-31",
        "action_label": "view →",
    }


def test_failing_save_shows_its_error_and_no_toast(client: TestClient, ids: dict[str, int]) -> None:
    r = client.post(
        "/planned",
        data={
            "category": str(ids["cat"]),
            "account_id": str(ids["acc"]),
            "amount": "",
            "operation_date": TODAY.isoformat(),
        },
        headers=HX,
    )
    assert r.status_code == 422
    assert "toast" not in r.headers.get("HX-Trigger", "")
    assert _html.error_lines(r.text)


def test_credit_limit_line_only_on_happened(client: TestClient, ids: dict[str, int]) -> None:
    for tab, present in (("happened", True), ("planned", False), ("repeats", False)):
        html = client.get(f"/add?when={tab}&dialog=1", headers=HX).text
        assert _html.exists(html, by_id("credit-line")) is present, tab
