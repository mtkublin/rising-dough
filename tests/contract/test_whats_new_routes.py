"""What's new routes: dialog, full page, dismiss and ``show me`` (#714, ADR-0191 §3, ADR-0106 §1).

State is read from the DB (``whats_new_state`` row, its audit rows, a second user's row); bodies
only through locators.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.repositories import whats_new as repo
from budget_planner.services.setup import hash_token
from budget_planner.services.whats_new import PendingResult
from budget_planner.web.app import create_app
from budget_planner.web.whats_new_view import banner, catalogue
from tests.auth_support import TEST_PASSWORD, login_cookie
from tests.contract._audit import audit_count
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04e import HX
from tests.db_template import sqlite_url
from tests.integration.web.conftest import _CSRFAwareTestClient
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, admin_client, anon_client, db

NOTES = """
[[release]]
version = "3.11.0"
[[release.entry]]
title = "Tours on demand"
body = "Open the tour of any page."
tours = ["/accounts"]
[[release.entry]]
title = "Team tools"
body = "Admins get a roster tour."
tours = ["/settings/users"]
[[release.entry]]
title = "Starter drawer"
body = "An overlay has no fixed page."
tours = ["starter-drawer"]

[[release]]
version = "3.10.1"
[[release.entry]]
title = "Plan tour"
body = "The budget tab has a tour."
tours = ["/plan?tab=budget"]

