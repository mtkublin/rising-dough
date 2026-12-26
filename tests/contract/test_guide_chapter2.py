"""Guide chapter 1 on /accounts (#344, #775, ADR-0192): steps 1 and 2, tour slots, copy."""

from __future__ import annotations

import sqlite3

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true", "HX-Current-URL": "https://testserver/accounts"}
CARD = by_id("guide-card")
_ACCOUNT = {"name": "mBank Checking", "currency": "PLN", "opening_balance": "4200.00"}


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


@covers("POST /accounts", "GET /guide/card")
def test_saving_the_first_account_ticks_step_2_and_the_card_says_so(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "account")
    assert _steps(db, 1) == []

    saved = client.post("/accounts", data=_ACCOUNT, headers=HX)
    assert saved.status_code == 200
    assert _steps(db, 1) == [("account", "done", True)]

    card = client.get("/guide/card", headers=HX).text
    assert _text(card, "#guide-card .rd-guide-card__body").startswith(
        "mBank Checking is in, with 4,200.00 PLN. Have savings or cash too? Add them now; "
        "later you'll move money between two accounts."
    )
    assert _text(card, '[data-testid="guide-fed"]') == "Jar on the counter · Levi is fed"


@covers("POST /accounts")
def test_an_empty_name_keeps_the_step_open_with_the_field_error(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "account")
    rejected = client.post("/accounts", data={**_ACCOUNT, "name": ""}, headers=HX)
    assert rejected.status_code == 422
    assert _html.error_lines(rejected.text)["field-name-error"] == "▲ Name is required"
    assert _steps(db, 1) == []


@covers("POST /accounts")
def test_a_second_users_account_ticks_nothing_for_the_first(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "account")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.commit()
    guide_rows_before = _steps(db, 2)
    client.post("/accounts", data=_ACCOUNT, headers=HX)
    assert _steps(db, 2) == guide_rows_before == []
    assert _steps(db, 1) == [("account", "done", True)]


@covers("GET /accounts")
def test_the_account_step_card_rings_the_button_and_has_its_own_lines(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "account")
    page = client.get("/accounts").text
    soup = _soup(page)
    card = soup.select_one("#guide-card")
    assert card is not None
    assert card["data-guide-ring"] == "new-account"
    target = soup.select_one('[data-guide-target="new-account"]')
    assert target is not None
    assert (
        target.get_text(strip=True) == "[ new account ]"
    )  # no accounts yet: the empty state's button
    assert len(soup.select('[data-guide-target="new-account"]')) == 1
    assert _text(page, "[data-guide-dialog-line]") == (
        "Type the balance your bank shows for this account today as the opening balance. "
        "Name it the way your bank does. A credit card? Set \u201ccounts as\u201d to liability."
    )
    assert _text(page, "[data-guide-cancelled]") == (
        "Closed without saving. Press new account when you're ready."
    )


@covers("GET /accounts")
def test_the_tour_step_has_the_page_slots_for_its_numbered_lines(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.post("/accounts", data=_ACCOUNT, headers=HX)
    _guide_on(db, "accounts_tour")
    page = client.get("/accounts").text
    slots = {
        el["data-guide-pin"]
        for el in _soup(page).select("[data-guide-pin]")
        if el.find_parent("dialog") is None  # the overlays' slots are the overlay tours' (#599)
    }
    assert slots == {"1", "4", "5", "6"}  # no goals: no set-aside or over slot
    assert _text(page, "#guide-card [data-guide-step]") != ""
    card = _soup(page).select_one("[data-guide-step]")
    assert card is not None
    assert card["data-guide-step"] == "accounts_tour"
