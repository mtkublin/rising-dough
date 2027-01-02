"""E2E: what's new after an upgrade (#718, ADR-0191, epic #385).

The server runs as release v3.11.0 with its own notes file (one entry naming the /ledger tour).
An existing user who last saw 3.10.1 gets the banner (nothing opens by itself); the dialog opens
on request, ``got it`` and the banner close mark 3.11.0 seen; the menu row reopens it; ``show me``
lands on the page tour. A user created on 3.11.0 sees nothing, and a ``dev`` build shows neither
banner nor menu row. The release version and notes path are scoped to this file's server
(``live_server_env``), so the shared suite never sees the what's-new row.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.repositories import whats_new as whats_new_repo
from budget_planner.services import preferences as preferences_svc, whats_new as whats_new_svc
from budget_planner.web.middleware.csrf import CSRF_DEV_COOKIE_NAME, CSRF_FORM_FIELD
from tests.auth_support import TEST_PASSWORD, seed_login_user
from tests.e2e import db_probe, ui_actions
from tests.ui_map import rd_dialogs
from tests.ui_map.locator import by_id, role, to_playwright

pytestmark = pytest.mark.e2e

RELEASE = "v3.11.0"
SEEN_BEFORE = "3.10.1"
SEEN_AFTER = "3.11.0"
NEW_USER_EMAIL = "newcomer@example.test"

NOTES = """\
[[release]]
version = "3.11.0"

[[release.entry]]
title = "Ledger filters"
body = "Narrow the ledger by account and category."
tours = ["/ledger"]
"""

SEEN_SQL = "SELECT seen_version FROM whats_new_state WHERE user_id = ?"

FLASH = by_id("flash-region")
SEE_LINK = role("link", "see what's new", exact=True).inside(FLASH)
DISMISS = role("button", "Dismiss", exact=True).inside(FLASH)
DIALOG = rd_dialogs.dialog("what's new")
GOT_IT = rd_dialogs.action(DIALOG, "got it")
SHOW_ME = role("button", "show me", exact=False).inside(DIALOG)
MENU_BUTTON = role("button", "Menu")
MENU_ROW = role("menuitem", "what's new").inside(by_id("help-menu"))
GUIDE_CARD = role("complementary", "Guide").inside(by_id("guide-card"))


@pytest.fixture
def whats_new_version() -> str:
    return RELEASE


@pytest.fixture
def live_server_env(whats_new_version: str, tmp_path: Path) -> dict[str, str]:
    notes = tmp_path / "release_notes.toml"
    notes.write_text(NOTES)
    return {"BUDGET_APP_VERSION": whats_new_version, "BUDGET_RELEASE_NOTES_PATH": str(notes)}


def _settings(db_path: Path) -> Settings:
    return Settings(_env_file=None, database_url=f"sqlite:///{db_path.as_posix()}")


@pytest.fixture
def upgraded(live_server: tuple[str, Path]) -> tuple[str, Path]:
    """The suite's user last saw 3.10.1, so 3.11.0 is pending for them."""
    _base_url, db_path = live_server
    conn = get_connection(_settings(db_path))
    try:
        whats_new_repo.set_seen(conn, 1, SEEN_BEFORE, clock.utc_now())
        conn.commit()
    finally:
        conn.close()
    return live_server


def _seen(db_path: Path, user_id: int = 1) -> str | None:
    value = db_probe.scalar(db_path, SEEN_SQL, user_id)
    return None if value is None else str(value)


def _load(page: Page, base_url: str, path: str = "/today") -> None:
    page.goto(f"{base_url}{path}")
    ui_actions.quiesce(page)


def _open_dialog_from_banner(page: Page) -> None:
    to_playwright(page, SEE_LINK).click()
    expect(to_playwright(page, DIALOG)).to_be_visible()


def _focus_in(page: Page, scope_css: str) -> bool:
    return bool(
        page.evaluate(
            "(sel) => { const s = document.querySelector(sel);"
            " return !!s && s.contains(document.activeElement); }",
            scope_css,
        )
    )


def test_banner_then_dialog_then_got_it_marks_seen(page: Page, upgraded: tuple[str, Path]) -> None:
    base_url, db_path = upgraded
    _load(page, base_url)
    banner = to_playwright(page, SEE_LINK)
    expect(banner).to_be_visible()
    expect(to_playwright(page, DIALOG)).to_have_count(0)  # nothing opens by itself
    assert _seen(db_path) == SEEN_BEFORE  # showing the banner writes nothing

    _open_dialog_from_banner(page)
    expect(to_playwright(page, DIALOG)).to_contain_text("Ledger filters")
    expect(to_playwright(page, DIALOG)).to_contain_text("NEW")
    to_playwright(page, GOT_IT).click()
    expect(to_playwright(page, DIALOG)).to_have_count(0)
    ui_actions.quiesce(page)
    assert _seen(db_path) == SEEN_AFTER

    _load(page, base_url)
    expect(to_playwright(page, SEE_LINK)).to_have_count(0)
    assert _seen(db_path) == SEEN_AFTER


