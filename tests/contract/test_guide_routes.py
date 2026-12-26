"""Contract tests for the guide routes (#336, ADR-0106 section 1, ADR-0192)."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true"}
CARD = by_id("guide-card")


def _state(db: sqlite3.Connection, user_id: int = 1) -> dict[str, Any] | None:
    row = db.execute("SELECT * FROM guide_state WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def _steps(db: sqlite3.Connection, user_id: int = 1) -> dict[str, str]:
    rows = db.execute(
        "SELECT step, status FROM guide_steps WHERE user_id = ? ORDER BY step", (user_id,)
    ).fetchall()
    return {r["step"]: r["status"] for r in rows}


def _audits(db: sqlite3.Connection, entity: str = "guide_state") -> int:
    return int(
        db.execute("SELECT COUNT(*) FROM audit_log WHERE entity_type = ?", (entity,)).fetchone()[0]
    )


def _other_user(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (2, 'in_progress', 'account', 'all', 1)"
    )
    db.commit()


def _other_snapshot(db: sqlite3.Connection) -> tuple[Any, ...]:
    return (_state(db, 2), _steps(db, 2))


def _start(client: TestClient) -> None:
    assert (
        client.post("/guide/start", data={"scope": "all"}, follow_redirects=False).status_code
        == 303
    )


@covers("POST /guide/start")
def test_start_writes_state_and_audit_and_redirects_to_the_first_step(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _other_user(db)
    before = _other_snapshot(db)
    resp = client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    assert resp.status_code == 303
    # v2 step 1 is the account; the forward-move answer (HX-Location) is #777's
    assert resp.headers["location"] == "/accounts"
    state = _state(db)
    assert state is not None
    assert (state["status"], state["current_step"], state["scope"]) == (
        "in_progress",
        "account",
        "all",
    )
    assert _audits(db) == 1
    assert _other_snapshot(db) == before


@covers("POST /guide/start")
def test_start_htmx_answers_the_card_and_guide_changed(client: TestClient) -> None:
    # chapter 3 opens on the ledger: started from there the card swaps in place
    here = {**HX, "HX-Current-URL": "https://testserver/ledger"}
    resp = client.post("/guide/start", data={"scope": "3"}, headers=here)
    assert resp.status_code == 200
    assert json.loads(resp.headers["HX-Trigger"]) == {"guide-changed": True}
    assert _html.exists(resp.text, CARD)


@covers("POST /guide/start")
def test_start_from_another_page_follows_the_user_to_the_steps_page(client: TestClient) -> None:
    resp = client.post("/guide/start", data={"scope": "3"}, headers=HX)
    assert resp.status_code == 200
    assert resp.headers["HX-Location"] == "/ledger"


@covers("POST /guide/start")
def test_start_rejects_unknown_scope(client: TestClient, db: sqlite3.Connection) -> None:
    assert client.post("/guide/start", data={"scope": "9"}).status_code == 422
    state = _state(db)
    assert state is None or state["status"] == "not_started"


@covers("POST /guide/next", "POST /guide/back", "POST /guide/skip")
def test_next_back_skip_move_the_step_and_audit(client: TestClient, db: sqlite3.Connection) -> None:
    _start(client)
    _other_user(db)
    before = _other_snapshot(db)
    audits = _audits(db)
    resp = client.post("/guide/next", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/accounts"
    state = _state(db)
    assert state is not None and state["current_step"] == "accounts_tour"
    assert _steps(db)["account"] == "done"
    assert _audits(db) > audits
    resp = client.post(
        "/guide/back", headers={**HX, "HX-Current-URL": "https://testserver/accounts"}
    )
    assert resp.status_code == 200
    assert json.loads(resp.headers["HX-Trigger"]) == {"guide-changed": True}
    state = _state(db)
    assert state is not None and state["current_step"] == "account"
    resp = client.post("/guide/skip", follow_redirects=False)
    assert resp.status_code == 303
    state = _state(db)
    assert state is not None and state["current_step"] == "accounts_tour"
    assert _steps(db)["account"] == "done"  # a done step stays done when skipped over
    assert _other_snapshot(db) == before


@covers("POST /guide/pause", "POST /guide/resume")
def test_pause_then_resume(client: TestClient, db: sqlite3.Connection) -> None:
    _start(client)
    assert client.post("/guide/pause", follow_redirects=False).status_code == 303
    state = _state(db)
    assert state is not None and state["status"] == "paused"
    assert client.get("/guide/card").status_code == 204
    resp = client.post("/guide/resume", headers=HX)
    assert resp.status_code == 200
    state = _state(db)
    assert state is not None and state["status"] == "in_progress"
    assert _audits(db) == 3


@covers("POST /guide/stop")
def test_stop_dismisses_and_goes_to_today(client: TestClient, db: sqlite3.Connection) -> None:
    _start(client)
    resp = client.post("/guide/stop", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/today"
    state = _state(db)
    assert state is not None and state["status"] == "dismissed"
    assert _audits(db) == 2


@covers("POST /guide/finish")
def test_finish_stores_finished_at(client: TestClient, db: sqlite3.Connection) -> None:
    _start(client)
    resp = client.post("/guide/finish", headers=HX)
    assert resp.status_code == 200
    state = _state(db)
    assert state is not None and state["finished_at"] is not None


@covers("POST /guide/welcome")
def test_welcome_later_and_start(client: TestClient, db: sqlite3.Connection) -> None:
    resp = client.post("/guide/welcome", data={"choice": "later"}, follow_redirects=False)
    assert resp.status_code == 303
    state = _state(db)
    assert state is not None and state["welcome_seen_at"] is not None
    assert state["status"] == "not_started"
    resp = client.post("/guide/welcome", data={"choice": "start"}, follow_redirects=False)
    assert resp.headers["location"] == "/accounts"  # step 1's page (GU1.1)
    state = _state(db)
    assert state is not None and state["status"] == "in_progress"
    assert client.post("/guide/welcome", data={"choice": "maybe"}).status_code == 422


@covers("POST /guide/task")
def test_task_is_recorded_once(client: TestClient, db: sqlite3.Connection) -> None:
    data = {"step": "one_month", "task": "override"}
    assert client.post("/guide/task", data=data, follow_redirects=False).status_code == 303
    assert client.post("/guide/task", data=data, follow_redirects=False).status_code == 303
    row = db.execute(
        "SELECT tasks_json FROM guide_steps WHERE user_id = 1 AND step = 'one_month'"
    ).fetchone()
    assert json.loads(row["tasks_json"]) == ["override"]
    assert _audits(db, "guide_step") == 1
    # the removed step 1's theme tick (theme-switch.js) is a no-op until the welcome item
    removed = {"step": "make_it_yours", "task": "theme"}
    assert client.post("/guide/task", data=removed, follow_redirects=False).status_code == 303
    assert _audits(db, "guide_step") == 1


@covers("POST /guide/reoffer")
def test_reoffer_not_now_then_take(client: TestClient, db: sqlite3.Connection) -> None:
    resp = client.post("/guide/reoffer", data={"choice": "not_now"}, follow_redirects=False)
    assert resp.status_code == 303
    state = _state(db)
    assert state is not None and state["reoffer_dismissed_version"] == 2  # GUIDE_VERSION
    resp = client.post("/guide/reoffer", data={"choice": "take"}, follow_redirects=False)
    assert resp.headers["location"] == "/accounts"
    state = _state(db)
    assert state is not None and state["status"] == "in_progress"


def _income_category(db: sqlite3.Connection) -> int:
    cur = db.execute(
        "INSERT INTO categories (user_id, name, direction) VALUES (1, 'Salary', 'income')"
    )
    db.commit()
    assert cur.lastrowid is not None
    return cur.lastrowid


@covers("POST /guide/anchor")
def test_anchor_sets_the_income_anchor(client: TestClient, db: sqlite3.Connection) -> None:
    category_id = _income_category(db)
    resp = client.post("/guide/anchor", data={"category_id": str(category_id)}, headers=HX)
    assert resp.status_code == 200
    row = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = 1 AND key = 'income_anchor_category_id'"
    ).fetchone()
    assert row["value"] == str(category_id)


@covers("POST /guide/anchor-skip")
def test_anchor_skip_moves_past_the_offer(client: TestClient, db: sqlite3.Connection) -> None:
    _start(client)
    resp = client.post("/guide/anchor-skip", follow_redirects=False)
    assert resp.status_code == 303
    state = _state(db)
    assert state is not None and state["current_step"] == "accounts_tour"
    assert (
        db.execute(
            "SELECT COUNT(*) FROM user_preferences WHERE key = 'income_anchor_category_id'"
        ).fetchone()[0]
        == 0
    )


@covers("GET /guide/card")
def test_card_is_204_unless_in_progress_and_renders_when_running(
    client: TestClient, db: sqlite3.Connection
) -> None:
    assert client.get("/guide/card").status_code == 204
    _start(client)
    resp = client.get("/guide/card", headers={"HX-Current-URL": "https://testserver/today"})
    assert resp.status_code == 200
    assert _html.exists(resp.text, CARD)


@covers("POST /guide/next")
def test_post_without_csrf_token_is_403(client: TestClient, db: sqlite3.Connection) -> None:
    from fastapi.testclient import TestClient as Plain  # noqa: PLC0415  # bypass the auto-token client

    bare = Plain(client.app, base_url="https://testserver", client=("127.0.0.1", 50000))
    bare.cookies.update(client.cookies)
    assert bare.post("/guide/next", follow_redirects=False).status_code == 403
    state = _state(db)
    assert state is None or state["status"] == "not_started"


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/guide/card"), ("POST", "/guide/start"), ("POST", "/guide/anchor-skip")],
)
def test_anonymous_is_redirected_to_login(anon_client: TestClient, method: str, path: str) -> None:
    resp = anon_client.request(method, path, follow_redirects=False)
    assert resp.status_code in (302, 303)
    assert resp.headers["location"].startswith("/auth/login")
