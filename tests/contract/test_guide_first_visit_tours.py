"""Contract tests for the first-visit page tours (#784, ADR-0192, spec guide-tours).

A page tour opens by itself once per page per user while `page tours on first visit` is on; the
state is `guide_tours_seen`. Never while the welcome is pending or a step card owns the page.
Bodies are read through locators; state through the DB (rows, audit, a second user's rows).
"""

from __future__ import annotations

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.services import guide as guide_svc
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html
from tests.ui_map.locator import by_id, by_testid, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

CARD = by_id("guide-card")
SEEN_ROW = by_testid("guide-tours-seen")
RESET_DONE = by_testid("guide-tours-reset-done")
TOURS_OFF = role("radio", "off", exact=True).inside(by_id("guide-tours-auto"))
PREFS = "/settings?tab=prefs"


@pytest.fixture(autouse=True)
def _tours_on(client: TestClient, db: sqlite3.Connection) -> None:
    """The suite's users have tours off (tests/auth_support); these tests turn them on."""
    db.execute("UPDATE user_preferences SET value = 'true' WHERE key = 'guide_tours_auto'")
    db.commit()


def _get(client: TestClient, path: str) -> str:
    """A full-page load; like htmx, post the card's `load` write (`hx-post`) once it shows."""
    body = client.get(path).text
    if _html.exists(body, CARD):
        post = _html.resolve_one(body, CARD).get("hx-post")
        if post:
            assert client.post(str(post), headers=HX).status_code == 204
    return body


def _seen(db: sqlite3.Connection, user_id: int = 1) -> list[str]:
    rows = db.execute(
        "SELECT tour_id FROM guide_tours_seen WHERE user_id = ? ORDER BY id", (user_id,)
    ).fetchall()
    return [r[0] for r in rows]


def _audit(db: sqlite3.Connection, operation: str) -> int:
    row = db.execute(
        "SELECT COUNT(*) FROM audit_log WHERE entity_type = 'guide_tour_seen' AND operation = ?",
        (operation,),
    ).fetchone()
    return int(row[0])


def _tour_open(body: str) -> bool:
    """Whether the page carries a tour that opened itself (its top line says `first visit`)."""
    return _html.exists(body, CARD) and "\u00b7 first visit" in _html.all_text(body, CARD)


def _ready(db: sqlite3.Connection) -> None:
    """Give user 1 the data the tours point at: an account and one saved budget."""
    db.execute("INSERT INTO accounts(user_id, name, currency) VALUES (1, 'Main', 'PLN')")
    category = db.execute(
        "SELECT id FROM categories WHERE user_id = 1 AND direction = 'expense'"
        " AND deleted_at IS NULL"
        " AND is_system = 0 LIMIT 1"
    ).fetchone()
    if category is None:
        db.execute("INSERT INTO categories(user_id, name, direction) VALUES (1, 'Food', 'expense')")
        category = db.execute("SELECT id FROM categories WHERE name = 'Food'").fetchone()
    db.execute(
        "INSERT INTO budget_defaults(user_id, category_id, amount) VALUES (1, ?, 1000)",
        (category[0],),
    )
    db.commit()


