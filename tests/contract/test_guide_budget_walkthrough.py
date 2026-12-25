"""The budget walkthrough (#782): set budget from the ringed line, the three scopes, the marks."""

from __future__ import annotations

import sqlite3

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.repositories import budgets as budgets_repo, categories as categories_repo
from tests.contract.conftest import covers
from tests.contract.test_plan_support import USER_ID
from tests.ui_map import _html, plan, plan_budget, plan_year

pytest_plugins = ("tests.contract.test_plan_support",)

PERIOD = "year=2026&month=10"
BUDGET = f"/plan?tab=budget&{PERIOD}"


def _guide_on(db: sqlite3.Connection, step: str) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (1, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET status = 'in_progress',"
        " current_step = excluded.current_step",
        (step,),
    )
    db.commit()


def _spend(client: TestClient, cat: int, account: int, amount: str) -> None:
    resp = client.post(
        "/transactions",
        data={
            "operation_date": "2026-10-15",
            "category_id": str(cat),
            "account_id": str(account),
            "amount": amount,
            "description": "spend",
        },
    )
    assert resp.status_code == 200


def _checked(html: str) -> list[str]:
    return [
        str(r["value"]) for r in _html.resolve(html, plan.override_tier) if r.has_attr("checked")
    ]


@pytest.fixture
def ringed(client: TestClient, db: sqlite3.Connection, account_id: int, cat_id: int) -> int:
    """Groceries (spent 80.00, the focus line) and Zoo; the guide is on the budget step."""
    _spend(client, cat_id, account_id, "80.00")
    categories_repo.create(db, USER_ID, NewCategory(name="Zoo", direction=Direction.EXPENSE))
    _guide_on(db, "budget")
    return cat_id


@covers("GET /plan")
def test_the_ring_sits_on_the_set_budget_button_of_the_open_focus_row(
    client: TestClient, ringed: int
) -> None:
    page = client.get(BUDGET).text
    soup = BeautifulSoup(page, "html.parser")
    assert soup.select_one("details.rd-disclosure[open]") is not None
    keyed = soup.select(f'[data-guide-target="budget:{ringed}"]')
    assert [t.name for t in keyed] == ["button"]
    assert soup.select_one("summary[data-guide-target]") is None
    assert _html.exists(page, plan_budget.set_budget_button("Groceries"))


@covers("GET /plan")
def test_without_the_guide_the_list_stays_closed_and_the_summary_carries_the_key(
    client: TestClient, account_id: int, cat_id: int
) -> None:
    _spend(client, cat_id, account_id, "80.00")
    soup = BeautifulSoup(client.get(BUDGET).text, "html.parser")
    assert soup.select_one("details.rd-disclosure[open]") is None
    assert soup.select_one("button[data-guide-target]") is None
    summary = soup.select_one("summary[data-guide-target]")
    assert summary is not None
    assert summary["data-guide-target"] == f"budget:{cat_id}"


@covers("GET /budget/rules/{category_id}/overrides/new")
def test_set_budget_opens_the_dialog_on_the_default_scope(client: TestClient, ringed: int) -> None:
    page = client.get(BUDGET).text
    button = _html.resolve_one(page, plan_budget.set_budget_button("Groceries"))
    assert str(button["hx-get"]).startswith(f"/budget/rules/{ringed}/overrides/new?")
    resp = client.get(str(button["hx-get"]).replace("&amp;", "&"))
    assert resp.status_code == 200
    assert _checked(resp.text) == ["default"]


@covers("POST /budget/rules/{category_id}/overrides")
def test_saving_200_shows_spent_committed_and_left_on_the_ringed_line(
    client: TestClient, db: sqlite3.Connection, ringed: int
) -> None:
    resp = client.post(
        f"/budget/rules/{ringed}/overrides",
        data={"tier": "default", "amount": "200.00", "year": "2026", "month": "10"},
    )
    assert resp.status_code == 200
    row = budgets_repo.get_default(db, USER_ID, ringed)
    assert row is not None
    assert row.amount == 20_000
    page = client.get(BUDGET).text
    cells = _html.texts(page, plan_budget.row_cells("Groceries"))
    assert "80.00 / 200.00" in cells[2]
    assert cells[3] == "left 120.00"
    hero = _html.text_of(page, plan_budget.hero)
    assert "200.00 budgeted · 80.00 spent" in hero
    assert "0.00 committed" in hero
    assert _html.exists(page, plan_budget.edit_budget_item("Groceries"))


@covers("GET /budget/rules/{category_id}/overrides/new")
@pytest.mark.parametrize("tier", ["one-off", "recurring", "default"])
def test_edit_budget_reaches_each_scope(
    client: TestClient, db: sqlite3.Connection, ringed: int, tier: str
) -> None:
    budgets_repo.set_default(db, USER_ID, NewBudgetDefault(category_id=ringed, amount=20_000))
    db.commit()
    page = client.get(BUDGET).text
    link = _html.resolve_one(page, plan_budget.edit_budget_item("Groceries"))
    assert str(link["hx-get"]).startswith(f"/budget/rules/{ringed}/overrides/new?")
    resp = client.get(f"/budget/rules/{ringed}/overrides/new?{PERIOD}&tier={tier}")
    assert resp.status_code == 200
    assert _html.count(resp.text, plan.override_tier) == 3
    assert _checked(resp.text) == [tier]


@covers("POST /budget/rules/{category_id}/overrides")
def test_an_override_shows_its_mark_and_a_second_user_is_untouched(
    client: TestClient, db: sqlite3.Connection, ringed: int
) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.commit()
    for form in (
        {"tier": "default", "amount": "200.00", "year": "2026", "month": "10"},
        {"tier": "one-off", "amount": "150.00", "year": "2026", "month": "10"},
    ):
        assert client.post(f"/budget/rules/{ringed}/overrides", data=form).status_code == 200
    year = client.get("/plan?tab=year&year=2026").text
    october = _html.resolve_one(year, plan_year.cell("Groceries", "October"))
    assert october.get_text(strip=True) == "• 150.00"
    assert "one-off override" in str(october.get("aria-label", ""))
    november = _html.resolve_one(year, plan_year.cell("Groceries", "November"))
    assert november.get_text(strip=True) == "200.00"
    queries = (
        "SELECT COUNT(*) FROM budget_defaults WHERE user_id = ?",
        "SELECT COUNT(*) FROM budget_one_off_overrides WHERE user_id = ?",
        "SELECT COUNT(*) FROM budget_recurring_overrides WHERE user_id = ?",
    )
    for query in queries:
        assert db.execute(query, (2,)).fetchone()[0] == 0


@covers("GET /plan")
def test_step_12_puts_no_guide_key_on_set_budget_and_keeps_the_list_closed(
    client: TestClient, db: sqlite3.Connection, ringed: int
) -> None:
    _guide_on(db, "one_month")
    soup = BeautifulSoup(client.get(BUDGET).text, "html.parser")
    assert soup.select_one("details.rd-disclosure[open]") is None
    assert soup.select(f'button[data-guide-target="budget:{ringed}"]') == []
