"""``GET /settings/feedback``: the Your reports list (T-FB24a, ADR-0182, spec feedback.md)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from pydantic import SecretStr

from budget_planner.config import Settings
from budget_planner.domain.feedback_issue import IssueComment, reporter_marker
from budget_planner.domain.ports import (
    FeedbackIssue,
    IssueSummary,
    SinkUnavailableError,
)
from budget_planner.services.feedback import FeedbackCache
from budget_planner.web.auth_cookies import session_cookie_name
from tests.auth_support import issue_session, seed_login_user
from tests.contract.conftest import covers
from tests.fakes.feedback_sink import RecordingFeedbackSink
from tests.ui_map import _html, rd_shell, settings as ui
from tests.ui_map.locator import role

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
    client.app.state.feedback_sink = recording  # type: ignore[attr-defined]  # app.state is untyped
    client.app.state.feedback_cache = FeedbackCache()  # type: ignore[attr-defined]  # app.state is untyped
    return recording


def _names(html: str) -> list[str]:
    return [_html.accessible_name(el) for el in _html.resolve(html, ui.report_row)]


def _titles(html: str) -> list[str]:
    """Row names are "<type> <title> <type> <status> →" (phone meta line is hidden from AT)."""
    return [n.removeprefix("bug report ").split(" bug report ")[0] for n in _names(html)]


@covers("GET /settings/feedback")
def test_header_settings_link_is_current(client: TestClient) -> None:
    r = client.get("/settings/feedback")
    opened = rd_shell.with_menu_open(r.text)  # the menu opened
    assert _html.resolve_one(opened, rd_shell.settings_link).get("aria-current") == "page"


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
    assert BeautifulSoup(r.text, "html.parser").html["data-view"] == "settings.feedback"  # type: ignore[index]  # bs4 Tag lookup is untyped
    assert _titles(r.text) == ["third", "second", "first"]
    assert "3 · newest first" in _html.page_text(r.text)
    assert "other user" not in r.text
    assert _html.exists(r.text, ui.settings_tab("Feedback"))
    assert all("○ received" in n for n in _names(r.text))

    seed_login_user(db, user_id=2, email="b@example.test")
    token = issue_session(db, user_id=2)
    other = TestClient(client.app, base_url="https://testserver")
    other.cookies.set(session_cookie_name(client.app.state.settings), token)  # type: ignore[attr-defined]  # app.state is untyped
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

    client.app.state.feedback_sink = Down()  # type: ignore[attr-defined]  # app.state is untyped
    client.app.state.feedback_cache = FeedbackCache()  # type: ignore[attr-defined]  # app.state is untyped
    r = client.get("/settings/feedback")
    assert r.status_code == 200
    assert (
        "Can\u2019t reach GitHub right now, so your reports can\u2019t be shown."
        in _html.text_of(r.text, ui.reports_alert)
    )
    assert _html.exists(r.text, ui.try_again)
    assert _html.exists(r.text, ui.send_feedback)


DETAILS = "I deleted the takeaway. The row went away, but the day total did not change."
BODY = (
    f"{DETAILS}\n\n| field | value |\n| --- | --- |\n| where | ledger \u00b7 actual |\n"
    "| page | [page snapshot](https://example.invalid/snapshots/x) |\n\n<!-- marker -->\n"
)


class _Filed(RecordingFeedbackSink):
    """Reports with the fields the real tracker returns, for the owner of marker 1 (user 1)."""

    def find_reports(self, marker: str) -> list[IssueSummary]:
        if marker != reporter_marker(1, MARKER_KEY):
            return []
        return [
            IssueSummary(
                number=7,
                url="https://example.invalid/issues/7",
                title="Day total stays the same",
                state="closed",
                state_reason="completed",
                created_at="2026-11-20T13:03:00Z",
                issue_type="Bug",
                location="ledger.actual",
                body=BODY,
                comments=(
                    IssueComment(
                        created_at="2026-12-01T10:00:00Z", body="user-note: Fixed in 2.15.0."
                    ),
                ),
            ),
            IssueSummary(
                number=9,
                url="https://example.invalid/issues/9",
                title="A weekly e-mail summary",
                state="closed",
                state_reason="not_planned",
                created_at="2026-11-10T09:00:00Z",
                issue_type="Feature",
                location="today",
                body="Please send a weekly summary.",
                comments=(
                    IssueComment(
                        created_at="2026-11-11T10:00:00Z",
                        body="user-note: Rising Dough doesn\u2019t send e-mail.",
                    ),
                ),
            ),
        ]


@pytest.fixture
def filed(client: TestClient) -> None:
    client.app.state.feedback_sink = _Filed()  # type: ignore[attr-defined]  # app.state is untyped
    client.app.state.feedback_cache = FeedbackCache()  # type: ignore[attr-defined]  # app.state is untyped


@covers("GET /settings/feedback")
def test_list_shows_the_note_and_the_wont_do_status(client: TestClient, filed: None) -> None:
    r = client.get("/settings/feedback")
    names = _names(r.text)
    assert len(names) == 2
    assert "\u2715 won't do" in names[0]
    assert "Rising Dough doesn\u2019t send e-mail." in names[0]
    assert "\u25cf done" in names[1]
    assert "Fixed in 2.15.0." in names[1]
    assert "20 NOV" in _html.page_text(r.text)
    row = _html.resolve(r.text, ui.report_row)[0]
    assert row["href"] == "/settings/feedback/9"
    assert row["hx-get"] == "/settings/feedback/9"
    assert row["hx-target"] == "#modal-root"


@covers("GET /settings/feedback/{issue}")
def test_detail_of_own_report(client: TestClient, filed: None) -> None:
    r = client.get("/settings/feedback/7", headers={"HX-Request": "true"})
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    dialog = _html.resolve_one(r.text, ui.report_dialog_any)
    assert _html.accessible_name(dialog) == "bug report \u00b7 20 nov"
    text = _html.page_text(r.text)
    assert "\u25cf done" in text
    assert "Fixed in 2.15.0." in text
    assert "Day total stays the same" in text
    assert "ledger \u00b7 actual" in text
    assert "20 nov 2026, 14:03" in text  # 13:03 UTC is 14:03 in Europe/Warsaw
    assert "\u25a3 page attached" in text
    assert DETAILS in text
    assert "snapshots/x" not in r.text
    assert not _html.exists(r.text, role("textbox"))
    assert not _html.exists(r.text, role("button", "save"))


@covers("GET /settings/feedback/{issue}")
def test_detail_without_page_and_with_wont_do(client: TestClient, filed: None) -> None:
    r = client.get("/settings/feedback/9")
    assert r.status_code == 200
    text = _html.page_text(r.text)
    assert "feature request \u00b7 10 nov" in text
    assert "today \u00b7 whole page" in text
    assert "\u2715 won't do" in text
    assert "page attached" not in text
    assert "Please send a weekly summary." in text


@covers("GET /settings/feedback/{issue}")
def test_detail_of_another_users_or_unknown_report_is_404(
    client: TestClient, filed: None, db: sqlite3.Connection
) -> None:
    assert client.get("/settings/feedback/8").status_code == 404
    seed_login_user(db, user_id=2, email="b@example.test")
    token = issue_session(db, user_id=2)
    other = TestClient(client.app, base_url="https://testserver")
    other.cookies.set(session_cookie_name(client.app.state.settings), token)  # type: ignore[attr-defined]  # app.state is untyped
    assert other.get("/settings/feedback/7").status_code == 404
