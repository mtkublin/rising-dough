"""The guide card follows the user to the next step's page; pause leaves a pill (#777, #761)."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true"}
PILL = role("button", re.compile(r"^Resume the guide, guide"))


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
    _start_at(client, db, "accounts_tour")
    other = _second_user(db)
    resp = client.post("/guide/next", headers=_hx_from("/accounts"))
    assert resp.status_code == 200
    assert resp.headers["HX-Location"] == "/settings?tab=categories"
    assert resp.text == ""
    state = _state(db)
    assert state is not None and state["current_step"] == "categories"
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
    assert pill.get_text(strip=True) == "guide \N{MIDDLE DOT} 3/15"
    state = _state(db)
    assert state is not None and state["status"] == "paused"
    assert state["current_step"] == "categories"
    # resume from another page: the card follows the user to the step's page
    resp = client.post("/guide/resume", headers=_hx_from("/today"))
    assert resp.headers["HX-Location"] == "/settings?tab=categories"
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
