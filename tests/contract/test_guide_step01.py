"""Contract tests for guide step 1, make it yours (#343, ADR-0192)."""

from __future__ import annotations

import json
import sqlite3

from fastapi.testclient import TestClient

from budget_planner.web import guide_copy as copy
from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

PREFS = "/settings?tab=prefs"
HX_PREFS = {"HX-Request": "true", "HX-Current-URL": "http://testserver/settings?tab=prefs"}
CARD = by_id("guide-card")
STARTER = "/settings/preferences/starter"
OPTIONAL_HINT = copy.STEP1_PASSKEY_HINT  # the board line, asserted in the card text below


def _start(client: TestClient) -> None:
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)


def _tasks(db: sqlite3.Connection, user_id: int = 1) -> list[str] | None:
    row = db.execute(
        "SELECT tasks_json FROM guide_steps WHERE user_id = ? AND step = 'make_it_yours'",
        (user_id,),
    ).fetchone()
    return json.loads(row["tasks_json"]) if row is not None and row["tasks_json"] else None


def _card_text(client: TestClient) -> str:
    return _html.all_text(client.get(PREFS).text, CARD)


@covers("GET /settings")
def test_card_lists_the_tasks_the_hint_and_rings_the_theme_control(client: TestClient) -> None:
    _start(client)
    page = client.get(PREFS).text
    text = _html.all_text(page, CARD)
    assert "1/12 · make it yours" in text
    assert "○ pick a theme · system now" in text
    assert "○ name Levi · optional" in text
    assert OPTIONAL_HINT in text
    assert "keep these" in text
    assert 'data-guide-ring="theme"' in page
    assert 'data-guide-target="theme"' in page


@covers("POST /guide/task", "GET /settings")
def test_theme_pick_ticks_the_task_and_writes_no_theme_preference(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start(client)
    prefs_before = db.execute("SELECT key, value FROM user_preferences ORDER BY key").fetchall()
    resp = client.post(
        "/guide/task", data={"step": "make_it_yours", "task": "theme"}, headers=HX_PREFS
    )
    assert resp.status_code == 200
    assert "✓ pick a theme" in _html.all_text(resp.text, CARD)
    assert _tasks(db) == ["theme"]
    assert "✓ pick a theme" in _card_text(client)
    assert db.execute("SELECT key, value FROM user_preferences ORDER BY key").fetchall() == (
        prefs_before
    )


@covers("POST /settings/preferences/starter", "GET /settings")
def test_saving_a_name_writes_it_and_ticks_the_name_task(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start(client)
    resp = client.post(
        STARTER, data={"show_starter": "on", "starter_name": "Bułka"}, headers=HX_PREFS
    )
    assert resp.status_code == 200
    row = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = 1 AND key = 'starter_name'"
    ).fetchone()
    assert row["value"] == "Bułka"
    text = _card_text(client)
    assert "✓ name Bułka · Bułka" in text
    assert "○ pick a theme · system now" in text


@covers("POST /guide/next")
def test_keep_these_marks_the_step_done_and_moves_to_account(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start(client)
    client.post("/guide/next", headers=HX_PREFS)
    state = db.execute("SELECT current_step FROM guide_state WHERE user_id = 1").fetchone()
    step = db.execute(
        "SELECT status FROM guide_steps WHERE user_id = 1 AND step = 'make_it_yours'"
    ).fetchone()
    assert state["current_step"] == "account"
    assert step["status"] == "done"


@covers("GET /settings")
def test_done_card_text_and_no_ring(client: TestClient, db: sqlite3.Connection) -> None:
    _start(client)
    db.execute(
        "INSERT OR REPLACE INTO guide_steps (user_id, step, status) "
        "VALUES (1, 'make_it_yours', 'done')"
    )
    db.commit()
    page = client.get(PREFS).text
    assert "Done. You can change any of it later in Settings." in _html.all_text(page, CARD)
    assert 'data-guide-ring=""' in page


@covers("GET /settings", "POST /settings/preferences/starter")
def test_levi_hidden_drops_the_name_task_and_the_dough_words(client: TestClient) -> None:
    _start(client)
    client.post(STARTER, data={"starter_name": "Levi"}, headers=HX_PREFS)  # box unchecked: hidden
    text = _card_text(client)
    assert "name Levi" not in text
    assert "pick a theme" not in text  # a single task is not a list
    assert (
        "Pick how it looks; the page changes as you choose. "
        "Levi stays hidden; you can bring him back below." in text
    )
    assert OPTIONAL_HINT not in text


@covers("GET /settings")
def test_a_second_users_ticks_are_not_shown_to_the_first(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.execute(
        "INSERT INTO guide_steps (user_id, step, status, tasks_json) "
        "VALUES (2, 'make_it_yours', 'todo', '[\"theme\"]')"
    )
    db.commit()
    _start(client)
    assert "○ pick a theme" in _card_text(client)
    assert _tasks(db, 1) is None
