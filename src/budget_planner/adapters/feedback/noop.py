"""No-op ``FeedbackSink``: the adapter while ``BUDGET_FEEDBACK_ENABLED`` is off (T-FB14).

Nothing leaves the host and nothing is recorded; the report text is never logged.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Final

from budget_planner.domain.ports import FeedbackIssue, IssueRef, IssueSummary

logger = logging.getLogger(__name__)

NOOP_ISSUE_REF: Final = IssueRef(number=0, url="")


@dataclass(frozen=True, slots=True)
class NoopFeedbackSink:
    """Drops every report and returns a fixed reference."""

    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        logger.info("feedback.noop: dropped %s (sink disabled)", type(issue).__name__)
        return NOOP_ISSUE_REF

    def store_snapshot(self, report_id: str, html: str) -> str:
        logger.info(
            "feedback.noop: dropped snapshot (%d chars, sink disabled)", len(html) + len(report_id)
        )
        return ""

    def note_snapshot_failed(self, ref: IssueRef) -> None:
        logger.info("feedback.noop: no edit for issue %d (sink disabled)", ref.number)

    def find_reports(self, marker: str) -> list[IssueSummary]:
        logger.info("feedback.noop: no lookup for %s (sink disabled)", type(marker).__name__)
        return []
