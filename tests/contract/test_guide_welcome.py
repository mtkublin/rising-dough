"""Contract tests for the guide entry on Today (#340, ADR-0192, PR #610 dismiss != acknowledge).

Flags are read from the DB: ``guide_state.welcome_seen_at`` and ``status``, the ``guide_later``
preference, and the starter's ``starter_welcomed`` / ``show_starter``. Bodies are read through
``tests.ui_map`` locators. A second user's rows are never changed.
"""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient

from budget_planner.services import guide as guide_svc, preferences as preferences_svc
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04e import HX
from tests.integration.web.conftest import _CSRFAwareTestClient
from tests.ui_map import _html, guide_entry as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

LATER_TEXT = "The guide is ready when you are. You can also start it from the \u22ee menu."
PAUSED_TEXT = "Guide paused at step 3 of 15: Your categories."
STOP_BODY = (
    "Everything you set up stays. The notice on Today goes away. Start again any time from "
    "Settings \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} Preferences or the \u22ee menu."
)


@pytest.fixture(autouse=True)
def _new_user(db: sqlite3.Connection) -> None:
    """The fixture user predates the guide migration (it carries a seen welcome): make it new."""
    db.execute("DELETE FROM guide_state WHERE user_id = 1")
    db.commit()


def _state(db: sqlite3.Connection, user_id: int = 1) -> dict[str, Any] | None:
    row = db.execute("SELECT * FROM guide_state WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def _pref(db: sqlite3.Connection, key: str, user_id: int = 1) -> str | None:
    row = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = ? AND key = ?", (user_id, key)
    ).fetchone()
    return None if row is None else str(row[0])


def _second_user(db: sqlite3.Connection) -> tuple[Any, ...]:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (2, 'paused', 'categories', 'all', 1)"
    )
    db.commit()
    return _snapshot(db)


def _snapshot(db: sqlite3.Connection) -> tuple[Any, ...]:
    return (_state(db, 2), _pref(db, "guide_later", 2), _pref(db, "starter_welcomed", 2))


def _pause_at_categories(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version, welcome_seen_at)"
        " VALUES (1, 'paused', 'categories', 'all', 1, '2026-01-01T00:00:00Z')"
    )
    db.commit()


def _counts(db: sqlite3.Connection) -> tuple[int, int]:
    return (
        int(db.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]),
        int(db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]),
    )


@covers("GET /guide/welcome", "GET /today")
def test_first_today_renders_one_welcome_and_no_starter_loader(
    client: TestClient, db: sqlite3.Connection
) -> None:
    today = client.get("/today").text
    assert _html.count(today, ui.welcome_loader) == 1
    assert _html.resolve_one(today, ui.welcome_loader).get("hx-get") == "/guide/welcome"

    body = client.get("/guide/welcome", headers=HX)
    assert body.status_code == 200
    assert body.headers["HX-Retarget"] == "#modal-root"
    html = body.text
    assert _html.resolve_one(html, ui.welcome_title_starter) is not None
    text = _html.page_text(html)
    assert (
        "Rising Dough shows where your money is, what's coming, and how much you can spend each "
        "day. It knows only what you type in; nothing connects to your bank."
    ) in text
    assert (
        "I'm a sourdough starter. I rise when you keep your money up to date and nap when you "
        "don't."
    ) in text
    assert "The guide sets it up with your own accounts and numbers, in six short chapters:" in text
    assert [li.get_text() for li in _html.resolve(html, ui.welcome_chapters)] == [
        "where the money is",
        "give it a shape",
        "log what happened",
        "what\u2019s coming",
        "plan the period",
        "goals and your day",
    ]
    assert "Skip any step. Pause any time, and resume from the \u22ee menu." in text
    assert "Make it yours" in text
    assert _html.exists(html, ui.welcome_levi_art)
    assert _html.exists(html, ui.welcome_name_field)
    assert _html.exists(html, ui.welcome_hide)
    assert _html.exists(html, ui.start_button)
    assert _html.exists(html, ui.later_button)
    assert [b.get("data-theme-value") for b in html_buttons(html)] == ["system", "light", "dark"]
    assert _pref(db, "starter_welcomed") is None  # opening it writes nothing


