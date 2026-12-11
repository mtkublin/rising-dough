"""Recording ``FeedbackSink`` for tests and e2e journeys (T-FB14)."""

from __future__ import annotations

from dataclasses import dataclass, field

from budget_planner.domain.ports import FeedbackIssue, IssueRef, IssueSummary


@dataclass
class RecordingFeedbackSink:
    """Keeps every call; ``find_reports`` matches on the filed marker."""

    filed: list[FeedbackIssue] = field(default_factory=list)
    snapshots: dict[str, str] = field(default_factory=dict)
    failed_snapshots: list[IssueRef] = field(default_factory=list)

    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        self.filed.append(issue)
        number = len(self.filed)
        return IssueRef(number=number, url=f"https://example.invalid/issues/{number}")

    def store_snapshot(self, report_id: str, html: str) -> str:
        self.snapshots[report_id] = html
        return f"https://example.invalid/snapshots/{report_id}"

    def note_snapshot_failed(self, ref: IssueRef) -> None:
        self.failed_snapshots.append(ref)

    def find_reports(self, marker: str) -> list[IssueSummary]:
        return [
            IssueSummary(
                number=i,
                url=f"https://example.invalid/issues/{i}",
                title=issue.title,
                state="open",
                body=issue.body,
            )
            for i, issue in enumerate(self.filed, start=1)
            if issue.marker == marker
        ]
