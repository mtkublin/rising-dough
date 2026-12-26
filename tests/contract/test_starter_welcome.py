"""Welcome dialog routes: first Today, say hi, hide it, failed save, isolation (T-GS17b, S1.6).

Bodies are read only through ``tests.ui_map`` locators; the stored marker (preference
``starter_welcomed``), ``starter_state.welcomed_at`` and the ``show_starter`` preference pin the
writes. A second user's rows are never changed.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.repositories import preferences as preferences_repo, starter as starter_repo
from budget_planner.services import guide as guide_svc
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html, guide_entry as guide_ui, starter as ui
from tests.ui_map.locator import role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

LAUNCH = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
LOADER = ui.welcome_loader
ERROR = role("alert")


def _marker(db: sqlite3.Connection, user_id: int = 1) -> str | None:
    row = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = ? AND key = 'starter_welcomed'",
        (user_id,),
    ).fetchone()
    return None if row is None else row[0]


def _show(db: sqlite3.Connection, user_id: int = 1) -> str | None:
    row = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = ? AND key = 'show_starter'", (user_id,)
    ).fetchone()
    return None if row is None else row[0]


def _welcomed_at(db: sqlite3.Connection) -> str:
    return str(db.execute("SELECT welcomed_at FROM starter_state WHERE user_id = 1").fetchone()[0])


@pytest.fixture(autouse=True)
def _new_user(db: sqlite3.Connection) -> None:
    """The fixture user predates the guide migration (welcome seen): make it new (#781)."""
    db.execute("DELETE FROM guide_state WHERE user_id = 1")
    db.commit()


@pytest.fixture
def launched(db: sqlite3.Connection) -> str:
    starter_repo.upsert_state(db, 1, launched_at=LAUNCH, welcomed_at=LAUNCH)
    db.commit()
    return _welcomed_at(db)


@covers("GET /starter/welcome")
def test_dialog_is_standalone_with_copy_deck_text(client: TestClient) -> None:
    response = client.get("/starter/welcome", headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "#modal-root"
    html = response.text
    assert _html.resolve_one(html, ui.welcome_dialog) is not None
    assert _html.resolve_one(html, ui.welcome_title).get_text(strip=True) == "Meet Levi."
    assert _html.resolve_one(html, ui.say_hi) is not None
    assert _html.resolve_one(html, ui.hide_it) is not None
    assert "A sourdough starter that feeds on good money habits." in html
    assert "Nothing's lost." in html


def test_welcome_renders_the_chosen_name(client: TestClient, db: sqlite3.Connection) -> None:
    preferences_repo.upsert(db, 1, "starter_name", "Doughy")
    db.commit()

    html = client.get("/starter/welcome", headers=HX).text

    assert _html.resolve_one(html, role("heading", "Meet Doughy.", level=2, exact=True)) is not None


@covers("POST /starter/welcome")
def test_first_today_shows_it_then_say_hi_hides_it_for_good(
    client: TestClient, db: sqlite3.Connection, launched: str
) -> None:
    first = client.get("/today").text
    assert _html.count(first, LOADER) == 0  # Today opens the one welcome instead (#781)
    assert _html.count(first, guide_ui.welcome_loader) == 1

    response = client.post("/starter/welcome", headers=HX)

    assert response.status_code == 200
    assert response.text == ""
    assert response.headers["HX-Retarget"] == "#modal-root"
    assert "HX-Refresh" not in response.headers
    assert response.headers["HX-Trigger"] == '{"starter-changed": true}'
    assert _marker(db) == "true"
    assert _welcomed_at(db) == launched
    assert _show(db) is None  # still the default: shown
    assert _html.count(client.get("/today").text, LOADER) == 0


@covers("POST /starter/welcome/hide")
def test_hide_it_sets_marker_hides_the_starter_and_refreshes(
    client: TestClient, db: sqlite3.Connection, launched: str, _migrated: Settings
) -> None:
    seed_other_user(_migrated)

    response = client.post("/starter/welcome/hide", headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Refresh"] == "true"
    assert _marker(db) == "true"
    assert _show(db) == "false"
    assert _welcomed_at(db) == launched
    assert _marker(db, OTHER_USER_ID) is None
    assert _show(db, OTHER_USER_ID) is None
    today = client.get("/today").text
    assert _html.count(today, LOADER) == 0
    assert client.get("/starter/welcome", headers=HX).status_code == 404


def test_other_users_marker_does_not_hide_it_for_me(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    preferences_repo.upsert(db, OTHER_USER_ID, "starter_welcomed", "true")
    db.commit()

    assert _html.count(client.get("/today").text, guide_ui.welcome_loader) == 1


@pytest.mark.parametrize("url", ["/starter/welcome", "/starter/welcome/hide"])
def test_failed_save_shows_a_visible_error_and_stores_nothing(
    client: TestClient, db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    def broken(*_args: object, **_kwargs: object) -> object:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(preferences_repo, "upsert", broken)

    response = client.post(url, headers=HX)

    assert response.status_code == 422
    assert _html.resolve_one(response.text, ui.welcome_dialog) is not None
    assert _html.resolve_one(response.text, ERROR).get_text(strip=True) == (
        "▲ Couldn't save that. Try again."
    )
    assert _marker(db) is None
    assert _show(db) is None


@covers("POST /starter/welcome/dismiss")
def test_dismiss_stores_the_marker_for_me_only(
    client: TestClient, db: sqlite3.Connection, launched: str, _migrated: Settings
) -> None:
    seed_other_user(_migrated)

    response = client.post("/starter/welcome/dismiss", headers=HX)

    assert response.status_code == 204
    assert _marker(db) == "true"
    assert _show(db) is None
    assert _welcomed_at(db) == launched
    assert _marker(db, OTHER_USER_ID) is None
    assert _html.count(client.get("/today").text, LOADER) == 0


def test_dialog_posts_dismiss_on_close(client: TestClient) -> None:
    dialog = _html.resolve_one(client.get("/starter/welcome", headers=HX).text, ui.welcome_dialog)

    assert dialog.get("hx-post") == "/starter/welcome/dismiss"
    assert dialog.get("hx-trigger") == "close"


def test_not_offered_over_a_running_guide(client: TestClient, db: sqlite3.Connection) -> None:
    assert _html.count(client.get("/today").text, guide_ui.welcome_loader) == 1
    guide_svc.start(db, 1, LAUNCH)
    db.commit()

    assert _html.count(client.get("/today").text, guide_ui.welcome_loader) == 0
    assert _marker(db) is None


def test_dismiss_takes_the_header_token_alone_and_refuses_none(
    client: TestClient, raw_client: TestClient, db: sqlite3.Connection
) -> None:
    refused = raw_client.post("/starter/welcome/dismiss", headers=HX)

    assert refused.status_code == 403
    assert _marker(db) is None

    accepted = client.post("/starter/welcome/dismiss", headers=HX)  # header token, no form field

    assert accepted.status_code == 204
    assert _marker(db) == "true"
