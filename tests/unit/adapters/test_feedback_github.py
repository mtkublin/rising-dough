"""GitHub feedback sink against ``httpx.MockTransport`` (T-FB15a, ADR-0182)."""

from __future__ import annotations

import base64
import json
import logging

import httpx
import pytest
from pydantic import SecretStr

from budget_planner.adapters.feedback.github import GitHubFeedbackSink
from budget_planner.domain.ports import FeedbackIssue, IssueRef, SinkUnavailableError

PAT_VALUE = "ghp_SECRETTOKEN123"
ISSUE = FeedbackIssue(title="T", body="B", labels=("user-report", "needs-triage"), issue_type="Bug")


def _sink(transport: httpx.MockTransport | None = None) -> GitHubFeedbackSink:
    return GitHubFeedbackSink(token=SecretStr(PAT_VALUE), transport=transport)


def test_file_report_exact_request_and_ref() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(
            201, json={"number": 7, "html_url": "https://github.com/o/r/issues/7"}
        )

    ref = _sink(httpx.MockTransport(handler)).file_report(ISSUE)
    assert ref == IssueRef(number=7, url="https://github.com/o/r/issues/7")
    (req,) = seen
    assert req.method == "POST"
    assert str(req.url) == "https://api.github.com/repos/mtkublin/rising-dough/issues"
    assert req.headers["authorization"] == f"Bearer {PAT_VALUE}"
    assert req.headers["accept"] == "application/vnd.github+json"
    assert json.loads(req.content) == {
        "title": "T",
        "body": "B",
        "labels": ["user-report", "needs-triage"],
        "type": "Bug",
    }


def test_store_snapshot_commits_to_branch() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(201, json={"content": {"html_url": "https://github.com/o/r/blob/x"}})

    url = _sink(httpx.MockTransport(handler)).store_snapshot("abc-1", "<p>é</p>")
    assert url == "https://github.com/o/r/blob/x"
    (req,) = seen
    assert req.method == "PUT"
    assert req.url.path == "/repos/mtkublin/rising-dough/contents/snapshots/abc-1.html"
    assert req.headers["authorization"] == f"Bearer {PAT_VALUE}"
    body = json.loads(req.content)
    assert body["branch"] == "feedback-snapshots"
    assert base64.b64decode(body["content"]).decode() == "<p>é</p>"
    assert body["message"] == "feedback snapshot abc-1"


def test_snapshot_rejects_path_traversal_id() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    with pytest.raises(SinkUnavailableError):
        _sink(httpx.MockTransport(handler)).store_snapshot("../x", "h")


def test_note_snapshot_failed_edits_issue() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json={"body": "orig"})

    _sink(httpx.MockTransport(handler)).note_snapshot_failed(IssueRef(number=7, url=""))
    assert [r.method for r in seen] == ["GET", "PATCH"]
    assert seen[1].url.path == "/repos/mtkublin/rising-dough/issues/7"
    assert json.loads(seen[1].content) == {"body": "orig\n\npage could not be attached"}


@pytest.mark.parametrize("status", [401, 403, 429, 500, 503])
def test_error_status_maps_to_unavailable_without_token(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"message": PAT_VALUE})

    caplog.set_level(logging.DEBUG)
    with pytest.raises(SinkUnavailableError) as err:
        _sink(httpx.MockTransport(handler)).file_report(ISSUE)
    assert str(err.value) == f"feedback tracker refused the call ({status})"
    assert PAT_VALUE not in caplog.text
    assert "B" not in [r.getMessage() for r in caplog.records]


@pytest.mark.parametrize("exc", [httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError])
def test_timeouts_and_transport_errors_map_to_unavailable(
    exc: type[httpx.HTTPError], caplog: pytest.LogCaptureFixture
) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise exc(f"boom {PAT_VALUE}")

    caplog.set_level(logging.DEBUG)
    with pytest.raises(SinkUnavailableError) as err:
        _sink(httpx.MockTransport(handler)).store_snapshot("r1", "h")
    assert str(err.value) == "feedback tracker unreachable"
    assert PAT_VALUE not in caplog.text
    assert err.value.__cause__ is None


def test_repr_hides_token() -> None:
    assert PAT_VALUE not in repr(_sink())


def test_find_reports_is_deferred_to_t_fb15b() -> None:
    assert _sink().find_reports("m") == []