def _second_user(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.execute("INSERT INTO guide_tours_seen (user_id, tour_id) VALUES (2, '/accounts')")
    db.commit()


@covers("GET /accounts")
def test_the_first_visit_opens_the_tour_and_the_second_does_not(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    first = _get(client, "/accounts")
    assert _tour_open(first)
    assert "tour · accounts · first visit" in _html.all_text(first, CARD)
    assert _seen(db) == ["/accounts"]
    assert _audit(db, "create") == 1
    assert not _tour_open(_get(client, "/accounts"))
    assert _seen(db) == ["/accounts"]
    assert _audit(db, "create") == 1


@covers("GET /plan")
def test_each_page_and_tab_has_its_own_first_visit(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    assert _tour_open(_get(client, "/plan?tab=year"))
    assert _tour_open(_get(client, "/settings?tab=fx"))
    assert not _tour_open(_get(client, "/plan?tab=year"))
    assert _seen(db) == ["/plan?tab=year", "/settings?tab=fx"]


@covers("GET /plan", "POST /guide/tours/auto")
def test_the_switch_off_opens_nothing_and_marks_nothing(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    resp = client.post("/guide/tours/auto", data={"tours": "off"}, headers=HX)
    assert resp.status_code == 204
    assert not _tour_open(_get(client, "/plan?tab=year"))
    assert _seen(db) == []
    pref = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = 1 AND key = 'guide_tours_auto'"
    ).fetchone()
    assert pref[0] == "false"
    page = _get(client, PREFS)
    assert _html.resolve_one(page, TOURS_OFF).has_attr("checked")
    client.post("/guide/tours/auto", data={"tours": "on"}, headers=HX)
    assert _tour_open(_get(client, "/plan?tab=year"))


@covers("POST /guide/tours/off")
def test_the_card_link_turns_the_switch_off_and_closes_the_card(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    assert _tour_open(_get(client, "/accounts"))
    resp = client.post("/guide/tours/off", headers=HX)
    assert resp.status_code == 200
    assert resp.text == ""
    assert not _tour_open(_get(client, "/plan?tab=year"))
    assert _seen(db) == ["/accounts"]


@covers("POST /guide/tours/reset", "GET /settings")
def test_reset_deletes_only_the_callers_rows_audits_and_reopens(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    _second_user(db)
    _get(client, "/accounts")
    _get(client, "/plan?tab=year")
    assert _seen(db) == ["/accounts", "/plan?tab=year"]
    assert "tours seen · 2 of" in _html.all_text(_get(client, PREFS), SEEN_ROW)
    resp = client.post("/guide/tours/reset", headers=HX)
    assert resp.status_code == 200
    assert "tours seen · 0 of" in _html.all_text(resp.text, SEEN_ROW)
    assert _html.all_text(resp.text, RESET_DONE) == (
        "Tours reset. Each one opens again on your next visit."
    )
    assert _seen(db) == []
    assert _seen(db, 2) == ["/accounts"]  # a second user keeps theirs
    assert _audit(db, "delete") == 3
    assert _tour_open(_get(client, "/accounts"))


@covers("GET /today")
def test_a_pending_welcome_blocks_the_tour_until_it_is_answered(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("DELETE FROM guide_state WHERE user_id = 1")
    db.commit()
    assert not _tour_open(_get(client, "/today"))
    assert _seen(db) == []
    client.post("/guide/welcome", data={"choice": "later"}, headers=HX)
    assert _tour_open(_get(client, "/today"))
    assert _seen(db) == ["/today"]


@covers("GET /accounts")
def test_a_running_guide_card_owns_its_page_and_marks_the_tour_seen(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    guide_svc.start(db, 1, clock.utc_now(), scope=None, done_steps=("account",))
    body = _get(client, "/accounts")
    assert _html.exists(body, CARD)
    assert not _tour_open(body)  # the step card, not a tour
    assert _seen(db) == ["/accounts"]  # the step shows the pins of the page's tour
    assert _audit(db, "create") == 1


@covers("GET /accounts")
def test_an_empty_page_opens_no_tour_until_it_has_data(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _second_user(db)  # a second user's seen `/accounts` row must not matter
    assert not _tour_open(_get(client, "/accounts"))
    assert _seen(db) == []
    assert _audit(db, "create") == 0
    db.execute("INSERT INTO accounts(user_id, name, currency) VALUES (1, 'Main', 'PLN')")
    db.commit()
    assert _tour_open(_get(client, "/accounts"))
    assert _seen(db) == ["/accounts"]
    assert _seen(db, 2) == ["/accounts"]
    assert not _tour_open(_get(client, "/accounts"))


@covers("GET /accounts", "POST /guide/tours/off")
def test_the_off_link_sits_beside_got_it_and_the_off_action_flashes(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    body = _get(client, "/accounts")
    nav = _html.resolve_one(body, by_id("guide-card")).select_one(".rd-guide-card__nav")
    assert nav is not None
    off = nav.find("button", string="don\u2019t open tours by themselves")
    assert off is not None
    assert "rd-btn--link" in off["class"]
    assert [a.get_text(strip=True) for a in nav.find_all("a")] == ["got it"]
    resp = client.post("/guide/tours/off", headers=HX)
    assert json.loads(resp.headers["HX-Trigger"])["toast"]["message"] == (
        "Tours won\u2019t open by themselves. Turn them back on in Settings \u203a Guide."
    )


@covers("GET /settings")
def test_the_switch_label_and_note_share_one_column_in_order(client: TestClient) -> None:
    page = _get(client, PREFS)
    label = _html.resolve_one(page, by_id("guide-tours-label"))
    column = label.parent
    assert column is not None
    assert [c.get_text(strip=True) for c in column.find_all(["span", "p"], recursive=False)] == [
        "page tours on first visit",
        "Each page explains itself the first time you open it.",
    ]
    assert column.find_all("p", recursive=False)[0].get("class") == ["rd-caption"]


@covers("GET /accounts", "POST /guide/tours/seen")
def test_a_get_writes_nothing_and_the_load_post_writes_one_seen_and_audit_row(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _ready(db)
    body = client.get("/accounts").text
    assert _tour_open(body)
    assert _seen(db) == []
    assert _audit(db, "create") == 0
    post = str(_html.resolve_one(body, CARD).get("hx-post"))
    assert post == "/guide/tours/seen?page=/accounts"
    assert client.post(post, headers=HX).status_code == 204
    assert _seen(db) == ["/accounts"]
    assert _audit(db, "create") == 1
    assert not _tour_open(client.get("/accounts").text)
    assert client.post("/guide/tours/seen?page=%2Fnope", headers=HX).status_code == 404
