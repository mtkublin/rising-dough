"""``GET /settings/feedback``: the Your reports list (T-FB24a, ADR-0182, spec feedback.md)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from pydantic import SecretStr

from budget_planner.config import Settings
from budget_planner.domain.feedback_issue import reporter_marker
from budget_planner.domain.ports import FeedbackIssue, SinkUnavailableError
from budget_planner.services.feedback import FeedbackCache
from budget_planner.web.auth_cookies import session_cookie_name
from tests.auth_support import issue_session, seed_login_user
from tests.contract.conftest import covers
from tests.fakes.feedback_sink import RecordingFeedbackSink
from tests.ui_map import _html, settings as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db

MARKER_KEY = "contract-marker-key"  # pragma: allowlist secret


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{(tmp_path / 'web.sqlite').as_posix()}",
        feedback_marker_key=SecretStr(MARKER_KEY),
    )


def _issue(user_id: int, title: str) -> FeedbackIssue:
    return FeedbackIssue(
        title=title,
        body="body",
        labels=("user-report",),
        issue_type="Bug",
        marker=reporter_marker(user_id, MARKER_KEY),
    )


@pytest.fixture
def sink(client: TestClient) -> RecordingFeedbackSink:
    recording = RecordingFeedbackSink()
    client.app.state.feedback_sink = recording  # type: ignore[attr-defined]
    client.app.state.feedback_cache = FeedbackCache()  # type: ignore[attr-defined]
    return recording


def _names(html: str) -> list[str]:
    return [_html.accessible_name(el) for el in _html.resolve(html, ui.report_row)]


def _titles(html: str) -> list[str]:
    """Row names are "<type> <title> <type> <status> →" (phone meta line is hidden from AT)."""
    return [n.removeprefix("bug report ").split(" bug report ")[0] for n in _names(html)]


@covers("GET /settings/feedback")
def test_three_reports_newest_first_for_a_only(
    client: TestClient, sink: RecordingFeedbackSink, db: sqlite3.Connection
) -> None:
    sink.file_report(_issue(1, "first"))
    sink.file_report(_issue(2, "other user"))
    sink.file_report(_issue(1, "second"))
    sink.file_report(_issue(1, "third"))
    r = client.get("/settings/feedback")
    assert r.status_code == 200
    assert BeautifulSoup(r.text, "html.parser").html["data-view"] == "settings.feedback"  # type: ignore[index]
    assert _titles(r.text) == ["third", "second", "first"]
    assert "3 · newest first" in _html.page_text(r.text)
    assert "other user" not in r.text
    assert _html.exists(r.text, ui.settings_tab("Feedback"))
    assert all("○ received" in n for n in _names(r.text))

    seed_login_user(db, user_id=2, email="b@example.test")
    token = issue_session(db, user_id=2)
    other = TestClient(client.app, base_url="https://testserver")
    other.cookies.set(session_cookie_name(client.app.state.settings), token)  # type: ignore[attr-defined]
    b = other.get("/settings/feedback")
    assert _titles(b.text) == ["other user"]
    assert "1 · newest first" in _html.page_text(b.text)


@covers("GET /settings/feedback")
def test_empty_state(client: TestClient, sink: RecordingFeedbackSink) -> None:
    r = client.get("/settings/feedback")
    assert r.status_code == 200
    assert "Nothing reported yet." in _html.page_text(r.text)
    assert _html.exists(r.text, ui.send_feedback)


@covers("GET /settings/feedback")
def test_unavailable_state_is_still_200(client: TestClient) -> None:
    class Down(RecordingFeedbackSink):
        def find_reports(self, marker: str):  # type: ignore[no-untyped-def]  # fake
            raise SinkUnavailableError

    client.app.state.feedback_sink = Down()  # type: ignore[attr-defined]
    client.app.state.feedback_cache = FeedbackCache()  # type: ignore[attr-defined]
    r = client.get("/settings/feedback")
    assert r.status_code == 200
    assert (
        "Can\u2019t reach GitHub right now, so your reports can\u2019t be shown."
        in _html.text_of(r.text, ui.reports_alert)
    )
    assert _html.exists(r.text, ui.try_again)
    assert _html.exists(r.text, ui.send_feedback)
