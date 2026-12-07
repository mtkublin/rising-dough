"""Custom category colours in re-rendered settings rows and dialog pickers (T-UR110, ADR-0107).

A custom hue prints ``data-color="c-<hex>"`` plus an inert ``data-color-rules`` span; every fragment
that renders such a chip carries the rules for its own categories. A second user's hues never show.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi.testclient import TestClient

from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    categories as categories_repo,
    transactions as transactions_repo,
)
from tests.auth_support import seed_login_user
from tests.contract.test_plan_support import USER_ID
from tests.ui_map import _html

pytest_plugins = ("tests.contract.test_plan_support",)

_RULE = '[data-color="c-00b7db"]{--cat:#00b7db;--cat-edge:'


def _other_user(db: sqlite3.Connection) -> None:
    seed_login_user(db, user_id=2, email="other@example.com")
    categories_repo.create(
        db, 2, NewCategory(name="Hidden", direction=Direction.EXPENSE, color="#abcdef")
    )
    db.commit()


def _fees(db: sqlite3.Connection) -> None:
    categories_repo.create(
        db, USER_ID, NewCategory(name="Bank Fees", direction=Direction.EXPENSE, color="#00b7db")
    )
    db.commit()


def test_settings_category_edit_response_carries_the_new_rule(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat = categories_repo.create(db, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE))
    db.commit()
    r = client.post(f"/categories/{cat.id}", data={"name": "Food", "color": "#123456"})
    assert r.status_code == 200
    rules = _html.color_rules(r.text)
    assert rules.startswith('[data-color="c-123456"]{--cat:#123456;--cat-edge:')
    assert rules.count("c-123456") == 1


def test_ledger_edit_dialog_carries_rules_for_categories_without_rows(
    client: TestClient, db: sqlite3.Connection, account_id: int
) -> None:
    _fees(db)
    used = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    )
    tid = transactions_repo.create(
        db,
        USER_ID,
        NewTransaction(
            operation_date=date(2026, 10, 5),
            category_id=used.id,
            account_id=account_id,
            amount=1_000,
            description="x",
        ),
    ).id
    db.commit()
    _other_user(db)
    page = client.get(f"/transactions/{tid}/edit", headers={"HX-Request": "true"}).text
    assert _html.color_rules(page).startswith(_RULE)
    assert "abcdef" not in page
    assert "Hidden" not in page


def test_today_quick_add_dialog_carries_rules(
    client: TestClient, db: sqlite3.Connection, account_id: int
) -> None:
    _fees(db)
    _other_user(db)
    page = client.get("/add", headers={"HX-Request": "true"}).text
    assert _html.color_rules(page).startswith(_RULE)
    assert "abcdef" not in page
