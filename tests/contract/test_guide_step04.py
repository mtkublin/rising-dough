"""Guide step 3 on /settings?tab=categories (#345, #775, ADR-0192): ring, tick, tour slots, copy.

Version 2 ticks the step once the user has one own income and one own expense category.
"""

from __future__ import annotations

import sqlite3

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from tests.contract.conftest import covers

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true", "HX-Current-URL": "https://testserver/settings?tab=categories"}
PAGE = "/settings?tab=categories"
GROCERIES = {"name": "Groceries", "direction": "expense"}
SALARY = {"name": "Salary", "direction": "income"}
CANCELLED = "Closed without saving. Press new category when you're ready."


def _guide_on(db: sqlite3.Connection, step: str, user_id: int = 1) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (?, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET"
        " status = 'in_progress', current_step = excluded.current_step",
        (user_id, step),
    )
    db.commit()


def _steps(db: sqlite3.Connection, user_id: int) -> list[tuple[str, str, bool]]:
    rows = db.execute(
        "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE user_id = ? ORDER BY step",
        (user_id,),
    ).fetchall()
    return [(r[0], r[1], bool(r[2])) for r in rows]


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _text(html: str, selector: str) -> str:
    found = _soup(html).select_one(selector)
    assert found is not None, selector
    return " ".join(found.get_text().split())


@covers("POST /categories", "GET /guide/card")
def test_one_income_and_one_expense_category_tick_step_3_with_the_fed_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "categories")
    assert _steps(db, 1) == []

    saved = client.post("/categories", data=GROCERIES, headers=HX)
    assert saved.status_code == 200
    assert _steps(db, 1) == []  # an expense alone is not enough in version 2
    client.post("/categories", data=SALARY, headers=HX)
    assert _steps(db, 1) == [("categories", "done", True)]

    card = client.get("/guide/card", headers=HX).text
    assert _text(card, "#guide-card .rd-guide-card__body").startswith(
        "You have 1 income category and 1 expense category. The page has three groups:"
    )
    assert _text(card, '[data-testid="guide-fed"]') == "Own flavour · Levi is fed"


@covers("POST /categories")
def test_an_empty_name_keeps_the_step_open(client: TestClient, db: sqlite3.Connection) -> None:
    _guide_on(db, "categories")
    rejected = client.post("/categories", data={"name": "", "direction": "expense"}, headers=HX)
    assert rejected.status_code == 422
    assert _steps(db, 1) == []


@covers("POST /categories")
def test_a_second_users_category_ticks_nothing_for_the_first(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "categories")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.commit()
    before = _steps(db, 2)
    client.post("/categories", data=GROCERIES, headers=HX)
    client.post("/categories", data=SALARY, headers=HX)
    assert _steps(db, 2) == before == []
    assert _steps(db, 1) == [("categories", "done", True)]


@covers("GET /settings")
def test_the_do_card_rings_the_new_category_button_and_has_its_cancelled_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "categories")
    page = client.get(PAGE).text
    soup = _soup(page)
    card = soup.select_one("#guide-card")
    assert card is not None
    assert card["data-guide-ring"] == "new-category"
    targets = soup.select('[data-guide-target="new-category"]')
    assert [t.get_text(strip=True) for t in targets] == ["+ new category"]
    assert _text(page, "[data-guide-cancelled]") == CANCELLED
    assert soup.select("[data-guide-dialog-line]") == []  # the board has no dialog line


@covers("GET /settings", "GET /guide/card")
def test_the_done_tour_has_slots_for_expense_income_system_and_the_anchor(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "categories")
    client.post("/categories", data=GROCERIES, headers=HX)
    client.post("/categories", data=SALARY, headers=HX)
    page = client.get(PAGE).text
    slots = {
        el["data-guide-pin"]: el.get_text(" ", strip=True).split(" ")[0]
        for el in _soup(page).select("[data-guide-pin]:not(dialog [data-guide-pin])")
    }
    assert slots == {"1": "Expense", "2": "Income", "3": "System", "4": "INCOME"}
    card = _soup(page).select_one("#guide-card")
    assert card is not None
    assert [li.get_text(" ", strip=True)[:6] for li in card.select(".rd-guide-pins li")] == [
        "1 Expe",
        "2 Inco",
        "3 Syst",
    ]  # the anchor point is the Categories page tour's, not the step's
