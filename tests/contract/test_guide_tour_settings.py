"""Contract tests for the Settings page tours (#352, ADR-0192)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import cast

import pytest
from bs4 import BeautifulSoup
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from budget_planner.config import Settings
from budget_planner.domain.feedback_issue import reporter_marker
from budget_planner.domain.ports import FeedbackIssue
from budget_planner.services.feedback import FeedbackCache
from tests.contract.conftest import covers
from tests.fakes.feedback_sink import RecordingFeedbackSink
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # admin_client, client, db

PREFS = "/settings?tab=prefs"
FX = "/settings?tab=fx"
SECURITY = "/settings/security"
USERS = "/settings/users"
FEEDBACK = "/settings/feedback"
MARKER_KEY = "contract-marker-key"  # pragma: allowlist secret
CARD = by_id("guide-card")
TOUR_ROW = role("menuitem", "tour this page").inside(by_id("help-sheet"))
_TABLES = ("guide_state", "guide_steps", "audit_log", "users")

GUIDE_LINE = "{} Guide. Take the guide or one chapter again, or resume where you paused."
WORKSPACE = "Workspace. Base currency and timezone are set for the whole app."
PREFS_LINES = [
    "1 Theme. System follows your device; light or dark fixes it.",
    "2 Levi. Rename your starter, or hide it everywhere. Your data stays either way.",
    GUIDE_LINE.format(3),
    f"4 {WORKSPACE}",
]
PREFS_LINES_NO_STARTER = [PREFS_LINES[0], GUIDE_LINE.format(2), f"3 {WORKSPACE}"]
FX_LINES = [
    "1 Rates. Accounts in another currency count in your base currency at these rates.",
    "2 As of. Spending uses the rate from each entry's own day, so past periods don't shift.",
    "3 Refresh. Rates update by themselves once a day; nothing to do here.",
]
SECURITY_LINES = [
    "1 Password. Change it any time. Your other devices are signed out; this one stays signed in.",
    "2 Passkeys. Sign in with your face or fingerprint, no password. Add one on each device, "
    "like your phone.",
    "3 Sessions. Every device signed in. Sign one out if you don't recognise it.",
]
USERS_LINES = [
    "1 Add user. Makes the account now and shows a one-time password to hand over.",
    "2 Invite by email. Sends a link; they pick their own password.",
    "3 Role. Admins manage users; members don't see this page.",
    "4 The \u22ee menu. Edit name or role, reset a password, or delete a user. "
    "Each person's money stays their own.",
]
FEEDBACK_LINES = [
    "1 Send feedback. A bug or an idea, with a picture of the page if you like. "
    "Also in the \u22ee menu on every page.",
    "2 A report. Open it to see the replies.",
    "3 Status. Open, planned or fixed, kept up to date for you.",
]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{(tmp_path / 'web.sqlite').as_posix()}",
        feedback_marker_key=SecretStr(MARKER_KEY),
    )


def _snapshot(db: sqlite3.Connection) -> tuple[list[tuple[object, ...]], ...]:
    return tuple(
        [tuple(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()]  # noqa: S608  # fixed table names
        for t in _TABLES
    )


def _pins(body: str) -> dict[str, str]:
    """Slot number -> the element's tag name, for every `data-guide-pin` on the page."""
    soup = BeautifulSoup(body, "html.parser")
    return {
        str(el["data-guide-pin"]): el.name
        for el in soup.select("[data-guide-pin]")
        if el.find_parent("dialog") is None  # the overlays' slots are the overlay tours' (#599)
    }


def _lines(body: str) -> list[str]:
    soup = BeautifulSoup(body, "html.parser")
    return [" ".join(li.get_text(" ").split()) for li in soup.select("#guide-card ol li")]


def _sink(client: TestClient) -> RecordingFeedbackSink:
    recording = RecordingFeedbackSink()
    app = cast(FastAPI, client.app)
    app.state.feedback_sink = recording
    app.state.feedback_cache = FeedbackCache()
    return recording


def _report(user_id: int, title: str) -> FeedbackIssue:
    return FeedbackIssue(
        title=title,
        body="body",
        labels=("user-report",),
        issue_type="Bug",
        marker=reporter_marker(user_id, MARKER_KEY),
    )


