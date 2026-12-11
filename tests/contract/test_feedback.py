"""``POST /feedback``: files a report through the sink (T-FB19, ADR-0182, requirements 17)."""

from __future__ import annotations

import base64
import gzip
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from budget_planner.adapters.feedback.noop import NoopFeedbackSink
from budget_planner.config import Settings
from budget_planner.domain.feedback_issue import reporter_marker
from budget_planner.domain.limits import FEEDBACK_SNAPSHOT_MAX_RAW
from budget_planner.domain.ports import FeedbackIssue, IssueRef, SinkUnavailableError
from tests.auth_support import TEST_EMAIL
from tests.contract.conftest import covers
from tests.fakes.feedback_sink import RecordingFeedbackSink

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

MARKER_KEY = "contract-marker-key"  # pragma: allowlist secret
TOKEN = "ghp_contract_secret_token"  # noqa: S105  # pragma: allowlist secret
T0 = datetime(2026, 11, 3, 12, 0, 10, tzinfo=UTC)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{(tmp_path / 'web.sqlite').as_posix()}",
        feedback_marker_key=SecretStr(MARKER_KEY),
        app_version="9.8.7",
    )


@pytest.fixture
def sink(client: TestClient) -> RecordingFeedbackSink:
    recording = RecordingFeedbackSink()
    client.app.state.feedback_sink = recording  # type: ignore[attr-defined]
    client.app.state.rate_limit_clock = lambda: T0  # type: ignore[attr-defined]
    return recording


def _form(**over: str) -> dict[str, str]:
    base = {
        "title": "Budget bar stays put",
        "details": "After an edit the bar does not move.",
        "type": "bug",
        "location": "ledger.actual",
        "view": "ledger.actual",
        "path": "/ledger",
        "theme": "dark",
        "viewport": "1440x900",
        "browser": "Firefox 140",
        "locale": "en-GB",
        "time_zone": "Europe/Warsaw",
        "app_version": "evil-1.0",
    }
    base.update(over)
    return base


def _gz_b64(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode())).decode()


@covers("POST /feedback")
def test_valid_post_files_one_issue(client: TestClient, sink: RecordingFeedbackSink) -> None:
    r = client.post("/feedback", data=_form())
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"report_id", "issue", "type"}
    assert body["issue"] == 1
    assert body["type"] == "bug"
    assert len(sink.filed) == 1
    issue = sink.filed[0]
    assert issue.marker == reporter_marker(1, MARKER_KEY)
    assert issue.labels == ("user-report", "needs-triage", "area:ledger.actual")
    assert issue.issue_type == "Bug"
    assert TEST_EMAIL not in issue.body
    assert body["report_id"] in issue.body


@covers("POST /feedback")
def test_report_path_is_cut_at_query_and_hash(
    client: TestClient, sink: RecordingFeedbackSink
) -> None:
    client.post("/feedback", data=_form(path="/ledger?q=Takeaway#txn"))
    body = sink.filed[0].body
    assert "| path | `/ledger` |" in body
    assert "Takeaway" not in body


@covers("POST /feedback")
def test_app_version_is_the_servers(client: TestClient, sink: RecordingFeedbackSink) -> None:
    client.post("/feedback", data=_form())
    assert "9.8.7" in sink.filed[0].body
    assert "evil-1.0" not in sink.filed[0].body


@covers("POST /feedback")
def test_snapshot_is_stored_and_linked(client: TestClient, sink: RecordingFeedbackSink) -> None:
    r = client.post("/feedback", data=_form(snapshot=_gz_b64("<main><p>Hello 12</p></main>")))
    assert r.status_code == 201
    report_id = r.json()["report_id"]
    assert list(sink.comments) == [1]
    assert sink.comments[1][0].startswith(f"<!-- rd-snapshot:{report_id} part 1/1 sha256:")
    assert "https://example.invalid/issues/1#issuecomment-1" in sink.filed[0].body


@covers("POST /feedback")
def test_missing_title_is_422_and_sink_untouched(
    client: TestClient, sink: RecordingFeedbackSink
) -> None:
    r = client.post("/feedback", data=_form(title=""))
    assert r.status_code == 422
    assert r.json() == {"errors": {"title": "Add a short title."}}
    assert sink.filed == []


@covers("POST /feedback")
def test_oversize_snapshot_is_413_and_nothing_filed(
    client: TestClient, sink: RecordingFeedbackSink
) -> None:
    big = _gz_b64("a" * (FEEDBACK_SNAPSHOT_MAX_RAW + 1))
    r = client.post("/feedback", data=_form(snapshot=big))
    assert r.status_code == 413
    assert list(r.json()["errors"]) == ["snapshot"]
    assert sink.filed == []


@covers("POST /feedback")
def test_garbage_snapshot_is_422(client: TestClient, sink: RecordingFeedbackSink) -> None:
    r = client.post("/feedback", data=_form(snapshot="not base64 !!"))
    assert r.status_code == 422
    assert list(r.json()["errors"]) == ["snapshot"]
    assert sink.filed == []


@covers("POST /feedback")
def test_sixth_post_in_a_minute_is_429(client: TestClient, sink: RecordingFeedbackSink) -> None:
    for _ in range(5):
        assert client.post("/feedback", data=_form()).status_code == 201
    r = client.post("/feedback", data=_form())
    assert r.status_code == 429
    assert r.headers["Retry-After"] == "50"
    assert r.json() == {"errors": {"form": "Too many reports at once. Try again in a minute."}}
    assert len(sink.filed) == 5


class _DownSink(RecordingFeedbackSink):
    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        raise SinkUnavailableError(f"bad credentials {TOKEN}")


@covers("POST /feedback")
def test_sink_unavailable_is_503_without_token_details(client: TestClient) -> None:
    client.app.state.feedback_sink = _DownSink()  # type: ignore[attr-defined]
    r = client.post("/feedback", data=_form())
    assert r.status_code == 503
    assert TOKEN not in r.text
    assert "token" not in r.text.lower()


@covers("POST /feedback")
def test_missing_csrf_is_403(raw_client: TestClient) -> None:
    r = raw_client.post("/feedback", data=_form())
    assert r.status_code == 403


@covers("POST /feedback")
def test_anonymous_is_sent_to_login(anon_client: TestClient) -> None:
    r = anon_client.post("/feedback", data=_form(), follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("/auth/login")


@covers("POST /feedback")
def test_switch_off_answers_201_through_the_noop_sink(client: TestClient) -> None:
    assert isinstance(client.app.state.feedback_sink, NoopFeedbackSink)  # type: ignore[attr-defined]
    r = client.post("/feedback", data=_form())
    assert r.status_code == 201
    assert r.json()["issue"] == 0
