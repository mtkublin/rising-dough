"""Category colours on every Plan tab, as on the ledger (T-UR105, ADR-0107 section 5).

A preset hue prints ``data-color="<preset>"`` on the row chip; a hue outside the presets prints
``data-color="c-<hex>"`` plus a nonce'd ``[data-color=...]`` rule on the page. A second user's
category never shows up.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi.testclient import TestClient

from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    budgets as budgets_repo,
    categories as categories_repo,
    transactions as transactions_repo,
)
from tests.auth_support import seed_login_user
from tests.contract.test_plan_support import USER_ID
from tests.ui_map import _html, plan_analytics, plan_budget, plan_year

pytest_plugins = ("tests.contract.test_plan_support",)

_RULE = '[data-color="c-123456"]{--cat:#123456;--cat-edge:'


def _chip(root: _html.Source, row: object) -> dict[str, str]:
    tag = _html.resolve_one(root, row)  # type: ignore[arg-type]  # Locator, typed loosely by the helper
    chip = tag.find(class_="rd-chip")
    assert chip is not None
    return {"text": chip.get_text(strip=True), "color": str(chip.get("data-color", ""))}


def _rules(page: str) -> str:
    return "".join(
        "".join(style.get_text().split()) for style in _html._soup(page).find_all("style")
    )


def _seed(db: sqlite3.Connection, account_id: int) -> None:
    seed_login_user(db, user_id=2, email="other@example.com")
    mine = {"Groceries": "#ff9f43", "Odd": "#123456"}
    for name, color in mine.items():
        cat = categories_repo.create(
            db, USER_ID, NewCategory(name=name, direction=Direction.EXPENSE, color=color)
        )
        budgets_repo.set_default(db, USER_ID, NewBudgetDefault(category_id=cat.id, amount=50_000))
        transactions_repo.create(
            db,
            USER_ID,
            NewTransaction(
                operation_date=date(2026, 10, 5),
                category_id=cat.id,
                account_id=account_id,
                amount=12_300,
                description=name,
            ),
        )
    other = categories_repo.create(
        db, 2, NewCategory(name="Hidden", direction=Direction.EXPENSE, color="#abcdef")
    )
    budgets_repo.set_default(db, 2, NewBudgetDefault(category_id=other.id, amount=50_000))
    db.commit()


def test_budget_tab_chips_carry_preset_and_custom_colour(
    client: TestClient, db: sqlite3.Connection, account_id: int
) -> None:
    _seed(db, account_id)
    page = client.get("/plan?tab=budget&year=2026&month=10").text

    assert _chip(page, plan_budget.row("Groceries")) == {"text": "Groceries", "color": "orange"}
    assert _chip(page, plan_budget.row("Odd"))["color"] == "c-123456"
    assert _rules(page).startswith(_RULE)
    assert "Hidden" not in page
    assert "abcdef" not in page


def test_year_tab_chips_carry_preset_and_custom_colour(
    client: TestClient, db: sqlite3.Connection, account_id: int
) -> None:
    _seed(db, account_id)
    page = client.get("/plan?tab=year&year=2026").text

    assert _chip(page, plan_year.row("Groceries")) == {"text": "Groceries", "color": "orange"}
    assert _chip(page, plan_year.row("Odd"))["color"] == "c-123456"
    assert _rules(page).startswith(_RULE)
    assert "Hidden" not in page
    assert "abcdef" not in page


def test_analytics_tab_chips_carry_preset_and_custom_colour(
    client: TestClient, db: sqlite3.Connection, account_id: int
) -> None:
    _seed(db, account_id)
    page = client.get("/plan?tab=analytics&year=2026&month=10").text

    assert _chip(page, plan_analytics.spend_row("Groceries"))["color"] == "orange"
    assert _chip(page, plan_analytics.spend_row("Odd"))["color"] == "c-123456"
    assert _rules(page).startswith(_RULE)
    assert "Hidden" not in page
