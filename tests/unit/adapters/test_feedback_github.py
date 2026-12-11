"""GitHub feedback sink against ``httpx.MockTransport`` (T-FB15a, ADR-0182)."""

from __future__ import annotations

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


REF = IssueRef(number=7, url="https://github.com/o/r/issues/7")
COMMENTS = "/repos/mtkublin/rising-dough/issues/7/comments"


def test_post_snapshot_parts_posts_each_part_in_order_and_returns_first_url() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        n = len(seen)
        return httpx.Response(
            201,
            json={"id": 100 + n, "html_url": f"https://github.com/o/r/issues/7#issuecomment-{n}"},
        )

    posted = _sink(httpx.MockTransport(handler)).post_snapshot_parts(REF, ["part one", "part two"])
    assert posted.url == "https://github.com/o/r/issues/7#issuecomment-1"
    assert posted.comment_ids == ("101", "102")
    assert [(r.method, r.url.path) for r in seen] == [("POST", COMMENTS)] * 2
    assert [json.loads(r.content) for r in seen] == [{"body": "part one"}, {"body": "part two"}]
    assert all(r.headers["authorization"] == f"Bearer {PAT_VALUE}" for r in seen)


@pytest.mark.parametrize("status", [403, 422])
def test_a_failing_part_deletes_the_posted_parts(status: int) -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.method == "DELETE":
            return httpx.Response(204)
        if len([r for r in seen if r.method == "POST"]) == 3:
            return httpx.Response(status, json={"message": "no"})
        n = len(seen)
        return httpx.Response(201, json={"id": 100 + n, "html_url": f"u{n}"})

    with pytest.raises(SinkUnavailableError) as err:
        _sink(httpx.MockTransport(handler)).post_snapshot_parts(REF, ["a", "b", "c"])
    assert str(err.value) == f"feedback tracker refused the call ({status})"
    assert [(r.method, r.url.path) for r in seen] == [
        ("POST", COMMENTS),
        ("POST", COMMENTS),
        ("POST", COMMENTS),
        ("DELETE", "/repos/mtkublin/rising-dough/issues/comments/101"),
        ("DELETE", "/repos/mtkublin/rising-dough/issues/comments/102"),
    ]


def test_a_failed_delete_does_not_hide_the_original_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "DELETE":
            return httpx.Response(500)
        if json.loads(req.content)["body"] == "b":
            return httpx.Response(422)
        return httpx.Response(201, json={"id": 1, "html_url": "u"})

    with pytest.raises(SinkUnavailableError) as err:
        _sink(httpx.MockTransport(handler)).post_snapshot_parts(REF, ["a", "b"])
    assert str(err.value) == "feedback tracker refused the call (422)"
    assert "could not delete a snapshot part" in caplog.text


def test_update_issue_body_patches_the_body() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json={"number": 7})

    _sink(httpx.MockTransport(handler)).update_issue_body(REF, "new body")
    (req,) = seen
    assert (req.method, req.url.path) == ("PATCH", "/repos/mtkublin/rising-dough/issues/7")
    assert json.loads(req.content) == {"body": "new body"}


def test_note_snapshot_failed_edits_issue() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json={"body": "orig"})

    _sink(httpx.MockTransport(handler)).note_snapshot_failed(IssueRef(number=7, url=""))
    assert [r.method for r in seen] == ["GET", "PATCH"]
    assert seen[1].url.path == "/repos/mtkublin/rising-dough/issues/7"
    assert json.loads(seen[1].content) == {"body": "orig\n\npage could not be attached"}

    seen.clear()
    _sink(httpx.MockTransport(handler)).note_snapshot_failed(
        IssueRef(number=7, url=""), "page could not be attached: the page was too large"
    )
    assert json.loads(seen[1].content) == {
        "body": "orig\n\npage could not be attached: the page was too large"
    }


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
        _sink(httpx.MockTransport(handler)).post_snapshot_parts(REF, ["h"])
    assert str(err.value) == "feedback tracker unreachable"
    assert PAT_VALUE not in caplog.text
    assert err.value.__cause__ is None


def test_repr_hides_token() -> None:
    assert PAT_VALUE not in repr(_sink())


HEX = "ab" * 32
MARKER = f"<!-- rd-reporter:{HEX} -->"


def _node(number: int, **over: object) -> dict[str, object]:
    node: dict[str, object] = {
        "number": number,
        "url": f"https://github.com/mtkublin/rising-dough/issues/{number}",
        "title": f"T{number}",
        "body": f"details\n\n{MARKER}\n",
        "state": "OPEN",
        "stateReason": None,
        "createdAt": "2026-12-01T10:00:00Z",
        "issueType": {"name": "Bug"},
        "labels": {"nodes": [{"name": "user-report"}, {"name": "area:dashboard"}]},
        "comments": {"nodes": []},
        "projectItems": {"nodes": [{"fieldValueByName": {"name": "In progress"}}]},
    }
    node.update(over)
    return node


