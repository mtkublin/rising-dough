"""A recording feedback sink that keeps its state in a JSON file (T-FB26, T-FB27).

The e2e server child and the visual server swap it in for the GitHub sink, so a test process can
read what was filed and seed the reports a tracker would already hold. State shape:
``{"seeded": [...], "filed": [...], "snapshots": {}, "failed": []}``. Same ``IssueSummary`` rows the
GitHub sink would answer.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from budget_planner.domain.feedback_issue import IssueComment
from budget_planner.domain.ports import IssueRef, IssueSummary


class FileSink:
    """The feedback sink port, recorded to a file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _read(self) -> dict[str, Any]:
        if self.path.exists():
            state: dict[str, Any] = json.loads(self.path.read_text())
            return state
        return {"seeded": [], "filed": [], "snapshots": {}, "failed": []}

    def _write(self, state: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(state))

    def file_report(self, issue: Any) -> IssueRef:
        state = self._read()
        state["filed"].append(
            {
                "title": issue.title,
                "body": issue.body,
                "labels": list(issue.labels),
                "marker": issue.marker,
                "issue_type": issue.issue_type,
            }
        )
        number = len(state["seeded"]) + len(state["filed"])
        self._write(state)
        return IssueRef(number=number, url=f"https://example.invalid/issues/{number}")

    def store_snapshot(self, report_id: str, html: str) -> str:
        state = self._read()
        state["snapshots"][report_id] = html
        self._write(state)
        return f"https://example.invalid/snapshots/{report_id}"

    def note_snapshot_failed(self, ref: IssueRef) -> None:
        state = self._read()
        state["failed"].append(ref.number)
        self._write(state)

    def find_reports(self, marker: str) -> list[IssueSummary]:
        state = self._read()
        rows = [dict(r) for r in state["seeded"] if r["marker"] == marker]
        for i, f in enumerate(state["filed"], start=len(state["seeded"]) + 1):
            if f["marker"] == marker:
                rows.append(
                    {
                        "number": i,
                        "title": f["title"],
                        "state": "open",
                        "body": f["body"],
                        "issue_type": f["issue_type"] or None,
                        "location": next(
                            (lab[5:] for lab in f["labels"] if lab.startswith("area:")), None
                        ),
                    }
                )
        return [
            IssueSummary(
                number=r["number"],
                url=f"https://example.invalid/issues/{r['number']}",
                title=r["title"],
                state=r["state"],
                created_at=r.get("created_at", ""),
                issue_type=r.get("issue_type"),
                location=r.get("location"),
                state_reason=r.get("state_reason"),
                project_status=r.get("project_status"),
                comments=tuple(
                    IssueComment(created_at=c[0], body=c[1]) for c in r.get("comments", [])
                ),
                body=r.get("body", ""),
            )
            for r in rows
        ]