@covers("GET /guide/welcome")
def test_welcome_title_names_the_stored_or_default_starter(
    client: TestClient, db: sqlite3.Connection
) -> None:
    default = client.get("/guide/welcome", headers=HX).text
    assert _html.resolve_one(default, ui.welcome_title_named("Levi")).get_text(strip=True) == (
        "Hi, I\u2019m Levi."
    )
    assert _html.count(default, ui.welcome_title) == 0

    preferences_svc.set_starter_preferences(db, 1, show=True, name="Crumb")
    db.commit()
    stored = client.get("/guide/welcome", headers=HX).text
    assert _html.resolve_one(stored, ui.welcome_title_named("Crumb")).get_text(strip=True) == (
        "Hi, I\u2019m Crumb."
    )
    assert _html.count(stored, ui.welcome_title_named("Levi")) == 0

    preferences_svc.set_starter_preferences(db, 1, show=False, name="Crumb")
    db.commit()
    plain = client.get("/guide/welcome", headers=HX).text
    assert _html.resolve_one(plain, ui.welcome_title).get_text(strip=True) == "Welcome."
    assert _html.count(plain, ui.welcome_title_named("Crumb")) == 0


def html_buttons(html: str) -> list[Any]:
    dialog = _html.resolve_one(html, ui.welcome_dialog)
    return list(dialog.select('[data-js="theme-switch"] [data-theme-value]'))


@covers("GET /guide/welcome", "GET /today")
def test_a_set_starter_marker_means_no_welcome(client: TestClient, db: sqlite3.Connection) -> None:
    preferences_svc.acknowledge_welcome(db, 1)  # the marker the one welcome stores (#781)
    db.commit()
    assert _pref(db, "starter_welcomed") == "true"

    assert client.get("/guide/welcome", headers=HX).status_code == 204
    assert _html.count(client.get("/today").text, ui.welcome_loader) == 0


