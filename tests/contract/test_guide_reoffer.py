"""Contract tests for the Today re-offer of a changed guide (#354, UG7, ADR-0192).

State is read from the DB (`guide_state`, `guide_steps`, `audit_log`); bodies through
`tests.ui_map` locators. `GUIDE_VERSION` and the catalogue's changed-step map are patched to a
bumped guide. A second user's row is never changed.
"""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient

from budget_planner.domain import guide
from budget_planner.services import guide as guide_svc
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04e import HX
from tests.integration.web.conftest import _CSRFAwareTestClient
from tests.ui_map import _html, guide_entry as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

# v2 order (#775): the planned payment (step 9) comes before the budget (step 11)
REOFFER_TEXT = (
    "The guide has three new stops since you took it: plan a one-off payment, set a budget and "
    "save for something. About three minutes."
)


@pytest.fixture(autouse=True)
def _bumped_guide(monkeypatch: pytest.MonkeyPatch, db: sqlite3.Connection) -> None:
    monkeypatch.setattr(guide, "GUIDE_VERSION", 2)
    monkeypatch.setattr(
        guide, "STEP_CHANGED_IN", (("budget", 2), ("planned", 2), ("goal", 2), ("today", 1))
    )
    db.execute("DELETE FROM guide_state WHERE user_id = 1")
    db.commit()


def _state(db: sqlite3.Connection, user_id: int = 1) -> dict[str, Any] | None:
    row = db.execute("SELECT * FROM guide_state WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def _put(
    db: sqlite3.Connection,
    user_id: int,
    status: str,
    version: int,
    dismissed: int = 0,
    *,
    started: bool = True,
) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, scope, version, welcome_seen_at,"
        " reoffer_dismissed_version, started_at)"
        " VALUES (?, ?, 'all', ?, '2026-01-01T00:00:00Z', ?, ?)",
        (user_id, status, version, dismissed, "2026-01-02T00:00:00Z" if started else None),
    )
    db.commit()


def _second_user(db: sqlite3.Connection, status: str, version: int) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    _put(db, 2, status, version)


def _audits(db: sqlite3.Connection) -> int:
    return int(
        db.execute("SELECT COUNT(*) FROM audit_log WHERE entity_type = 'guide_state'").fetchone()[0]
    )


@covers("GET /today")
@pytest.mark.parametrize("status", ["finished", "dismissed"])
def test_notice_shows_for_an_older_version_with_the_changed_stops(
    client: TestClient, db: sqlite3.Connection, status: str
) -> None:
    _put(db, 1, status, 1)

    today = client.get("/today").text

    assert " ".join(_html.text_of(today, ui.notice_status).split()) == (
        f"{REOFFER_TEXT} not now show me what's new"
    )
    assert _html.exists(today, ui.notice_reoffer_take)
    assert _html.exists(today, ui.notice_not_now)


@covers("GET /today")
@pytest.mark.parametrize(
    ("status", "version", "dismissed"),
    [
        ("finished", 2, 0),  # current version
        ("finished", 1, 2),  # already dismissed for this version
        ("in_progress", 1, 0),
        ("paused", 1, 0),
    ],
)
def test_no_notice_when_current_dismissed_or_running(
    client: TestClient, db: sqlite3.Connection, status: str, version: int, dismissed: int
) -> None:
    _put(db, 1, status, version, dismissed)

    today = client.get("/today").text

    assert not _html.exists(today, ui.notice_reoffer_take)
    assert "new stops since you took it" not in today


@covers("GET /today")
def test_no_notice_for_someone_who_pressed_later_and_never_started(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _put(db, 1, "dismissed", 1, started=False)

    today = client.get("/today").text

    assert not _html.exists(today, ui.notice_reoffer_take)
    assert "new stops since you took it" not in today


@covers("GET /today")
def test_no_notice_when_the_bump_changed_no_step(
    client: TestClient, db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(guide, "STEP_CHANGED_IN", ())
    _put(db, 1, "finished", 1)

    today = client.get("/today").text

    assert not _html.exists(today, ui.notice_reoffer_take)
    assert "new stops since you took it" not in today


@covers("POST /guide/reoffer", "GET /today")
def test_not_now_stores_the_version_audits_and_the_notice_stays_gone(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _second_user(db, "finished", 1)
    other = _state(db, 2)
    _put(db, 1, "finished", 1)
    audits = _audits(db)

    response = client.post("/guide/reoffer", data={"choice": "not_now"}, headers=HX)

    assert response.status_code == 200
    row = _state(db)
    assert row is not None
    assert (row["status"], row["version"], row["reoffer_dismissed_version"]) == ("finished", 1, 2)
    assert _audits(db) == audits + 1
    assert _state(db, 2) == other
    assert not _html.exists(client.get("/today").text, ui.notice_reoffer_take)


@covers("POST /guide/reoffer")
def test_show_me_runs_only_the_changed_steps_with_the_rest_ticked(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _second_user(db, "finished", 1)
    other = _state(db, 2)
    _put(db, 1, "finished", 1)

    response = client.post("/guide/reoffer", data={"choice": "take"}, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/ledger?view=upcoming"  # planned, the first changed
    row = _state(db)
    assert row is not None
    assert (row["status"], row["current_step"], row["version"]) == ("in_progress", "planned", 2)
    done = {
        r["step"]
        for r in db.execute(
            "SELECT step FROM guide_steps WHERE user_id = 1 AND status = 'done'"
        ).fetchall()
    }
    assert done == set(guide.STEP_KEYS) - {"budget", "planned", "goal"}
    assert _state(db, 2) == other


@covers("POST /guide/reoffer")
def test_show_me_by_htmx_redirects_to_the_first_changed_step(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _put(db, 1, "finished", 1)

    response = client.post("/guide/reoffer", data={"choice": "take"}, headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Redirect"] == "/ledger?view=upcoming"
    row = _state(db)
    assert row is not None
    assert (row["status"], row["current_step"], row["version"]) == ("in_progress", "planned", 2)


@covers("POST /guide/reoffer", "GET /today")
def test_failing_show_me_shows_the_error_flash_and_keeps_the_notice(
    client: TestClient, db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise sqlite3.OperationalError("database is locked")

    _put(db, 1, "finished", 1)
    before = _state(db)
    monkeypatch.setattr(guide_svc, "start_changed", broken)
    failing = _CSRFAwareTestClient(client.app, raise_server_exceptions=False)
    failing.cookies.update(client.cookies)

    response = failing.post("/guide/reoffer", data={"choice": "take"}, headers=HX)

    assert response.status_code == 500
    assert "HX-Redirect" not in response.headers
    assert 'id="flash-region"' in response.text
    assert _state(db) == before
    assert _html.exists(client.get("/today").text, ui.notice_reoffer_take)