def _search(nodes: list[dict[str, object]], seen: list[httpx.Request]) -> httpx.MockTransport:
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json={"data": {"search": {"nodes": nodes}}})

    return httpx.MockTransport(handler)


def test_find_reports_query_and_mapping() -> None:
    seen: list[httpx.Request] = []
    closed = _node(
        9,
        state="CLOSED",
        stateReason="NOT_PLANNED",
        issueType=None,
        labels={"nodes": [{"name": "user-report"}]},
        projectItems={"nodes": []},
        comments={
            "nodes": [
                {"body": "user-note: later", "createdAt": "2026-12-03T00:00:00Z"},
                {"body": "internal", "createdAt": "2026-12-04T00:00:00Z"},
            ]
        },
    )
    foreign = _node(11, body="someone else")
    out = _sink(_search([_node(7), closed, foreign], seen)).find_reports(MARKER)
    (req,) = seen
    assert req.method == "POST"
    assert str(req.url) == "https://api.github.com/graphql"
    assert req.headers["authorization"] == f"Bearer {PAT_VALUE}"
    sent = json.loads(req.content)
    assert sent["variables"] == {
        "q": f"repo:mtkublin/rising-dough is:issue label:user-report in:body {HEX}",
        "n": 100,
        "c": 20,
    }
    assert [i.number for i in out] == [7, 9]
    first, second = out
    assert (first.url, first.title, first.state, first.created_at) == (
        "https://github.com/mtkublin/rising-dough/issues/7",
        "T7",
        "open",
        "2026-12-01T10:00:00Z",
    )
    assert (first.issue_type, first.location, first.state_reason) == ("Bug", "dashboard", None)
    assert first.project_status == "In progress"
    assert first.comments == ()
    assert (second.state, second.state_reason, second.issue_type, second.location) == (
        "closed",
        "not_planned",
        None,
        None,
    )
    assert second.project_status is None
    assert [(c.created_at, c.body) for c in second.comments] == [
        ("2026-12-03T00:00:00Z", "user-note: later"),
        ("2026-12-04T00:00:00Z", "internal"),
    ]


def test_find_reports_empty() -> None:
    assert _sink(_search([], [])).find_reports(MARKER) == []


def test_find_reports_rejects_malformed_marker_without_a_call() -> None:
    seen: list[httpx.Request] = []
    with pytest.raises(SinkUnavailableError):
        _sink(_search([], seen)).find_reports("not a marker")
    assert seen == []


@pytest.mark.parametrize("status", [403, 429, 422, 500])
def test_find_reports_refusals_map_to_unavailable(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers={"x-ratelimit-reset": "1"}, text=PAT_VALUE)

    with pytest.raises(SinkUnavailableError) as exc:
        _sink(httpx.MockTransport(handler)).find_reports(MARKER)
    assert PAT_VALUE not in str(exc.value)
    assert PAT_VALUE not in caplog.text


@pytest.mark.parametrize(
    "payload", [{"errors": [{"message": "x"}]}, {"data": None}, {"data": {"search": {}}}]
)
def test_find_reports_graphql_errors_and_bad_shape(payload: dict[str, object]) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with pytest.raises(SinkUnavailableError):
        _sink(httpx.MockTransport(handler)).find_reports(MARKER)


def _answer(payload: dict[str, object]) -> httpx.MockTransport:
    return httpx.MockTransport(lambda _: httpx.Response(200, json=payload))


def test_find_reports_degrades_when_board_is_forbidden() -> None:
    node = _node(7, projectItems=None)
    forbidden = {
        "type": "FORBIDDEN",
        "path": ["search", "nodes", 0, "projectItems"],
        "message": "Resource not accessible by personal access token",
    }
    out = _sink(
        _answer({"data": {"search": {"nodes": [node]}}, "errors": [forbidden]})
    ).find_reports(MARKER)
    assert [(i.number, i.state, i.project_status) for i in out] == [(7, "open", None)]


def test_find_reports_search_path_error_is_unavailable() -> None:
    err = {"type": "FORBIDDEN", "path": ["search"], "message": "no"}
    with pytest.raises(SinkUnavailableError):
        _sink(_answer({"data": {"search": {"nodes": []}}, "errors": [err]})).find_reports(MARKER)


def test_find_reports_timeout_maps_to_unavailable() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=req)

    with pytest.raises(SinkUnavailableError):
        _sink(httpx.MockTransport(handler)).find_reports(MARKER)


def test_find_reports_fills_body_from_the_graphql_node() -> None:
    body = f"the details\n\n| field | value |\n\n{MARKER}\n"
    (only,) = _sink(_search([_node(7, body=body)], [])).find_reports(MARKER)
    assert only.body == body
