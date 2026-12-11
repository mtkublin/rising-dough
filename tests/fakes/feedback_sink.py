"""Recording ``FeedbackSink`` for tests and e2e journeys (T-FB14)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from budget_planner.domain.feedback_issue import SNAPSHOT_FAILED_NOTE
from budget_planner.domain.ports import (
    FeedbackIssue,
    IssueRef,
    IssueSummary,
    PostedParts,
    SinkUnavailableError,
)


@dataclass
class RecordingFeedbackSink:
    """Keeps every call; ``find_reports`` matches on the filed marker.

    ``fail_part`` (1-based) makes that snapshot part fail; the parts before it are dropped, as
    the GitHub adapter deletes them.
    """

    filed: list[FeedbackIssue] = field(default_factory=list)
    comments: dict[int, list[str]] = field(default_factory=dict)
    failed_snapshots: list[IssueRef] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    fail_part: int | None = None
    fail_body: bool = False
    deleted: list[str] = field(default_factory=list)

    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        self.filed.append(issue)
        number = len(self.filed)
        return IssueRef(number=number, url=f"https://example.invalid/issues/{number}")

    def post_snapshot_parts(self, ref: IssueRef, parts: Sequence[str]) -> PostedParts:
        for i, part in enumerate(parts, start=1):
            if self.fail_part == i:
                self.comments.pop(ref.number, None)
                raise SinkUnavailableError("feedback tracker refused the call (422)")
            self.comments.setdefault(ref.number, []).append(part)
        return PostedParts(
            url=f"https://example.invalid/issues/{ref.number}#issuecomment-1",
            comment_ids=tuple(f"{ref.number}-{i}" for i in range(1, len(parts) + 1)),
        )

    def delete_snapshot_parts(self, comment_ids: Sequence[str]) -> None:
        self.deleted.extend(comment_ids)
        for comment_id in comment_ids:
            self.comments.pop(int(comment_id.split("-")[0]), None)

    def update_issue_body(self, ref: IssueRef, body: str) -> None:
        if self.fail_body:
            raise SinkUnavailableError("feedback tracker refused the call (500)")
        self.filed[ref.number - 1] = replace(self.filed[ref.number - 1], body=body)

    def note_snapshot_failed(self, ref: IssueRef, note: str = SNAPSHOT_FAILED_NOTE) -> None:
        self.failed_snapshots.append(ref)
        self.notes.append(note)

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
