"""GitHub ``FeedbackSink``: files the issue, then commits the page snapshot (ADR-0182 §1, §8).

REST calls only, through an injectable ``httpx`` transport. Timeouts are 5 s connect and
10 s total. Every transport failure, timeout and non-2xx answer (401/403/429/5xx included)
becomes ``SinkUnavailableError`` with a fixed message: the token, the report text and the
response body never reach a log line or an exception. There is no retry and no queue.

``find_reports`` (T-FB15b) is one GraphQL search over the repo (the same index as REST
``search/issues``, but one call also returns the board column and the newest comments). It asks
for at most 100 issues and keeps only those whose body holds the exact marker.
"""

from __future__ import annotations

import base64
import logging
import re
from dataclasses import dataclass, field
from http import HTTPMethod, HTTPStatus
from typing import Final

import httpx
from pydantic import SecretStr

from budget_planner.domain.feedback_issue import MARKER_PREFIX, IssueComment
from budget_planner.domain.ports import FeedbackIssue, IssueRef, IssueSummary, SinkUnavailableError

logger = logging.getLogger(__name__)

API_ROOT: Final = "https://api.github.com"
DEFAULT_REPO: Final = "mtkublin/rising-dough"
SNAPSHOT_BRANCH: Final = "feedback-snapshots"
API_VERSION: Final = "2022-11-28"
TIMEOUT: Final = httpx.Timeout(10.0, connect=5.0)
SNAPSHOT_FAILED_NOTE: Final = "page could not be attached"
_REPORT_ID: Final = re.compile(r"[A-Za-z0-9_-]{1,64}")
_UNEXPECTED: Final = "feedback tracker answered unexpectedly"
GRAPHQL_URL: Final = f"{API_ROOT}/graphql"
MAX_RESULTS: Final = 100
COMMENTS_PER_ISSUE: Final = 20
_MARKER_HEX: Final = re.compile(rf"<!-- {re.escape(MARKER_PREFIX)}([0-9a-f]{{64}}) -->")
_AREA_PREFIX: Final = "area:"
_SEARCH_QUERY: Final = """
query($q: String!, $n: Int!, $c: Int!) {
  search(query: $q, type: ISSUE, first: $n) {
    nodes {
      ... on Issue {
        number url title body state stateReason createdAt
        issueType { name }
        labels(first: 20) { nodes { name } }
        comments(last: $c) { nodes { body createdAt } }
        projectItems(first: 1) {
          nodes { fieldValueByName(name: "Status") {
            ... on ProjectV2ItemFieldSingleSelectValue { name } } }
        }
      }
    }
  }
}
"""


