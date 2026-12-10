"""GitHub ``FeedbackSink``: files the issue, then commits the page snapshot (ADR-0182 §1, §8).

REST calls only, through an injectable ``httpx`` transport. Timeouts are 5 s connect and
10 s total. Every transport failure, timeout and non-2xx answer (401/403/429/5xx included)
becomes ``SinkUnavailableError`` with a fixed message: the token, the report text and the
response body never reach a log line or an exception. There is no retry and no queue.

``find_reports`` is T-FB15b and returns ``[]`` until then.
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
        headers = {
            "Authorization": f"Bearer {self.token.get_secret_value()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
        }
        try:
            with httpx.Client(
                timeout=TIMEOUT, follow_redirects=False, transport=self.transport
            ) as client:
                response = client.request(
                    method, f"{API_ROOT}/repos/{self.repo}{path}", json=payload, headers=headers
                )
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
        # T-FB15b implements the marker search; nothing is looked up before then.
        logger.info("feedback.github: find_reports not implemented (%d)", len(marker))
        return []
