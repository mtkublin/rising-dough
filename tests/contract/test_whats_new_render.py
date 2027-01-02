"""What's new on every page (#715): the banner, the ⋮ row and the dialog labels.

Markup is read through ``ui_map`` locators; labels are compared with the service values.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.repositories import whats_new as repo
from budget_planner.services.setup import hash_token
from budget_planner.web.app import create_app
from tests.auth_support import login_cookie
from tests.contract.web_helpers_t_ut04e import HX
from tests.db_template import sqlite_url
from tests.integration.web.conftest import _CSRFAwareTestClient
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, admin_client, db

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
TOKEN = "-".join(("tok", "whatsnew", "render", "value"))
BANNER = role("status", "changes since you last looked")
FLASH_REGION = by_id("flash-region")
SEE = role("link", "see what's new")
DISMISS = role("button", "Dismiss").inside(FLASH_REGION)
MENU_ROW = role("menuitem", "what's new", exact=True)
FIRST_SEEN = "3.10.0"


def _settings(migrated_db: Path, tmp_path: Path, version: str) -> Settings:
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
        app_version=version,
        release_notes_path=notes,
    )


@pytest.fixture
def settings(migrated_db: Path, tmp_path: Path) -> Settings:
    return _settings(migrated_db, tmp_path, "v3.11.0")


@pytest.fixture(autouse=True)
def _seen(db: sqlite3.Connection) -> None:
    """User 1 last saw 3.10.0: 3.10.1 (1 entry) and 3.11.0 (2 entries)."""
    repo.set_seen(db, 1, FIRST_SEEN, clock.utc_now())
    db.commit()


def _banner_text(html: str) -> str:
    return _html.text_of(html, role("status").inside(FLASH_REGION))


def test_banner_on_a_full_page_with_the_exact_counts(client: TestClient) -> None:
    html = client.get("/today").text
    # 3 pending entries; 2 offer a tour to a member (the roster tour is admin-only)
    text = _banner_text(html)
    assert "3 changes since you last looked, 2 with a tour." in text
    assert "3 changes since you last looked." in text
    assert _html.exists(html, SEE)
    assert _html.exists(html, DISMISS)


def test_banner_counts_the_admin_tour_for_an_admin(admin_client: TestClient) -> None:
    text = _banner_text(admin_client.get("/today").text)
    assert "3 changes since you last looked, 3 with a tour." in text


def test_banner_link_opens_the_dialog_and_falls_back_to_the_full_page(client: TestClient) -> None:
    html = client.get("/today").text
    link = _html.resolve_one(html, SEE)
    assert link["href"] == "/whats-new"
    assert link["hx-get"] == "/whats-new"
    assert link["hx-target"] == "#modal-root"


def test_banner_is_absent_on_an_htmx_swap(client: TestClient) -> None:
    html = client.get("/today", headers=HX).text
    assert not _html.exists(html, SEE)


def test_banner_is_absent_when_nothing_is_pending(client: TestClient) -> None:
    client.post("/whats-new/seen", headers=HX)
    html = client.get("/today").text
    assert not _html.exists(html, SEE)
    assert _banner_text_absent(html)


def _banner_text_absent(html: str) -> bool:
    return not _html.exists(html, role("status").inside(FLASH_REGION))


def test_banner_dismiss_posts_seen_and_removes_the_banner(
    client: TestClient, db: sqlite3.Connection
) -> None:
    html = client.get("/today").text
    form = _html.form_of(html, DISMISS)
    assert form["hx-post"] == "/whats-new/seen"
    assert form["hx-target"] == "closest .rd-wn-banner"
    assert form["hx-swap"] == "outerHTML"
    r = client.post("/whats-new/seen", headers=HX)
    assert (r.status_code, r.text) == (200, "")
    row = repo.get_seen(db, 1)
    assert row is not None
    assert row.seen_version == "3.11.0"


def test_banner_plural_without_a_tour_suffix_count(
    migrated_db: Path, tmp_path: Path, db: sqlite3.Connection
) -> None:
    repo.set_seen(db, 1, "3.10.1", clock.utc_now())
    db.commit()
    settings = _settings(migrated_db, tmp_path, "v3.11.0")
    with _CSRFAwareTestClient(create_app(settings=settings)) as c:
        c.cookies.set(*login_cookie(settings))
        text = _banner_text(c.get("/today").text)
    # 3.11.0 has two entries: the singular form needs exactly one
    assert "2 changes since you last looked" in text


def test_banner_singular_one_change(
    migrated_db: Path, tmp_path: Path, db: sqlite3.Connection
) -> None:
    settings = _settings(migrated_db, tmp_path, "v3.10.1")
    with _CSRFAwareTestClient(create_app(settings=settings)) as c:
        c.cookies.set(*login_cookie(settings))
        text = _banner_text(c.get("/today").text)
    assert "1 change since you last looked, 1 with a tour." in text
    assert "1 changes" not in text


def test_no_banner_and_no_row_on_a_build_that_is_not_a_release(
    migrated_db: Path, tmp_path: Path
) -> None:
    settings = _settings(migrated_db, tmp_path, "dev")
    with _CSRFAwareTestClient(create_app(settings=settings)) as c:
        c.cookies.set(*login_cookie(settings))
        html = c.get("/today").text
    assert not _html.exists(html, SEE)
    assert not _html.exists(html, MENU_ROW)


def test_menu_row_is_first_named_whats_new_with_an_aria_hidden_version(client: TestClient) -> None:
    doc = BeautifulSoup(client.get("/today").text, "html.parser")
    menus = [doc.select_one("#help-menu"), doc.select_one(".rd-menu--sheet")]
    for menu in menus:
        assert menu is not None
        row = menu.select_one(".rd-menu__item")
        assert row is not None
        assert "rd-wn-menu-row" in row["class"]
        name_parts = [
            c.get_text(strip=True) for c in row.find_all("span") if c.get("aria-hidden") != "true"
        ]
        assert name_parts == ["what's new"]  # the accessible name is the label only
        assert row["href"] == "/whats-new"
        assert row["hx-get"] == "/whats-new"
        assert row["hx-target"] == "#modal-root"
        caption = row.select_one(".rd-wn-menu-row__ver")
        assert caption is not None
        assert caption["aria-hidden"] == "true"
        assert caption.get_text(strip=True) == "3.11.0"


def test_dialog_labels_equal_the_service_values(client: TestClient) -> None:
    r = client.get("/whats-new", headers=HX)
    heads = _html.texts(r.text, role("heading", level=3).inside(by_id("whats-new-list")))
    assert heads == ["3.11.0 · NEW", "3.10.1 · NEW", "3.9.0"]
    titles = [
        t.get_text(strip=True)
        for t in _html.resolve(r.text, by_id("whats-new-list"))[0].select(".rd-wn-note__title")
    ]
    assert titles == ["Tours on demand", "Team tools", "Plan tour", "Guide"]
    assert _html.exists(r.text, role("button", "got it", exact=True))


def test_dialog_entry_bodies_equal_the_service_values(client: TestClient) -> None:
    r = client.get("/whats-new", headers=HX)
    bodies = [
        b.get_text(strip=True)
        for b in _html.resolve(r.text, by_id("whats-new-list"))[0].select(".rd-wn-note__body")
    ]
    assert bodies == [
        "Open the tour of any page.",
        "Admins get a roster tour.",
        "The budget tab has a tour.",
        "A guided start.",
    ]


def test_dialog_esc_and_close_post_got_it_through_the_module_hook(client: TestClient) -> None:
    dialog_html = client.get("/whats-new", headers=HX).text
    form = _html.form_of(dialog_html, role("button", "got it", exact=True))
    assert form["hx-post"] == "/whats-new/seen"
    assert form["action"] == "/whats-new/seen"
    page = client.get("/today").text
    assert "rd/js/whats-new.js" in page  # the module posts the form when the dialog closes


def test_banner_shows_alongside_the_guide_welcome_dialog(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("DELETE FROM guide_state WHERE user_id = 1")  # the welcome is pending again
    db.commit()
    html = client.get("/today").text
    assert BeautifulSoup(html, "html.parser").select_one("#guide-welcome-loader") is not None
    assert _html.exists(html, SEE)


def test_a_malformed_notes_file_leaves_the_page_without_a_banner(
    settings: Settings, migrated_db: Path
) -> None:
    assert settings.release_notes_path is not None
    settings.release_notes_path.write_text("[[release]]\nversion = 'nope'\n")
    with _CSRFAwareTestClient(create_app(settings=settings)) as c:
        c.cookies.set(*login_cookie(settings))
        r = c.get("/today")
    assert r.status_code == 200
    assert not _html.exists(r.text, SEE)


def test_the_full_page_never_scrolls_its_list_internally(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("budget_planner.web.whats_new_view.SCROLL_AFTER", 1)  # 3 releases scroll
    dialog = BeautifulSoup(client.get("/whats-new", headers=HX).text, "html.parser")
    assert dialog.select_one(".rd-wn-list--scroll") is not None
    page = BeautifulSoup(client.get("/whats-new").text, "html.parser")
    assert page.select_one(".rd-wn-list--scroll") is None


def test_the_flash_region_is_byte_empty_without_a_banner(client: TestClient) -> None:
    client.post("/whats-new/seen", headers=HX)
    html = client.get("/today").text
    region = BeautifulSoup(html, "html.parser").select_one("#flash-region")
    assert region is not None
    assert region.decode_contents() == ""  # shell.css hides the region with :empty
