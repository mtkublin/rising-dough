"""No-op ``FeedbackSink``: the adapter while ``BUDGET_FEEDBACK_ENABLED`` is off (T-FB14).

Nothing leaves the host and nothing is recorded; the report text is never logged.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from budget_planner.domain.feedback_issue import SNAPSHOT_FAILED_NOTE
from budget_planner.domain.ports import FeedbackIssue, IssueRef, IssueSummary, PostedParts

logger = logging.getLogger(__name__)

NOOP_ISSUE_REF: Final = IssueRef(number=0, url="")


@dataclass(frozen=True, slots=True)
class NoopFeedbackSink:
    """Drops every report and returns a fixed reference."""

    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        logger.info("feedback.noop: dropped %s (sink disabled)", type(issue).__name__)
        return NOOP_ISSUE_REF

    def post_snapshot_parts(self, ref: IssueRef, parts: Sequence[str]) -> PostedParts:
        logger.info(
            "feedback.noop: dropped %d snapshot part(s) for issue %d (sink disabled)",
            len(parts),
            ref.number,
        )
        return PostedParts(url="", comment_ids=())

    def delete_snapshot_parts(self, comment_ids: Sequence[str]) -> None:
        logger.info("feedback.noop: no delete of %d comment(s) (sink disabled)", len(comment_ids))

    def update_issue_body(self, ref: IssueRef, body: str) -> None:
        logger.info(
            "feedback.noop: no body edit (%d chars) for issue %d (sink disabled)",
            len(body),
            ref.number,
        )

    def note_snapshot_failed(self, ref: IssueRef, note: str = SNAPSHOT_FAILED_NOTE) -> None:
        logger.info(
            "feedback.noop: no note (%d chars) for issue %d (sink disabled)", len(note), ref.number
        )

    def find_reports(self, marker: str) -> list[IssueSummary]:
        logger.info("feedback.noop: no lookup for %s (sink disabled)", type(marker).__name__)
        return []
