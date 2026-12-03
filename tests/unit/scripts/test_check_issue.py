"""Issue checker: DoR and lifecycle gates (T-DD10). Pure functions, no gh."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "check_issue", ROOT / "scripts/issues/check_issue.py"
)
assert _spec is not None and _spec.loader is not None
ci = importlib.util.module_from_spec(_spec)
sys.modules["check_issue"] = ci
_spec.loader.exec_module(ci)

TASK_BODY = """### Why

Split the fixture.

### Acceptance criteria

- [ ] total is 1200 minor units
- [x] audit row written

### Owned files

src/a.py

### Docs impact

none

### Links

_No response_
"""
TITLE = "T-DD10a Add the checker"


def good() -> dict[str, str]:
    fields: dict[str, str] = ci.parse_form(TASK_BODY)
    return fields


def test_parse_form_maps_labels_to_ids() -> None:
    fields = good()
    assert fields["why"] == "Split the fixture."
    assert fields["docs_impact"] == "none"
    assert fields["owned_files"] == "src/a.py"
    assert fields["links"] == "_No response_"
    assert fields["acceptance_criteria"].splitlines()[0] == "- [ ] total is 1200 minor units"


def test_good_task_has_no_problems() -> None:
    assert ci.dor_problems("Task", TITLE, good(), 7, []) == []


def test_each_missing_task_field_is_named() -> None:
    for name in ("why", "acceptance_criteria", "owned_files", "docs_impact"):
        fields = good()
        fields[name] = "_No response_"
        assert f"missing field: {name}" in ci.dor_problems("Task", TITLE, fields, 7, [])
        del fields[name]
        assert f"missing field: {name}" in ci.dor_problems("Task", TITLE, fields, 7, [])


def test_no_checklist_line_fails() -> None:
    fields = good() | {"acceptance_criteria": "it works"}
    assert ci.dor_problems("Task", TITLE, fields, 7, []) == [
        "acceptance criteria has no checklist line (- [ ] ...)"
    ]


def test_bad_title_and_missing_parent() -> None:
    assert ci.dor_problems("Task", "Add the checker", good(), None, []) == [
        "task title must match T-<plan><n> <imperative>: Add the checker",
        "task has no parent issue",
    ]


def test_open_blocker_is_named() -> None:
    assert ci.dor_problems("Task", TITLE, good(), 7, [12]) == ["blocked by open issue #12"]


def test_docs_impact_must_be_a_known_option() -> None:
    fields = good() | {"docs_impact": "maybe"}
    assert ci.dor_problems("Task", TITLE, fields, 7, []) == [
        "docs impact must be one of none, requirements, adr-new, adr-amend, reference: got maybe"
    ]


def test_feature_needs_scope_out_and_status_but_no_parent_or_title_rule() -> None:
    fields = good() | {"scope_out": "no UI", "status_section": "not started"}
    assert ci.dor_problems("Feature", "Docs diet", fields, None, []) == []
    fields["scope_out"] = ""
    assert ci.dor_problems("Feature", "Docs diet", fields, None, []) == ["missing field: scope_out"]


def test_bug_needs_repro_and_expected_actual() -> None:
    fields = {
        "repro": "open /x",
        "expected_actual": "200 vs 500",
        "acceptance_criteria": "test",
        "docs_impact": "none",
    }
    assert ci.dor_problems("Bug", "Crash on /x", fields, None, []) == []
    assert ci.dor_problems("Bug", "Crash", {}, None, []) == [
        "missing field: repro",
        "missing field: expected_actual",
        "missing field: acceptance_criteria",
        "missing field: docs_impact",
    ]


def test_issue_kind_prefers_native_type_then_type_label() -> None:
    assert ci.issue_kind("Bug", ["type:task"]) == "Bug"
    assert ci.issue_kind("", ["status:ready", "type:task"]) == "Task"
    assert ci.issue_kind("", ["type:feature"]) == "Feature"
    assert ci.issue_kind("", ["status:ready"]) == ""


def test_unknown_type_is_a_problem() -> None:
    assert ci.dor_problems("", TITLE, good(), 7, []) == ["unknown issue type: (none)"]


def test_ready_needs_triage_and_clean_dor() -> None:
    assert ci.transition_problems(["status:triage"], "ready", {}, "none", []) == []
    assert ci.transition_problems(
        ["status:triage"], "ready", {}, "none", ["missing field: why"]
    ) == ["DoR: missing field: why"]
    assert ci.transition_problems(["status:ready"], "ready", {}, "none", []) == [
        "ready needs status:triage as the current state"
    ]


def test_in_progress_needs_owner_and_not_blocked() -> None:
    labels = ["status:ready"]
    assert ci.transition_problems(labels, "in-progress", {"assignees": "bot"}, "none") == []
    assert ci.transition_problems(labels, "in-progress", {}, "none") == ["no owner assigned"]
    both = ["status:ready", "status:blocked"]
    assert ci.transition_problems(both, "in-progress", {"assignees": "bot"}, "none") == [
        "issue is blocked"
    ]


def test_in_review_needs_a_linked_pr() -> None:
    labels = ["status:in-progress"]
    assert ci.transition_problems(labels, "in-review", {}, "open") == []
    assert ci.transition_problems(labels, "in-review", {}, "none") == [
        "no linked pull request (Closes #n)"
    ]


def test_closing_needs_merged_pr_and_all_criteria_ticked() -> None:
    ticked = {"acceptance_criteria": "- [x] a\n- [X] b"}
    assert ci.transition_problems([], "closed", ticked, "merged") == []
    assert ci.transition_problems([], "closed", good(), "merged") == [
        "1 acceptance criteria not ticked"
    ]
    assert ci.transition_problems([], "closed", ticked, "open") == ["no merged pull request"]
    assert ci.transition_problems([], "closed", {}, "merged") == [
        "no acceptance criteria to verify"
    ]


def test_blocked_needs_a_reason_and_unknown_target_fails() -> None:
    assert ci.transition_problems([], "blocked", {"blocked_reason": "waits on #3"}, "none") == []
    assert ci.transition_problems([], "blocked", {}, "none") == [
        "blocked needs the blocker issue or question"
    ]
    assert ci.transition_problems([], "done", {}, "none") == ["unknown target state: done"]


def test_evidence_comment_text() -> None:
    text = ci.evidence_comment("in-review", "PASS issue #7 -> in-review\n", "PR https://x/pull/3")
    assert text == (
        "Moved to `status:in-review`.\n\nCheck output:\n```\nPASS issue #7 -> in-review\n```"
        "\n\nEvidence:\nPR https://x/pull/3"
    )
    assert "Evidence" not in ci.evidence_comment("ready", "PASS", "  ")


def test_edit_args_swap_status_label_or_close() -> None:
    assert ci.edit_args(7, "in-review", ["bug", "status:in-progress"]) == [
        [
            "issue",
            "edit",
            "7",
            "--add-label",
            "status:in-review",
            "--remove-label",
            "status:in-progress",
        ]
    ]
    assert ci.edit_args(7, "closed", ["status:in-review"]) == [["issue", "close", "7"]]


def test_move_with_problems_makes_no_gh_write(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, ...]] = []

    def fake_gh(*args: str) -> str:
        calls.append(args)
        if args[:2] == ("issue", "view"):
            return json.dumps(
                {
                    "title": TITLE,
                    "body": TASK_BODY,
                    "labels": [{"name": "status:triage"}],
                    "assignees": [],
                    "issueType": {"name": "Task"},
                }
            )
        return "null"

    monkeypatch.setattr(ci, "_gh", fake_gh)
    problems = ci.move(7, "o/r", "blocked", "", "evidence")
    assert problems == ["blocked needs the blocker issue or question"]
    assert calls
    writes = {"edit", "comment", "close"}
    assert not [c for c in calls if c[0] == "issue" and c[1] in writes]
    assert all(c[0] == "api" or c[:2] == ("issue", "view") for c in calls)