@dataclass(frozen=True, slots=True)
class GitHubFeedbackSink:
    """``FeedbackSink`` backed by the GitHub REST API."""

    token: SecretStr = field(repr=False)
    repo: str = DEFAULT_REPO
    transport: httpx.BaseTransport | None = field(default=None, repr=False)

    def __repr__(self) -> str:
        return "GitHubFeedbackSink(<redacted>)"

    def _call(
        self, method: HTTPMethod, path: str, payload: dict[str, object] | None = None
    ) -> dict[str, object]:
        return self._request(method, f"{API_ROOT}/repos/{self.repo}{path}", payload)

    def _request(
        self, method: HTTPMethod, url: str, payload: dict[str, object] | None
    ) -> dict[str, object]:
        headers = {
            "Authorization": f"Bearer {self.token.get_secret_value()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
        }
        try:
            with httpx.Client(
                timeout=TIMEOUT, follow_redirects=False, transport=self.transport
            ) as client:
                response = client.request(method, url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            # Exception text can embed the request; log the type only.
            logger.warning("feedback.github: transport failure %s", type(exc).__name__)
            raise SinkUnavailableError("feedback tracker unreachable") from None
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            logger.warning("feedback.github: %s status=%s", method.value, response.status_code)
            raise SinkUnavailableError(
                f"feedback tracker refused the call ({response.status_code})"
            )
        try:
            data = response.json()
        except ValueError:
            raise SinkUnavailableError(_UNEXPECTED) from None
        if not isinstance(data, dict):
            raise SinkUnavailableError(_UNEXPECTED)
        return data

    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        payload: dict[str, object] = {
            "title": issue.title,
            "body": issue.body,
            "labels": list(issue.labels),
        }
        if issue.issue_type:
            payload["type"] = issue.issue_type
        data = self._call(HTTPMethod.POST, "/issues", payload)
        try:
            return IssueRef(number=int(str(data["number"])), url=str(data["html_url"]))
        except (KeyError, ValueError):
            raise SinkUnavailableError(_UNEXPECTED) from None

    def store_snapshot(self, report_id: str, html: str) -> str:
        if not _REPORT_ID.fullmatch(report_id):
            raise SinkUnavailableError("invalid report id")
        data = self._call(
            HTTPMethod.PUT,
            f"/contents/snapshots/{report_id}.html",
            {
                "message": f"feedback snapshot {report_id}",
                "content": base64.b64encode(html.encode()).decode("ascii"),
                "branch": SNAPSHOT_BRANCH,
            },
        )
        content = data.get("content")
        if not isinstance(content, dict) or "html_url" not in content:
            raise SinkUnavailableError(_UNEXPECTED)
        return str(content["html_url"])

    def note_snapshot_failed(self, ref: IssueRef) -> None:
        """Edit the filed issue to say the page could not be attached (ADR-0182 §8)."""
        current = self._call(HTTPMethod.GET, f"/issues/{ref.number}")
        body = str(current.get("body") or "")
        self._call(
            HTTPMethod.PATCH, f"/issues/{ref.number}", {"body": f"{body}\n\n{SNAPSHOT_FAILED_NOTE}"}
        )

    def find_reports(self, marker: str) -> list[IssueSummary]:
        match = _MARKER_HEX.fullmatch(marker)
        if match is None:
            raise SinkUnavailableError("invalid reporter marker")
        search = f"repo:{self.repo} is:issue label:user-report in:body {match.group(1)}"
        data = self._request(
            HTTPMethod.POST,
            GRAPHQL_URL,
            {
                "query": _SEARCH_QUERY,
                "variables": {"q": search, "n": MAX_RESULTS, "c": COMMENTS_PER_ISSUE},
            },
        )
        if data.get("errors"):
            if not _only_board_errors(data):
                logger.warning("feedback.github: search answered with errors")
                raise SinkUnavailableError(_UNEXPECTED)
            # The token has no Projects permission: statuses fall back to the issue state.
            logger.info("feedback.github: board column unavailable")
        try:
            nodes = data["data"]["search"]["nodes"]  # type: ignore[index]  # shape errors caught below
            return [_summary(n) for n in nodes if marker in str(n.get("body") or "")]
        except (KeyError, TypeError, ValueError, AttributeError):
            raise SinkUnavailableError(_UNEXPECTED) from None


def _only_board_errors(data: dict[str, object]) -> bool:
    """True when every GraphQL error sits on a ``projectItems`` path and search data is present."""
    errors = data.get("errors")
    payload = data.get("data")
    if not isinstance(errors, list) or not isinstance(payload, dict):
        return False
    if not isinstance(payload.get("search"), dict):
        return False
    return all(
        isinstance(e, dict) and isinstance(e.get("path"), list) and "projectItems" in e["path"]
        for e in errors
    )


def _names(container: object) -> list[str]:
    nodes = container["nodes"] if isinstance(container, dict) else []
    return [str(n["name"]) for n in nodes if isinstance(n, dict) and "name" in n]


def _board_column(items: object) -> str | None:
    for item in items["nodes"] if isinstance(items, dict) else []:
        value = item.get("fieldValueByName") if isinstance(item, dict) else None
        if isinstance(value, dict) and value.get("name"):
            return str(value["name"])
    return None


def _summary(node: dict[str, object]) -> IssueSummary:
    labels = _names(node.get("labels"))
    location = next((x[len(_AREA_PREFIX) :] for x in labels if x.startswith(_AREA_PREFIX)), None)
    issue_type = node.get("issueType")
    reason = node.get("stateReason")
    comments = node.get("comments")
    return IssueSummary(
        number=int(str(node["number"])),
        url=str(node["url"]),
        title=str(node["title"]),
        state=str(node["state"]).lower(),
        created_at=str(node["createdAt"]),
        issue_type=str(issue_type["name"]) if isinstance(issue_type, dict) else None,
        location=location,
        state_reason=str(reason).lower() if reason else None,
        project_status=_board_column(node.get("projectItems")),
        body=str(node.get("body") or ""),
        comments=tuple(
            IssueComment(created_at=str(c["createdAt"]), body=str(c["body"]))
            for c in (comments["nodes"] if isinstance(comments, dict) else [])
        ),
    )