[[release]]
version = "3.9.0"
[[release.entry]]
title = "Guide"
body = "A guided start."
"""
TOKEN = "-".join(("tok", "whatsnew", "setup", "value"))
DIALOG = by_id("dlg-whats-new")
RELEASE_HEADS = role("heading", level=3).inside(by_id("whats-new-list"))
SHOW_ME = role("button", "show me →")
MEMBER_ID = 2


@pytest.fixture
def settings(migrated_db: Path, tmp_path: Path) -> Settings:
    notes = tmp_path / "release_notes.toml"
    notes.write_text(NOTES)
    return Settings(
        _env_file=None,
        env="test",
        cookie_secret="x" * 32,
        webauthn_rp_id="budget.example.test",
        webauthn_origin="https://budget.example.test",
        database_url=sqlite_url(migrated_db),
        planner_setup_token_hash=hash_token(TOKEN),
        app_version="v3.11.0",
        release_notes_path=notes,
    )


def _seen(db: sqlite3.Connection, user_id: int = 1) -> str | None:
    row = repo.get_seen(db, user_id)
    assert row is not None
    return row.seen_version


@pytest.fixture(autouse=True)
def _users(db: sqlite3.Connection) -> None:
    """User 1 last saw 3.10.0 (3.10.1 and 3.11.0 pending); user 2 the same."""
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    for uid in (1, MEMBER_ID):
        repo.set_seen(db, uid, "3.10.0", clock.utc_now())
    db.commit()


def _audits(db: sqlite3.Connection) -> int:
    return audit_count(db, "whats_new_state")


@covers("GET /whats-new")
def test_htmx_dialog_lists_pending_new_then_earlier_and_marks_seen(
    client: TestClient, db: sqlite3.Connection
) -> None:
    before = _audits(db)
    r = client.get("/whats-new", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _html.exists(r.text, DIALOG)
    assert _html.texts(r.text, RELEASE_HEADS) == ["3.11.0 · NEW", "3.10.1 · NEW", "3.9.0"]
    assert _html.count(r.text, SHOW_ME) == 1 + 1  # /accounts and the plan tour (admin-only hidden)
    assert _seen(db) == "3.11.0"
    assert _audits(db) == before + 1
    assert _seen(db, MEMBER_ID) == "3.10.0"


@covers("GET /whats-new")
def test_dialog_opens_with_nothing_pending_and_no_new_tags(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/whats-new", headers=HX)
    r = client.get("/whats-new", headers=HX)
    assert r.status_code == 200
    assert _html.texts(r.text, RELEASE_HEADS) == ["3.11.0", "3.10.1", "3.9.0"]
    assert _seen(db) == "3.11.0"


@covers("GET /whats-new")
def test_admin_sees_the_admin_tour_and_the_overlay_has_no_show_me(
    admin_client: TestClient,
) -> None:
    r = admin_client.get("/whats-new", headers=HX)
    assert _html.count(r.text, SHOW_ME) == 3  # accounts, users, plan; starter overlay: none


@covers("GET /whats-new")
def test_plain_get_renders_the_same_notes_as_a_full_page_and_marks_seen(
    client: TestClient, db: sqlite3.Connection
) -> None:
    r = client.get("/whats-new")
    assert r.status_code == 200
    assert _html.texts(r.text, RELEASE_HEADS) == ["3.11.0 · NEW", "3.10.1 · NEW", "3.9.0"]
    assert _html.document_title(r.text) == "What's new · Rising Dough"
    assert _seen(db) == "3.11.0"


@covers("GET /whats-new")
def test_get_is_404_when_the_app_version_is_not_a_release(
    db: sqlite3.Connection, settings: Settings
) -> None:
    dev = settings.model_copy(update={"app_version": "dev"})
    cookie = login_cookie(dev)
    with _CSRFAwareTestClient(create_app(settings=dev)) as c:
        c.cookies.set(*cookie)
        assert c.get("/whats-new", headers=HX).status_code == 404
        assert c.get("/whats-new").status_code == 404
    assert _seen(db) == "3.10.0"


@covers("GET /whats-new")
def test_get_anonymous_goes_to_login(anon_client: TestClient) -> None:
    r = anon_client.get("/whats-new", follow_redirects=False)
    assert r.status_code in (302, 303)
    assert r.headers["location"].split("?")[0] == "/auth/login"


@covers("POST /whats-new/seen")
def test_seen_htmx_is_an_empty_200_and_writes_the_version(
    client: TestClient, db: sqlite3.Connection
) -> None:
    before = _audits(db)
    r = client.post("/whats-new/seen", headers=HX)
    assert (r.status_code, r.text) == (200, "")
    assert _seen(db) == "3.11.0"
    assert _audits(db) == before + 1
    assert _seen(db, MEMBER_ID) == "3.10.0"


@covers("POST /whats-new/seen")
def test_seen_plain_redirects_to_the_referer_path_or_today(
    client: TestClient, db: sqlite3.Connection
) -> None:
    r = client.post(
        "/whats-new/seen",
        headers={"Referer": "https://testserver/ledger?view=planned"},
        follow_redirects=False,
    )
    assert (r.status_code, r.headers["location"]) == (303, "/ledger?view=planned")
    assert _seen(db) == "3.11.0"
    other = client.post(
        "/whats-new/seen", headers={"Referer": "https://evil.example/x"}, follow_redirects=False
    )
    assert (other.status_code, other.headers["location"]) == (303, "/today")


@covers("POST /whats-new/seen")
def test_seen_needs_csrf_and_login(
    raw_client: TestClient, anon_client: TestClient, db: sqlite3.Connection
) -> None:
    assert raw_client.post("/whats-new/seen", headers=HX).status_code == 403
    assert _seen(db) == "3.10.0"
    r = anon_client.post("/whats-new/seen", follow_redirects=False)
    assert r.status_code in (302, 303)
    assert r.headers["location"].split("?")[0] == "/auth/login"


@covers("POST /whats-new/seen")
def test_a_failing_save_shows_the_error_flash_and_writes_nothing(
    _migrated: Settings,
    session_cookie: tuple[str, str],
    db: sqlite3.Connection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(*_args: object, **_kwargs: object) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr("budget_planner.services.whats_new.mark_seen", boom)
    app = create_app(settings=_migrated)
    with _CSRFAwareTestClient(app, raise_server_exceptions=False) as c:
        c.cookies.set(*session_cookie)
        r = c.post("/whats-new/seen", headers=HX)
    assert r.status_code == 500
    assert "Couldn\u2019t save." in _html.page_text(r.text)
    assert _html.exists(r.text, role("alert"))
    assert _seen(db) == "3.10.0"


@covers("POST /whats-new/tour")
def test_show_me_writes_seen_then_redirects_with_the_tour_param(
    client: TestClient, db: sqlite3.Connection
) -> None:
    r = client.post("/whats-new/tour", data={"tour": "/accounts"}, follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (303, "/accounts?tour=1")
    assert _seen(db) == "3.11.0"
    assert _audits(db) == 3
    assert _seen(db, MEMBER_ID) == "3.10.0"


@covers("POST /whats-new/tour")
def test_show_me_htmx_is_hx_redirect_and_a_query_tour_id_takes_an_ampersand(
    client: TestClient, db: sqlite3.Connection
) -> None:
    r = client.post("/whats-new/tour", data={"tour": "/plan?tab=budget"}, headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Redirect"] == "/plan?tab=budget&tour=1"
    assert _seen(db) == "3.11.0"


@covers("POST /whats-new/tour")
@pytest.mark.parametrize("tour", ["/settings/users", "starter-drawer", "nope", ""])
def test_show_me_of_a_tour_not_offered_is_404_and_changes_nothing(
    client: TestClient, db: sqlite3.Connection, tour: str
) -> None:
    before = _audits(db)
    r = client.post("/whats-new/tour", data={"tour": tour}, follow_redirects=False)
    assert r.status_code == 404
    assert _seen(db) == "3.10.0"
    assert _audits(db) == before


@covers("POST /whats-new/tour")
def test_show_me_needs_csrf_and_login(
    raw_client: TestClient, anon_client: TestClient, db: sqlite3.Connection
) -> None:
    assert raw_client.post("/whats-new/tour", data={"tour": "/accounts"}).status_code == 403
    assert _seen(db) == "3.10.0"
    r = anon_client.post("/whats-new/tour", data={"tour": "/accounts"}, follow_redirects=False)
    assert r.headers["location"].split("?")[0] == "/auth/login"


@covers("POST /settings/users")
def test_admin_added_user_starts_at_the_running_version(
    admin_client: TestClient, db: sqlite3.Connection
) -> None:
    r = admin_client.post(
        "/settings/users", data={"email": "new@example.test", "name": "New"}, headers=HX
    )
    assert r.status_code == 200
    uid = db.execute("SELECT id FROM users WHERE email = 'new@example.test'").fetchone()[0]
    assert _seen(db, uid) == "3.11.0"


@covers("POST /setup")
def test_setup_admin_starts_at_the_running_version(
    anon_client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("UPDATE users SET deleted_at = '2027-01-01T00:00:00Z' WHERE id = ?", (MEMBER_ID,))
    db.commit()
    form = {
        "token": TOKEN,
        "name": "Setup Admin",
        "email": "setup.admin@example.test",
        "password": TEST_PASSWORD,
        "password_confirm": TEST_PASSWORD,
    }
    r = anon_client.post("/setup", data=form, follow_redirects=False)
    assert r.status_code == 303
    uid = db.execute("SELECT id FROM users WHERE email = 'setup.admin@example.test'").fetchone()[0]
    assert _seen(db, uid) == "3.11.0"


def _result(n: int, m: int) -> PendingResult:
    return PendingResult(releases=(), entry_count=n, tour_entry_count=m)


def test_banner_copy_singular_plural_with_and_without_tours() -> None:
    assert banner(_result(0, 0)) is None
    one = banner(_result(1, 0))
    assert one is not None
    assert one.long == "1 change since you last looked."
    many = banner(_result(4, 2))
    assert many is not None
    assert many.long == "4 changes since you last looked, 2 with a tour."
    assert many.short == "4 changes since you last looked."
    assert (many.entry_count, many.tour_entry_count) == (4, 2)


def test_catalogue_urls_are_the_tour_id_or_none() -> None:
    offers = {o.tour_id: o for o in catalogue()}
    assert offers["/accounts"].url == "/accounts"
    assert offers["/plan?tab=budget"].url == "/plan?tab=budget"
    assert offers["/settings/users"].admin_only is True
    assert offers["starter-drawer"].url is None
    assert offers["starter-drawer"].needs_starter is True
    assert all(o.url is None for o in offers.values() if "{" in o.tour_id)
