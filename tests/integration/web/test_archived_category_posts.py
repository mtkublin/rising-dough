"""F1.6a over HTTP: an archived category is a 422 on the category field and nothing is written."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.repositories import accounts as accounts_repo, categories as categories_repo
from tests.ui_map import _html

USER_ID = 1
FROM_DIALOG = {"HX-Request": "true", "HX-Target": "modal-root"}
CATEGORY_ERROR = {"catpick-new-entry-error": "▲ unknown category"}
_TABLES = ("transactions", "planned_transactions", "recurring_rules", "audit_log")


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def ids(db: sqlite3.Connection) -> dict[str, int]:
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    live = categories_repo.create(
        db, USER_ID, NewCategory(name="Live", direction=Direction.EXPENSE)
    )
    old = categories_repo.create(db, USER_ID, NewCategory(name="Old", direction=Direction.EXPENSE))
    categories_repo.soft_delete(db, USER_ID, old.id)
    return {"acc": acc.id, "live": live.id, "old": old.id}


def _counts(db: sqlite3.Connection) -> list[int]:
    return [
        int(db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])  # noqa: S608  # fixed names
        for t in _TABLES
    ]


_ENTRY = {"amount": "12.50", "operation_date": "2026-12-01"}
_RULE = {
    "start_date": "2026-12-01",
    "cadence": "monthly",
    "amount_source": "fixed",
    "default_amount": "12.50",
}


@pytest.mark.parametrize(
    ("path", "extra"),
    [("/transactions", _ENTRY), ("/planned", _ENTRY), ("/recurring", _RULE)],
)
def test_archived_category_is_a_422_and_writes_nothing(
    client: TestClient,
    db: sqlite3.Connection,
    ids: dict[str, int],
    path: str,
    extra: dict[str, str],
) -> None:
    before = _counts(db)
    r = client.post(
        path,
        data={"category": str(ids["old"]), "account_id": str(ids["acc"]), **extra},
        headers=FROM_DIALOG,
    )
    assert r.status_code == 422
    assert _html.error_lines(r.text) == CATEGORY_ERROR
    assert _counts(db) == before


def test_active_category_is_stored(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    r = client.post(
        "/transactions",
        data={"category": str(ids["live"]), "account_id": str(ids["acc"]), **_ENTRY},
        headers=FROM_DIALOG,
    )
    assert r.status_code == 200
    row = db.execute("SELECT category_id, amount FROM transactions").fetchone()
    assert (row[0], row[1]) == (ids["live"], 1250)
