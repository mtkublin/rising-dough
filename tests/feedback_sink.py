"""A recording feedback sink that keeps its state in a JSON file (T-FB26, T-FB27).

The e2e server child and the visual server swap it in for the GitHub sink, so a test process can
read what was filed and seed the reports a tracker would already hold. State shape:
``{"seeded": [...], "filed": [...], "comments": {}, "failed": [], "fail_part": null}``.
``comments`` maps an issue number to the snapshot comment bodies posted on it; setting
``fail_part`` to ``k`` (1-based) makes the k-th part fail, which deletes the parts posted before it
(``fail_snapshot_part``). Same ``IssueSummary`` rows the
GitHub sink would answer.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from budget_planner.domain.feedback_issue import SNAPSHOT_FAILED_NOTE, IssueComment
from budget_planner.domain.ports import IssueRef, IssueSummary, PostedParts, SinkUnavailableError


class FileSink:
    """The feedback sink port, recorded to a file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _read(self) -> dict[str, Any]:
        if self.path.exists():
            state: dict[str, Any] = json.loads(self.path.read_text())
            state.setdefault("comments", {})  # seeded files written before the comment form
            state.setdefault("fail_part", None)
            return state
        return {"seeded": [], "filed": [], "comments": {}, "failed": [], "fail_part": None}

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

    def post_snapshot_parts(self, ref: IssueRef, parts: Sequence[str]) -> PostedParts:
        state = self._read()
        fail_part = state.get("fail_part")
        posted: list[str] = []
        for i, part in enumerate(parts, start=1):
            if fail_part == i:
                self._write(state)
                raise SinkUnavailableError("feedback tracker refused the call (422)")
            posted.append(part)
            state["comments"][str(ref.number)] = list(posted)
        self._write(state)
        return PostedParts(
            url=f"https://example.invalid/issues/{ref.number}#issuecomment-1",
            comment_ids=tuple(f"{ref.number}-{i}" for i in range(1, len(parts) + 1)),
        )

    def delete_snapshot_parts(self, comment_ids: Sequence[str]) -> None:
        state = self._read()
        for comment_id in comment_ids:
            state["comments"].pop(comment_id.split("-")[0], None)
        self._write(state)

    def update_issue_body(self, ref: IssueRef, body: str) -> None:
        state = self._read()
        state["filed"][ref.number - len(state["seeded"]) - 1]["body"] = body
        self._write(state)

    def note_snapshot_failed(self, ref: IssueRef, note: str = SNAPSHOT_FAILED_NOTE) -> None:
        state = self._read()
        state["failed"].append(ref.number)
        index = ref.number - len(state["seeded"]) - 1
        state["filed"][index]["body"] += f"\n\n{note}"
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


def fail_snapshot_part(path: str | Path, part: int) -> None:
    """Make the sink at ``path`` refuse snapshot part ``part`` (1-based) from now on."""
    sink = FileSink(path)
    state = sink._read()  # same-module helper, test fixture
    state["fail_part"] = part
    sink._write(state)  # same-module helper, test fixture