@covers("GET /guide/welcome", "POST /guide/welcome")
def test_hide_hides_the_starter_and_the_welcome_returns_plain(
    client: TestClient, db: sqlite3.Connection
) -> None:
    other = _second_user(db)

    response = client.post("/guide/welcome", data={"choice": "hide"}, headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Refresh"] == "true"
    assert _pref(db, "show_starter") == "false"
    assert _pref(db, "starter_welcomed") is None  # hiding is not an answer
    assert _state(db) is None
    assert _snapshot(db) == other

    html = client.get("/guide/welcome", headers=HX).text
    assert _html.resolve_one(html, ui.welcome_title) is not None
    text = _html.page_text(html)
    assert "This app shows where your money is" in text
    assert "nothing connects to your bank" in text
    assert "sourdough starter" not in text
    assert not _html.exists(html, ui.welcome_levi_art)
    assert not _html.exists(html, ui.welcome_name_field)
    assert not _html.exists(html, ui.welcome_hide)
    assert _html.exists(html, ui.start_button)


@covers("POST /guide/welcome")
def test_start_stores_the_starter_name_and_both_markers(
    client: TestClient, db: sqlite3.Connection
) -> None:
    other = _second_user(db)

    response = client.post(
        "/guide/welcome",
        data={"choice": "start", "starter_name": "  Basil "},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert _pref(db, "starter_name") == "Basil"
    assert _pref(db, "starter_welcomed") == "true"
    assert _snapshot(db) == other


@covers("POST /guide/welcome")
def test_a_bad_starter_name_is_a_422_that_stores_nothing(
    client: TestClient, db: sqlite3.Connection
) -> None:
    response = client.post(
        "/guide/welcome", data={"choice": "start", "starter_name": "x" * 25}, headers=HX
    )

    assert response.status_code == 422
    assert response.headers["HX-Retarget"] == "#modal-root"
    assert _html.exists(response.text, ui.welcome_dialog)  # the open dialog, not a bare fragment
    assert "Name must be 1\u201324 characters." in _html.page_text(response.text)
    assert _state(db) is None
    assert _pref(db, "starter_welcomed") is None
    assert _pref(db, "starter_name") is None


@covers("POST /guide/welcome", "GET /guide/welcome")
def test_later_sets_the_flags_and_the_notice_replaces_the_welcome(
    client: TestClient, db: sqlite3.Connection
) -> None:
    other = _second_user(db)

    response = client.post("/guide/welcome", data={"choice": "later"}, headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Refresh"] == "true"
    row = _state(db)
    assert row is not None
    assert row["status"] == "not_started"
    assert row["welcome_seen_at"] is not None
    assert _pref(db, "guide_later") == "true"
    assert _pref(db, "starter_welcomed") == "true"  # one POST, both markers (#781)
    launched = db.execute("SELECT launched_at FROM starter_state WHERE user_id = 1").fetchone()
    assert launched is not None  # answering launches the starter, as say hi did
    assert _snapshot(db) == other
    assert client.get("/guide/welcome", headers=HX).status_code == 204

    today = client.get("/today").text
    assert _html.count(today, ui.welcome_loader) == 0
    assert _html.text_of(today, ui.notice_status).split() == [
        *LATER_TEXT.split(),
        "not",
        "now",
        "start",
        "the",
        "guide",
    ]
    assert _html.exists(today, ui.notice_start)
    assert _html.exists(today, ui.notice_not_now)


@covers("POST /guide/welcome")
def test_start_marks_it_seen_and_begins_the_guide(
    client: TestClient, db: sqlite3.Connection
) -> None:
    response = client.post("/guide/welcome", data={"choice": "start"}, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/accounts"  # v2: start goes to step 1's page
    row = _state(db)
    assert row is not None
    assert row["status"] == "in_progress"
    assert row["current_step"] == "account"
    assert row["welcome_seen_at"] is not None
    assert _pref(db, "starter_welcomed") == "true"
    assert _pref(db, "guide_later") is None


@covers("POST /guide/welcome")
def test_later_by_plain_post_lands_on_today(client: TestClient, db: sqlite3.Connection) -> None:
    response = client.post("/guide/welcome", data={"choice": "later"}, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/today"
    assert _pref(db, "guide_later") == "true"


@covers("GET /guide/welcome", "GET /today")
def test_user_existing_at_the_migration_never_sees_welcome_or_notice(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, scope, version, welcome_seen_at)"
        " VALUES (1, 'not_started', 'all', 1, '2026-01-01T00:00:00Z')"
    )
    db.commit()

    assert client.get("/guide/welcome", headers=HX).status_code == 204
    today = client.get("/today").text
    assert _html.count(today, ui.welcome_loader) == 0
    assert not _html.exists(today, ui.notice_slot)


@covers("POST /guide/dismiss")
def test_not_now_dismisses_the_offer_and_removes_the_notice(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.post("/guide/welcome", data={"choice": "later"}, headers=HX)
    other = _second_user(db)
    before = _counts(db)

    response = client.post("/guide/dismiss", headers=HX)

    assert response.status_code == 200
    assert response.text == ""
    row = _state(db)
    assert row is not None
    assert row["status"] == "dismissed"
    assert _counts(db) == before
    assert _snapshot(db) == other
    assert not _html.exists(client.get("/today").text, ui.notice_slot)


@covers("GET /today")
def test_paused_notice_names_the_step_with_resume_and_stop(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _pause_at_categories(db)

    today = client.get("/today").text

    assert _html.text_of(today, ui.notice_status).split() == [
        *PAUSED_TEXT.split(),
        "stop",
        "resume:",
        "Categories",
    ]
    assert _html.resolve_one(today, ui.notice_stop).get("hx-get") == "/guide/stop-confirm"
    assert _html.exists(today, ui.notice_resume)
    stop_classes = _html.resolve_one(today, ui.notice_stop).get("class")
    assert stop_classes == ["rd-btn", "rd-btn--sm", "rd-btn--secondary-rule"]  # a bordered button
    assert _html.count(today, ui.welcome_loader) == 0


@covers("POST /guide/resume")
def test_resume_from_the_notice_runs_the_guide_at_the_same_step(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _pause_at_categories(db)

    response = client.post("/guide/resume", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/settings?tab=categories"
    row = _state(db)
    assert row is not None
    assert (row["status"], row["current_step"]) == ("in_progress", "categories")


@covers("GET /guide/stop-confirm")
def test_stop_confirm_dialog_copy(client: TestClient, db: sqlite3.Connection) -> None:
    _pause_at_categories(db)

    response = client.get("/guide/stop-confirm", headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "#modal-root"
    html = response.text
    assert _html.resolve_one(html, ui.stop_title) is not None
    assert STOP_BODY in _html.page_text(html)
    assert _html.exists(html, ui.keep_it)
    assert _html.exists(html, ui.stop_it)
    row = _state(db)
    assert row is not None
    assert row["status"] == "paused"  # opening the confirm changes nothing


@covers("POST /guide/stop")
def test_confirming_stop_dismisses_and_leaves_accounts_and_entries(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _pause_at_categories(db)
    other = _second_user(db)
    before = _counts(db)

    response = client.post("/guide/stop", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/today"
    row = _state(db)
    assert row is not None
    assert (row["status"], row["current_step"]) == ("dismissed", None)
    assert _counts(db) == before
    assert _snapshot(db) == other
    assert not _html.exists(client.get("/today").text, ui.notice_slot)


@covers("POST /guide/welcome")
def test_failing_later_shows_the_error_flash_and_stores_nothing(
    client: TestClient, db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(guide_svc, "defer_welcome", broken)
    other = _second_user(db)
    failing = _CSRFAwareTestClient(client.app, raise_server_exceptions=False)
    failing.cookies.update(client.cookies)

    response = failing.post("/guide/welcome", data={"choice": "later"}, headers=HX)

    assert response.status_code == 500
    assert "HX-Refresh" not in response.headers
    assert 'id="flash-region"' in response.text
    assert _state(db) is None
    assert _pref(db, "guide_later") is None
    assert _snapshot(db) == other


@covers("GET /guide/welcome")
def test_dialog_close_posts_later_from_inside_its_form(client: TestClient) -> None:
    html = client.get("/guide/welcome", headers=HX).text

    dialog = _html.resolve_one(html, ui.welcome_dialog)
    poster = dialog.select_one('span[hx-post="/guide/welcome"]')
    assert poster is not None
    assert poster.get("hx-trigger") == "close from:closest dialog"
    assert poster.find_parent("form") is not None
    assert (
        poster.get("hx-vals") == '{"choice": "later", "starter_name": ""}'
    )  # close never saves a name


@covers("POST /guide/stop")
def test_stop_confirm_posts_by_htmx_and_redirects_to_today(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _pause_at_categories(db)
    html = client.get("/guide/stop-confirm", headers=HX).text
    form = _html.resolve_one(html, ui.stop_dialog).find("form")
    assert form is not None
    assert form.get("hx-post") == "/guide/stop"
    assert form.get("action") == "/guide/stop"

    response = client.post("/guide/stop", headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Redirect"] == "/today"
    row = _state(db)
    assert row is not None
    assert (row["status"], row["current_step"]) == ("dismissed", None)


@covers("POST /guide/welcome")
def test_a_bad_starter_name_without_htmx_goes_back_to_today(
    client: TestClient, db: sqlite3.Connection
) -> None:
    response = client.post(
        "/guide/welcome",
        data={"choice": "start", "starter_name": "x" * 25},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/today"
    assert _state(db) is None
    assert _pref(db, "starter_name") is None


@covers("GET /guide/welcome")
def test_the_welcome_form_posts_by_htmx_into_the_dialog_target(client: TestClient) -> None:
    html = client.get("/guide/welcome", headers=HX).text

    form = _html.resolve_one(html, ui.welcome_dialog).find("form")
    assert form is not None
    assert form.get("hx-post") == "/guide/welcome"
    assert form.get("hx-target") == "#modal-root"


@covers("GET /guide/welcome")
def test_welcome_focuses_the_title_not_the_name_field(client: TestClient) -> None:
    html = client.get("/guide/welcome", headers=HX).text

    title = _html.resolve_one(html, ui.welcome_title_starter)
    field = _html.resolve_one(html, ui.welcome_name_field)
    assert title.has_attr("autofocus")
    assert not field.has_attr("autofocus")


@covers("POST /guide/welcome")
def test_a_bad_name_render_focuses_the_field_and_keeps_the_typed_value(
    client: TestClient, db: sqlite3.Connection
) -> None:
    response = client.post(
        "/guide/welcome", data={"choice": "start", "starter_name": "x" * 25}, headers=HX
    )

    assert response.status_code == 422
    html = response.text
    field = _html.resolve_one(html, ui.welcome_name_field)
    assert field.get("value") == "x" * 25
    assert field.has_attr("autofocus")
    assert not _html.resolve_one(html, ui.welcome_title_starter).has_attr("autofocus")
    assert "Name must be 1\u201324 characters." in _html.page_text(html)
    assert _state(db) is None
    assert _pref(db, "starter_welcomed") is None
    assert _pref(db, "starter_name") is None