def _hide_starter(client: TestClient) -> None:
    resp = client.post(
        "/settings/preferences/starter",
        data={"show_starter": "off", "starter_name": "Levi"},
        headers={"HX-Request": "true"},
    )
    assert resp.status_code == 200


@pytest.mark.parametrize(
    ("page", "step", "title", "lines"),
    [
        (PREFS, "settings_prefs", "Your preferences", PREFS_LINES),
        (FX, "settings_fx", "Other currencies", FX_LINES),
        (SECURITY, "settings_security", "Signing in safely", SECURITY_LINES),
        (USERS, "settings_users", "Who else uses it", USERS_LINES),
        (FEEDBACK, "settings_feedback", "Your reports", FEEDBACK_LINES),
    ],
)
@covers("GET /guide/tour")
def test_tour_card_has_the_exact_lines_and_writes_nothing(
    admin_client: TestClient,
    db: sqlite3.Connection,
    *,
    page: str,
    step: str,
    title: str,
    lines: list[str],
) -> None:
    before = _snapshot(db)
    resp = admin_client.get("/guide/tour", params={"page": page}, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    assert _html.exists(resp.text, CARD)
    assert f'data-guide-step="{step}"' in resp.text
    assert title in _html.all_text(resp.text, CARD)
    assert _lines(resp.text) == lines
    assert _snapshot(db) == before


@covers("GET /guide/tour")
def test_users_tour_is_not_offered_to_a_member(client: TestClient, db: sqlite3.Connection) -> None:
    before = _snapshot(db)
    assert client.get("/guide/tour", params={"page": USERS}).status_code == 404
    for page in (PREFS, FX, SECURITY, FEEDBACK):
        assert client.get("/guide/tour", params={"page": page}).status_code == 200
    assert _snapshot(db) == before


@covers("GET /guide/tour")
def test_hidden_starter_drops_its_line_and_renumbers(client: TestClient) -> None:
    _hide_starter(client)
    resp = client.get("/guide/tour", params={"page": PREFS})
    assert _lines(resp.text) == PREFS_LINES_NO_STARTER


@covers("GET /settings")
def test_prefs_page_slots_follow_the_starter(client: TestClient) -> None:
    body = client.get(PREFS).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "div", "2": "div", "3": "h2", "4": "dl"}
    _hide_starter(client)
    assert _pins(client.get(PREFS).text) == {"1": "div", "2": "h2", "3": "dl"}


@covers("GET /settings")
def test_fx_page_slots_with_and_without_rates(client: TestClient, db: sqlite3.Connection) -> None:
    empty = client.get(FX).text
    assert _html.exists(empty, TOUR_ROW)
    assert _pins(empty) == {"3": "p"}
    db.execute(
        "INSERT INTO fx_rates (date, from_ccy, to_ccy, rate) "
        "VALUES ('2026-01-05', 'EUR', 'PLN', '4.25')"
    )
    db.commit()
    assert _pins(client.get(FX).text) == {"1": "th", "2": "td"}


@covers("GET /settings/security")
def test_security_page_slots(client: TestClient) -> None:
    body = client.get(SECURITY).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "h2", "2": "h2", "3": "h2"}


@covers("GET /settings/users")
def test_users_page_slots_menu_sits_on_the_first_other_user(
    admin_client: TestClient, db: sqlite3.Connection
) -> None:
    body = admin_client.get(USERS).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "a", "2": "a", "3": "td"}  # only the admin: no row has a menu
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.commit()
    assert _pins(admin_client.get(USERS).text) == {"1": "a", "2": "a", "3": "td", "4": "td"}


@covers("GET /settings/feedback")
def test_feedback_page_slots_empty(client: TestClient) -> None:
    _sink(client)
    body = client.get(FEEDBACK).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "a"}


@covers("GET /settings/feedback")
def test_feedback_page_slots_with_reports_skip_other_users(client: TestClient) -> None:
    sink = _sink(client)
    sink.file_report(_report(1, "mine"))
    sink.file_report(_report(2, "theirs"))
    body = client.get(FEEDBACK).text
    assert "theirs" not in _html.page_text(body)
    assert _pins(body) == {"2": "a", "3": "span"}