def test_banner_close_alone_marks_seen(page: Page, upgraded: tuple[str, Path]) -> None:
    base_url, db_path = upgraded
    _load(page, base_url)
    expect(to_playwright(page, SEE_LINK)).to_be_visible()
    to_playwright(page, DISMISS).click()
    expect(to_playwright(page, SEE_LINK)).to_have_count(0)
    ui_actions.quiesce(page)
    assert _seen(db_path) == SEEN_AFTER
    _load(page, base_url)
    expect(to_playwright(page, SEE_LINK)).to_have_count(0)


def test_menu_row_opens_the_dialog_after_seen_without_new_tags(
    page: Page, upgraded: tuple[str, Path]
) -> None:
    base_url, db_path = upgraded
    _load(page, base_url)
    to_playwright(page, DISMISS).click()
    expect(to_playwright(page, SEE_LINK)).to_have_count(0)
    ui_actions.quiesce(page)
    assert _seen(db_path) == SEEN_AFTER

    to_playwright(page, MENU_BUTTON).click()
    to_playwright(page, MENU_ROW).click()
    dialog = to_playwright(page, DIALOG)
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("Ledger filters")
    expect(dialog).not_to_contain_text("NEW")
    assert _seen(db_path) == SEEN_AFTER


def test_show_me_lands_on_the_tour_page_with_the_card(
    page: Page, upgraded: tuple[str, Path]
) -> None:
    base_url, _db_path = upgraded
    _load(page, base_url)
    _open_dialog_from_banner(page)
    to_playwright(page, SHOW_ME).click()
    page.wait_for_url("**/ledger?tour=1*")
    assert "tour=1" in page.url
    expect(to_playwright(page, GUIDE_CARD)).to_have_attribute("data-guide-step", "ledger_tour")
    expect(to_playwright(page, DIALOG)).to_have_count(0)
    expect(to_playwright(page, SEE_LINK)).to_have_count(0)


def _login_new_user(browser: Browser, base_url: str) -> Page:
    context = browser.new_context()
    context.request.get(f"{base_url}/healthz")
    token = next(c["value"] for c in context.cookies() if c["name"] == CSRF_DEV_COOKIE_NAME)
    login = context.request.post(
        f"{base_url}/auth/login",
        form={
            "email": NEW_USER_EMAIL,
            "password": TEST_PASSWORD,
            "next": "/today",
            CSRF_FORM_FIELD: token,
        },
        headers={"Origin": base_url},
        max_redirects=0,
    )
    assert login.status == 303, f"new user login failed: {login.status}"
    return context.new_page()


def test_a_user_created_on_this_version_sees_no_banner(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    conn = get_connection(_settings(db_path))
    try:
        seed_login_user(conn, user_id=2, email=NEW_USER_EMAIL)
        whats_new_svc.baseline(conn, 2, RELEASE)
        preferences_svc.acknowledge_welcome(conn, 2)
        conn.commit()
    finally:
        conn.close()
    assert _seen(db_path, 2) == SEEN_AFTER
    browser = page.context.browser
    assert browser is not None
    fresh = _login_new_user(browser, base_url)
    try:
        _load(fresh, base_url)
        expect(to_playwright(fresh, by_id("main"))).to_be_visible()
        expect(to_playwright(fresh, SEE_LINK)).to_have_count(0)
        assert _seen(db_path, 2) == SEEN_AFTER
    finally:
        fresh.context.close()


@pytest.mark.parametrize("whats_new_version", ["dev"])
def test_a_dev_build_shows_no_banner_and_no_menu_row(
    page: Page, live_server: tuple[str, Path], whats_new_version: str
) -> None:
    base_url, _db_path = live_server
    _load(page, base_url)
    expect(to_playwright(page, SEE_LINK)).to_have_count(0)
    to_playwright(page, MENU_BUTTON).click()
    expect(to_playwright(page, by_id("help-menu"))).to_be_visible()
    expect(to_playwright(page, MENU_ROW)).to_have_count(0)


def test_keyboard_banner_takes_no_focus_and_the_dialog_traps_tab_and_escape_returns(
    page: Page, upgraded: tuple[str, Path]
) -> None:
    base_url, db_path = upgraded
    _load(page, base_url)
    expect(to_playwright(page, SEE_LINK)).to_be_visible()
    assert not _focus_in(page, "#flash-region")  # the banner never takes focus on load

    link = to_playwright(page, SEE_LINK)
    link.focus()
    page.keyboard.press("Enter")
    expect(to_playwright(page, DIALOG)).to_be_visible()
    for _ in range(8):
        page.keyboard.press("Tab")
        assert _focus_in(page, "#modal-root"), "Tab left the dialog"
    for _ in range(3):
        page.keyboard.press("Shift+Tab")
        assert _focus_in(page, "#modal-root"), "Shift+Tab left the dialog"

    page.keyboard.press("Escape")
    expect(to_playwright(page, DIALOG)).to_have_count(0)
    ui_actions.quiesce(page)
    assert _seen(db_path) == SEEN_AFTER  # Esc counts as seen
    # focus returns to the opener: the banner stays until a reload, so its link holds focus again
    expect(to_playwright(page, SEE_LINK)).to_be_focused()
