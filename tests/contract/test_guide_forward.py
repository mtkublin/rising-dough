"""The guide card follows the user to the next step's page; pause leaves a pill (#777, #761)."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html, guide as guide_map
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true"}
PILL = role("button", re.compile(r"^Resume the guide, step "))


def _hx_from(path: str) -> dict[str, str]:
    return {**HX, "HX-Current-URL": f"https://testserver{path}"}


def _state(db: sqlite3.Connection, user_id: int = 1) -> dict[str, Any] | None:
    row = db.execute("SELECT * FROM guide_state WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def _start_at(client: TestClient, db: sqlite3.Connection, step: str) -> None:
    assert client.post("/guide/start", data={"scope": "all"}).status_code in (200, 303)
    db.execute("UPDATE guide_state SET current_step = ? WHERE user_id = 1", (step,))
    db.commit()


def _second_user(db: sqlite3.Connection) -> dict[str, Any] | None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (2, 'in_progress', 'account', 'all', 1)"
    )
    db.commit()
    return _state(db, 2)


@covers("POST /guide/next")
def test_next_to_another_page_answers_hx_location(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "rules")
    other = _second_user(db)
    resp = client.post("/guide/next", headers=_hx_from("/plan/rules"))
    assert resp.status_code == 200
    assert resp.headers["HX-Location"] == "/plan?tab=budget"
    assert resp.text == ""
    state = _state(db)
    assert state is not None and state["current_step"] == "budget"
    assert _state(db, 2) == other


@covers("POST /guide/next", "POST /guide/resume")
def test_next_at_a_chapters_end_shows_the_chapter_done_card_and_continue_navigates(
    client: TestClient, db: sqlite3.Connection
) -> None:
    assert client.post("/guide/start", data={"scope": "1"}).status_code in (200, 303)
    db.execute("UPDATE guide_state SET current_step = 'accounts_tour' WHERE user_id = 1")
    db.commit()
    other = _second_user(db)
    resp = client.post("/guide/next", headers=_hx_from("/accounts"))
    assert "HX-Location" not in resp.headers
    assert _html.resolve_one(resp.text, guide_map.card).get("data-guide-step") == "categories"
    assert _html.exists(resp.text, guide_map.card_action("continue: Categories"))
    assert _html.resolve_one(resp.text, by_id("guide-card")).get("data-variant") == "chapter_done"
    resp = client.post("/guide/resume", headers=_hx_from("/accounts"))
    assert json.loads(resp.headers["HX-Location"]) == {
        "path": "/settings?tab=categories",
        "headers": {"X-Guide-Focus": "1"},
    }
    assert _state(db, 2) == other


@covers("POST /guide/next")
def test_next_on_the_same_page_swaps_the_card_in_place(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "account")
    resp = client.post("/guide/next", headers=_hx_from("/accounts"))
    assert resp.status_code == 200
    assert "HX-Location" not in resp.headers
    assert json.loads(resp.headers["HX-Trigger"]) == {"guide-changed": True}
    assert _html.exists(resp.text, by_id("guide-card"))
    state = _state(db)
    assert state is not None and state["current_step"] == "accounts_tour"


@covers("POST /guide/next")
def test_next_without_htmx_redirects_to_the_next_page(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "accounts_tour")
    resp = client.post("/guide/next", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/settings?tab=categories"


@covers("POST /guide/pause", "POST /guide/resume")
def test_pause_answers_a_resume_pill_and_resume_navigates(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "categories")
    other = _second_user(db)
    resp = client.post("/guide/pause", headers=_hx_from("/settings?tab=categories"))
    assert resp.status_code == 200
    pill = _html.resolve_one(resp.text, PILL)
    assert pill.get("aria-label") == "Resume the guide, step 3 of 15"
    assert (
        _text(resp.text, guide_map.pill_text)
        == "guide \N{MIDDLE DOT} 3 of 15 \N{MIDDLE DOT} resume"
    )
    badge = pill.select_one(".rd-guide-pin")
    assert badge is not None and badge.get_text() == "3"  # the step badge
    assert pill.has_attr("autofocus")  # the pause answer: htmx focuses it after the swap
    plain = _html.resolve_one(client.get("/today").text, PILL)
    assert not plain.has_attr("autofocus")  # a plain page load never takes focus
    state = _state(db)
    assert state is not None and state["status"] == "paused"
    assert state["current_step"] == "categories"
    # resume from another page: the card follows the user to the step's page
    resp = client.post("/guide/resume", headers=_hx_from("/today"))
    assert json.loads(resp.headers["HX-Location"]) == {
        "path": "/settings?tab=categories",
        "headers": {"X-Guide-Focus": "1"},
    }
    state = _state(db)
    assert state is not None and state["status"] == "in_progress"
    assert state["current_step"] == "categories"
    assert _state(db, 2) == other


@covers("POST /guide/pause")
def test_paused_run_shows_exactly_one_pill_on_every_page(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "categories")
    client.post("/guide/pause", headers=_hx_from("/settings?tab=categories"))
    for path in ("/today", "/ledger", "/accounts", "/settings"):
        page = client.get(path)
        assert page.status_code == 200, path
        assert _html.count(page.text, PILL) == 1, path


def test_pill_is_absent_when_the_run_is_not_paused(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "categories")
    assert _html.count(client.get("/ledger").text, PILL) == 0


def _text(source: str, loc: Any) -> str:
    return str(_html.resolve_one(source, loc).get_text(strip=True))


def _seed_categories(client: TestClient) -> None:
    for name, direction in (("Salary", "income"), ("Groceries", "expense")):
        assert client.post("/categories", data={"name": name, "direction": direction}).is_success


@covers("GET /settings")
def test_the_card_on_its_steps_page_says_now_on_that_page(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "categories")
    page = client.get("/settings?tab=categories").text
    assert _text(page, guide_map.where) == "now on Categories"
    assert _html.count(page, guide_map.card_link("continue: Categories")) == 0


@covers("GET /ledger")
def test_the_card_away_from_its_page_offers_continue_never_take_me_back(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "categories")
    page = client.get("/ledger").text
    link = _html.resolve_one(page, guide_map.card_link("continue: Categories"))
    assert link.get("href") == "/settings?tab=categories"
    assert _html.count(page, guide_map.where) == 0
    assert "take me back" not in page
    assert (
        _html.resolve_one(page, guide_map.card)
        .get_text(" ", strip=True)
        .count("You're on Ledger. This step is on Settings \u203a categories.")
        == 1
    )


@covers("GET /ledger")
def test_step_6_without_an_income_category_is_the_prerequisite_card(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "pay")
    other = _second_user(db)
    page = client.get("/ledger?view=upcoming").text
    card = _html.resolve_one(page, guide_map.card)
    assert card.get("data-guide-step") == "pay"
    assert "Your pay needs an income category. Add one first." in card.get_text()
    link = _html.resolve_one(page, guide_map.card_link("add an income category"))
    assert link.get("href") == "/settings?tab=categories"
    assert _state(db, 2) == other
    _seed_categories(client)
    page = client.get("/ledger?view=upcoming").text
    assert _html.count(page, guide_map.card_link("add an income category")) == 0
    assert _text(page, guide_map.where) == "now on Upcoming"


@covers("POST /guide/start")
def test_start_follows_the_same_navigate_rule(client: TestClient, db: sqlite3.Connection) -> None:
    resp = client.post("/guide/start", data={"scope": "all"}, headers=_hx_from("/today"))
    assert resp.headers["HX-Location"] == "/accounts"
    resp = client.post("/guide/start", data={"scope": "all"}, headers=_hx_from("/accounts"))
    assert "HX-Location" not in resp.headers
    assert _html.exists(resp.text, by_id("guide-card"))


@covers("POST /guide/anchor")
def test_anchor_post_sets_the_preference_and_moves_on_like_anchor_skip(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed_categories(client)
    _start_at(client, db, "anchor")
    other = _second_user(db)
    salary = db.execute("SELECT id FROM categories WHERE name = 'Salary'").fetchone()[0]
    resp = client.post(
        "/guide/anchor",
        data={"category_id": str(salary)},
        headers=_hx_from("/accounts"),
    )
    assert resp.headers["HX-Location"] == "/ledger?view=upcoming"
    state = _state(db)
    assert state is not None and state["current_step"] == "bill"
    pref = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = 1 AND key = 'income_anchor_category_id'"
    ).fetchone()
    assert pref is not None and pref[0] == str(salary)
    assert _state(db, 2) == other


@covers("GET /ledger")
def test_the_card_comes_before_the_header_nav_and_add_your_pay_opens_new_entry(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "anchor")  # no pay rule yet: the prerequisite card
    page = client.get("/ledger?view=upcoming").text
    assert page.index('id="guide-card"') < page.index('aria-label="Main"')
    add = BeautifulSoup(page, "html.parser").select_one("#guide-card a[hx-get]")
    assert add is not None
    assert (add.get_text(strip=True), add["hx-get"], add["hx-target"]) == (
        "add your pay",
        "/add?when=repeats",
        "#modal-root",
    )


@covers("GET /accounts")
def test_add_an_account_opens_the_new_account_dialog(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "transfer")
    soup = BeautifulSoup(client.get("/ledger").text, "html.parser")
    link = soup.select_one("#guide-card a[hx-get]")
    assert link is not None
    assert (link.get_text(strip=True), link["hx-get"], link["href"]) == (
        "add an account",
        "/accounts/new",
        "/accounts",
    )


@covers("GET /settings")
def test_forward_actions_are_the_filled_primary_button(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "pay")
    add = _html.resolve_one(
        client.get("/ledger?view=upcoming").text, guide_map.card_link("add an income category")
    )
    assert "rd-btn--primary" in add["class"]
    _start_at(client, db, "accounts_tour")
    page = client.get("/accounts").text
    assert "rd-btn--primary" in _html.resolve_one(page, guide_map.next_action())["class"]
    _start_at(client, db, "categories")
    away = client.get("/ledger").text
    cont = _html.resolve_one(away, guide_map.card_link("continue: Categories"))
    assert "rd-btn--primary" in cont["class"]


@covers("GET /settings")
def test_arriving_on_a_done_step_says_now_on_that_page(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed_categories(client)
    _start_at(client, db, "categories")
    page = client.get("/settings?tab=categories").text
    assert _html.resolve_one(page, guide_map.card).get("data-guide-step") == "categories"
    assert _text(page, guide_map.where) == "now on Categories"
    assert _html.count(client.get("/ledger").text, guide_map.where) == 0


@covers("GET /ledger")
def test_off_path_body_names_the_steps_long_page(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "categories")
    away = client.get("/ledger").text
    text = _html.resolve_one(away, guide_map.card).get_text(" ", strip=True)
    assert "You're on Ledger. This step is on Settings \u203a categories." in text


@covers("GET /ledger")
def test_step_7_draws_the_window_box_with_the_next_period(
    client: TestClient, db: sqlite3.Connection
) -> None:
    assert client.post(
        "/accounts", data={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"}
    ).is_success
    _seed_categories(client)
    account = db.execute("SELECT id FROM accounts WHERE name = 'Checking'").fetchone()[0]
    salary = db.execute("SELECT id FROM categories WHERE name = 'Salary'").fetchone()[0]
    rule = {
        "cadence": "monthly",
        "start_date": "2026-12-01",
        "category_id": salary,
        "account_id": account,
        "default_amount": "8500.00",
        "default_description": "Salary",
    }
    assert client.post("/recurring", data=rule).status_code == 200
    _start_at(client, db, "anchor")
    page = client.get("/ledger?view=upcoming").text
    day = r"\d{1,2} [a-z]{3}"
    rows = [
        t.get_text(" ", strip=True)
        for t in _html.resolve_one(page, guide_map.window).find_all("span")
    ]
    assert re.fullmatch(rf"On payday: {day} \u2013 {day}, then {day} \u2013 {day}", rows[0])
    assert re.fullmatch(rf"Calendar months: {day} \u2013 {day}", rows[1])
    card = _html.resolve_one(page, guide_map.card)
    disclosure = card.select_one(".rd-disclosure")
    assert disclosure is not None and "Calendar months" not in disclosure.get_text()
    assert card.select_one(".rd-guide-window__muted") is not None  # muted, never the caption class


@covers("GET /settings")
def test_a_page_load_after_a_resume_asks_for_the_resumed_card_with_focus(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start_at(client, db, "categories")
    page = client.get("/settings?tab=categories", headers={"X-Guide-Focus": "1"}).text
    title = _html.resolve_one(page, role("heading", "Make your own categories"))
    assert title.has_attr("autofocus")
    plain = client.get("/settings?tab=categories").text
    assert not _html.resolve_one(plain, role("heading", "Make your own categories")).has_attr(
        "autofocus"
    )
