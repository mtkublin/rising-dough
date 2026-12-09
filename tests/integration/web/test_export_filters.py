"""T-UR34b (ADR-0134 section 6): exports honour the live tab filters."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    transactions as transactions_repo,
)
from tests.auth_support import seed_login_user

pytestmark = pytest.mark.integration

USER_ID = 1
OTHER_ID = 2


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def ids(db: sqlite3.Connection) -> dict[str, int]:
    main = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    sav = accounts_repo.create(db, USER_ID, NewAccount(name="Savings", currency="PLN"))
    rent = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    )
    food = categories_repo.create(
        db, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    pay = categories_repo.create(db, USER_ID, NewCategory(name="Pay", direction=Direction.INCOME))
    return {"main": main.id, "sav": sav.id, "rent": rent.id, "food": food.id, "pay": pay.id}


def _txn(
    db: sqlite3.Connection, acc: int, cat: int, amount: int, desc: str, *, user: int = 1
) -> None:
    transactions_repo.create(
        db,
        user,
        NewTransaction(
            operation_date=date(2026, 10, 5),
            category_id=cat,
            account_id=acc,
            amount=amount,
            description=desc,
        ),
    )


def _rows(text: str) -> list[str]:
    return text.strip().splitlines()[1:]


def test_transactions_export_honours_direction(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _txn(db, ids["main"], ids["food"], 1250, "lunch")
    _txn(db, ids["main"], ids["pay"], 500000, "salary")
    r = client.get("/transactions/export?format=csv&direction=expense")
    assert r.status_code == 200
    assert [ln.split(",")[2:5] for ln in _rows(r.text)] == [["1250", "PLN", "lunch"]]
    r = client.get("/transactions/export?format=csv&direction=income")
    assert [ln.split(",")[2:5] for ln in _rows(r.text)] == [["500000", "PLN", "salary"]]
    assert len(_rows(client.get("/transactions/export?format=csv").text)) == 2


def test_transactions_export_hides_other_users_rows(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _txn(db, ids["main"], ids["food"], 1250, "mine")
    seed_login_user(db, user_id=OTHER_ID, email="two@example.test")
    acc = accounts_repo.create(db, OTHER_ID, NewAccount(name="Theirs", currency="PLN"))
    cat = categories_repo.create(
        db, OTHER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    _txn(db, acc.id, cat.id, 999, "theirs", user=OTHER_ID)
    r = client.get("/transactions/export?format=csv&direction=expense")
    assert [ln.split(",")[4] for ln in _rows(r.text)] == ["mine"]
