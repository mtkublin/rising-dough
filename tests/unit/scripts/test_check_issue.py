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
    assert ci.dor_problems("Task", TITLE, good(), 7) == []


def test_each_missing_task_field_is_named() -> None:
    for name in ("why", "acceptance_criteria", "owned_files", "docs_impact"):
        fields = good()
        fields[name] = "_No response_"
        assert f"missing field: {name}" in ci.dor_problems("Task", TITLE, fields, 7)
        del fields[name]
        assert f"missing field: {name}" in ci.dor_problems("Task", TITLE, fields, 7)


def test_no_checklist_line_fails() -> None:
    fields = good() | {"acceptance_criteria": "it works"}
    assert ci.dor_problems("Task", TITLE, fields, 7) == [
        "acceptance criteria has no checklist line (- [ ] ...)"
    ]


def test_bad_title_and_missing_parent() -> None:
    assert ci.dor_problems("Task", "T-", good(), None) == [
        "task title must be an imperative, no T- prefix needed: 'T-'",
        "task has no parent issue",
    ]


@pytest.mark.parametrize(
    ("title", "ok"),
    [
        ("Add the checker", True),  # issue-number work id: no id in the title
        ("T-DD10a Add the checker", True),  # legacy T-id prefix stays valid
        ("T-MT91 Issue numbers replace custom work ids", True),
        ("", False),
        (" Add the checker", False),
        ("T-", False),
        ("T-MT Add", False),
        ("T-MT91", False),
    ],
)
def test_task_title_needs_no_t_id(title: str, ok: bool) -> None:
    problems = ci.dor_problems("Task", title, good(), 7)
    assert problems == (
        [] if ok else [f"task title must be an imperative, no T- prefix needed: {title!r}"]
    )


def test_docs_impact_must_be_a_known_option() -> None:
    fields = good() | {"docs_impact": "maybe"}
    assert ci.dor_problems("Task", TITLE, fields, 7) == [
        "docs impact must be one of none, requirements, adr-new, adr-amend, reference: got maybe"
    ]


def test_feature_needs_scope_out_and_status_but_no_parent_or_title_rule() -> None:
    fields = good() | {"scope_out": "no UI", "status_section": "not started"}
    assert ci.dor_problems("Feature", "Docs diet", fields, None) == []
    fields["scope_out"] = ""
    assert ci.dor_problems("Feature", "Docs diet", fields, None) == ["missing field: scope_out"]


def test_bug_needs_repro_and_expected_actual() -> None:
    fields = {
        "repro": "open /x",
        "expected_actual": "200 vs 500",
        "acceptance_criteria": "test",
        "docs_impact": "none",
    }
    assert ci.dor_problems("Bug", "Crash on /x", fields, None) == []
    assert ci.dor_problems("Bug", "Crash", {}, None) == [
        "missing field: repro",
        "missing field: expected_actual",
        "missing field: acceptance_criteria",
        "missing field: docs_impact",
    ]


def test_unknown_type_is_a_problem() -> None:
    assert ci.dor_problems("", TITLE, good(), 7) == ["unknown issue type: (none)"]


BACKLOG = "backlog"


def test_status_key_matches_by_id_then_unique_category_never_name() -> None:
    assert ci.status_key({"id": 2, "name": "Backlog", "category": "backlog"}) == "backlog"
    assert ci.status_key({"id": 3, "name": "x", "category": "planned"}) == "todo"
    assert ci.status_key({"id": 4, "name": "x", "category": "started"}) == "in-progress"
    assert ci.status_key({"id": 8, "name": "x", "category": "started"}) == "in-review"
    assert ci.status_key({"id": 5, "name": "Todo", "category": "completed"}) == "done"
    assert ci.status_key({"id": 99, "name": "Todo", "category": "planned"}) == "todo"
    assert ci.status_key({"id": 99, "name": "In progress", "category": "started"}) == ""
    assert ci.status_key(None) == ""


def test_ready_needs_backlog_and_clean_dor() -> None:
    assert ci.transition_problems(BACKLOG, "ready", {}, "none", []) == []
    assert ci.transition_problems(BACKLOG, "ready", {}, "none", ["missing field: why"]) == [
        "DoR: missing field: why"
    ]
    assert ci.transition_problems("todo", "ready", {}, "none", []) == [
        "ready needs the Backlog status as the current state"
    ]


def test_in_progress_needs_todo_and_owner() -> None:
    owner = {"assignees": "bot"}
    assert ci.transition_problems("todo", "in-progress", owner, "none") == []
    assert ci.transition_problems("todo", "in-progress", {}, "none") == ["no owner assigned"]
    assert ci.transition_problems(BACKLOG, "in-progress", owner, "none") == [
        "in-progress needs the Todo status as the current state"
    ]


def test_in_review_needs_in_progress_and_a_linked_pr() -> None:
    assert ci.transition_problems("in-progress", "in-review", {}, "open") == []
    assert ci.transition_problems("in-progress", "in-review", {}, "none") == [
        "no linked pull request (Closes #n)"
    ]
    assert ci.transition_problems("todo", "in-review", {}, "open") == [
        "in-review needs the In progress status as the current state"
    ]


def test_closing_needs_merged_pr_and_all_criteria_ticked() -> None:
    ticked = {"acceptance_criteria": "- [x] a\n- [X] b"}
    assert ci.transition_problems("in-review", "closed", ticked, "merged") == []
    assert ci.transition_problems("in-review", "closed", good(), "merged") == [
        "1 acceptance criteria not ticked"
    ]
    assert ci.transition_problems("in-review", "closed", ticked, "open") == [
        "no merged pull request or trunk merge commit"
    ]
    assert ci.transition_problems("in-review", "closed", {}, "merged") == [
        "no acceptance criteria to verify"
    ]


def test_closing_accepts_a_trunk_merge_commit_as_evidence() -> None:
    ticked = {"acceptance_criteria": "- [x] a"}
    assert ci.transition_problems("in-progress", "closed", ticked, "trunk") == []


def test_trunk_merge_closing_refuses_unticked_criteria() -> None:
    assert ci.transition_problems("in-progress", "closed", good(), "trunk") == [
        "1 acceptance criteria not ticked"
    ]


def test_trunk_merge_does_not_close_features_or_operator_issues() -> None:
    base = {"acceptance_criteria": "- [x] a"}
    refusal = ["feature or operator issue: closes with its pull request, not a trunk merge"]
    feature = {**base, "issue_type": "Feature"}
    operator = {**base, "labels": "area:ci,operator"}
    assert ci.transition_problems("todo", "closed", feature, "trunk") == refusal
    assert ci.transition_problems("todo", "closed", operator, "trunk") == refusal
    assert ci.transition_problems("todo", "closed", feature, "merged") == []


def test_parse_trunk_merges_reads_item_merge_subjects_newest_first() -> None:
    log = "\n".join(
        [
            "bbb\tmerge(#12): newer",
            "ccc\tMerge pull request #5 from x",
            "aaa\tmerge(#12): older",
            "ddd\tmerge(#7): seven",
        ]
    )
    assert ci.parse_trunk_merges(log) == {
        12: ("bbb", "merge(#12): newer"),
        7: ("ddd", "merge(#7): seven"),
    }


def test_parse_trunk_merges_skips_a_merge_a_later_revert_undid() -> None:
    log = "\n".join(
        ['rrr\tRevert "merge(#9): nine"', "ddd\tmerge(#9): nine", "eee\tmerge(#8): eight"]
    )
    assert ci.parse_trunk_merges(log) == {8: ("eee", "merge(#8): eight")}


def test_blocked_needs_a_reason_and_unknown_target_fails() -> None:
    reason = {"blocked_reason": "waits on #3"}
    assert ci.transition_problems("todo", "blocked", reason, "none") == []
    assert ci.transition_problems("todo", "blocked", {}, "none") == [
        "blocked needs the blocker issue or question"
    ]
    assert ci.transition_problems("todo", "done", {}, "none") == ["unknown target state: done"]


def test_evidence_comment_text() -> None:
    text = ci.evidence_comment("in-review", "PASS issue #7 -> in-review\n", "PR https://x/pull/3")
    assert text == (
        "Moved to `In review` (in-review).\n\nCheck output:\n```\nPASS issue #7 -> in-review\n```"
        "\n\nEvidence:\nPR https://x/pull/3"
    )
    assert "Evidence" not in ci.evidence_comment("ready", "PASS", "  ")


def test_edit_args_set_the_native_status_by_name() -> None:
    patch = ["api", "--method", "PATCH", "repos/o/r/issues/7", "-f"]
    assert ci.edit_args(7, "ready", "o/r") == [*patch, "status=Todo"]
    assert ci.edit_args(7, "in-progress", "o/r") == [*patch, "status=In progress"]
    assert ci.edit_args(7, "in-review", "o/r") == [*patch, "status=In review"]
    assert ci.edit_args(7, "closed", "o/r") == [*patch, "status=Done"]
    assert ci.edit_args(7, "blocked", "o/r") == [*patch, "status=Backlog"]
    assert ci.edit_args(7, "ready")[3] == "repos/{owner}/{repo}/issues/7"


def test_move_with_problems_makes_no_gh_write(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, ...]] = []

    def fake_gh(*args: str) -> str:
        calls.append(args)
        if args[:2] == ("issue", "view"):
            return json.dumps(
                {
                    "title": TITLE,
                    "body": TASK_BODY,
                    "assignees": [],
                    "issueType": {"name": "Task"},
                }
            )
        if args == ("api", "repos/o/r/issues/7"):
            return json.dumps({"status": {"id": 2, "name": "Backlog", "category": "backlog"}})
        return "null"

    monkeypatch.setattr(ci, "gh", fake_gh)
    problems = ci.move(7, "o/r", "blocked", "", "evidence")
    assert problems == ["blocked needs the blocker issue or question"]
    assert calls
    assert not [c for c in calls if "PATCH" in c or c[:2] == ("issue", "comment")]
    assert all(c[0] == "api" or c[:2] == ("issue", "view") for c in calls)


def test_edited_issue_with_open_blocker_gets_no_structural_problem() -> None:
    assert ci.dor_problems("Task", TITLE, good(), 7, ["area:ci"]) == []


def test_move_to_todo_refused_with_open_blocker() -> None:
    assert ci.transition_problems(BACKLOG, "ready", {}, "none", [], blockers=[12]) == [
        "blocked by open issue #12"
    ]
    assert ci.transition_problems(BACKLOG, "ready", {}, "none", [], blockers=[]) == []


def test_run_checks_blockers_only_for_ready_or_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_gh(*args: str) -> str:
        if args[:2] == ("issue", "view"):
            return json.dumps(
                {
                    "title": TITLE,
                    "body": TASK_BODY,
                    "assignees": [],
                    "issueType": {"name": "Task"},
                    "labels": [{"name": "area:ci"}],
                }
            )
        if args == ("api", "repos/o/r/issues/7"):
            return json.dumps({"status": {"id": 2, "name": "Backlog", "category": "backlog"}})
        if args[-1].endswith("/parent"):
            return json.dumps({"number": 3})
        if args[-1].endswith("/blocked_by"):
            return json.dumps([{"number": 12, "state": "open"}, {"number": 13, "state": "closed"}])
        return "null"

    monkeypatch.setattr(ci, "gh", fake_gh)
    assert ci.run(7, "o/r", "", "") == []
    assert ci.run(7, "o/r", "", "", True) == ["blocked by open issue #12"]
    assert ci.run(7, "o/r", "ready", "") == ["blocked by open issue #12"]


FEATURE = {
    "why": "w",
    "acceptance_criteria": "- [ ] a",
    "scope_out": "s",
    "docs_impact": "none",
    "status_section": "x",
}


def feature(labels: list[str]) -> list[str]:
    problems: list[str] = ci.dor_problems("Feature", "Docs diet", FEATURE, None, labels)
    return problems


def test_feature_taxonomy_values() -> None:
    assert feature(["track:devex", "planned"]) == []
    assert feature(["track:ops", "ideation", "parked"]) == []
    track = "feature needs exactly one track label (product, platform, devex, ops): got "
    assert feature(["planned"]) == [track + "(none)"]
    assert feature(["track:ops", "track:devex", "planned"]) == [track + "track:ops, track:devex"]
    assert feature(["track:nope", "planned"]) == [track + "track:nope"]
    stage = "feature needs exactly one of the labels ideation or planned"
    assert feature(["track:ops"]) == [stage]
    assert feature(["track:ops", "ideation", "planned"]) == [stage]
    assert feature(["track:ops", "planned", "parked"]) == [
        "parked is only valid together with ideation"
    ]


def test_task_needs_an_area_label() -> None:
    assert ci.dor_problems("Task", TITLE, good(), 7, ["plan:x"]) == [
        "task needs at least one area label (area:*)"
    ]
    assert ci.dor_problems("Task", TITLE, good(), 7, ["area:ci", "area:docs"]) == []


def test_needs_triage_skips_the_dor() -> None:
    body = {"why": "free text"}
    assert ci.dor_problems("Bug", "Crash", body, None, ["needs-triage"]) == []
    assert ci.dor_problems("Bug", "Crash", body, None, []) == [
        "missing field: repro",
        "missing field: expected_actual",
        "missing field: acceptance_criteria",
        "missing field: docs_impact",
    ]


def test_user_report_skips_the_dor_after_triage() -> None:
    body = {"why": "free text"}
    assert ci.dor_problems("Bug", "Crash", body, None, ["user-report", "area:today"]) == []


def test_user_report_is_never_moved() -> None:
    fields = {"labels": "user-report,area:today", "assignees": "bot"}
    expected = ["user report: its status follows its linked work (just feedback-sync)"]
    for target in ("ready", "in-progress", "in-review", "closed", "blocked"):
        assert ci.transition_problems("todo", target, fields, "merged") == expected


def test_ideation_feature_cannot_move_to_todo() -> None:
    fields = {"labels": "track:ops,ideation", "issue_type": "Feature"}
    assert ci.transition_problems(BACKLOG, "ready", fields, "none") == [
        "ideation feature: break it into tasks and switch to planned first"
    ]


def test_dispatch_refuses_operator_and_ideation() -> None:
    owner = {"assignees": "bot"}
    assert ci.transition_problems(
        "todo", "in-progress", owner | {"labels": "area:ci,operator"}, "none"
    ) == ["operator issue: the operator does it, never dispatch"]
    idea = owner | {"labels": "track:ops,ideation", "issue_type": "Feature"}
    assert ci.transition_problems("todo", "in-progress", idea, "none") == [
        "ideation feature: break it into tasks and switch to planned first"
    ]


def test_in_review_without_repo_finds_the_linked_pr(monkeypatch: pytest.MonkeyPatch) -> None:
    """#416: ``gh pr list`` gets no literal ``{owner}/{repo}``; without --repo it omits the flag."""
    calls: list[tuple[str, ...]] = []

    def fake_gh(*args: str) -> str:
        calls.append(args)
        if args[:2] == ("issue", "view"):
            return json.dumps(
                {"title": TITLE, "body": TASK_BODY, "assignees": [], "issueType": {"name": "Task"}}
            )
        if args[:2] == ("pr", "list"):
            return json.dumps([{"state": "OPEN", "body": "Closes #7"}])
        if args == ("api", "repos/{owner}/{repo}/issues/7"):
            return json.dumps({"status": {"id": 4, "name": "In progress", "category": "started"}})
        return "null"

    monkeypatch.setattr(ci, "gh", fake_gh)
    assert ci.run(7, "", "in-review", "") == []
    assert [c for c in calls if c[:2] == ("pr", "list")] == [
        ("pr", "list", "--state", "all", "--search", "#7 in:body", "--json", "state,body")
    ]


def test_infra_owned_file_needs_a_system_model() -> None:
    fields = good()
    fields["owned_files"] = "src/a.py\n.github/workflows/release.yml"
    assert ci.dor_problems("Task", TITLE, fields, 7) == ["missing field: system_model"]
    fields["system_model"] = "_No response_"
    assert ci.dor_problems("Task", TITLE, fields, 7) == ["missing field: system_model"]


def test_infra_owned_file_with_system_model_passes() -> None:
    fields = ci.parse_form(
        TASK_BODY.replace("src/a.py", "terraform/main.tf")
        + "\n### System model\n\nref: image sha per phase; lock: drill group\n"
    )
    assert fields["system_model"].startswith("ref: image sha")
    assert ci.dor_problems("Task", TITLE, fields, 7) == []


def test_non_infra_task_passes_without_system_model() -> None:
    assert "system_model" not in good()
    assert ci.dor_problems("Task", TITLE, good(), 7) == []


@pytest.mark.parametrize(
    "entry",
    [".github/**", "scripts/**", "**", "terraform", "terraform/**", "scripts/ci/*", "deploy/x.sh"],
)
def test_owned_glob_overlapping_infra_counts_as_infra(entry: str) -> None:
    assert ci.owns_infra(entry) is True


@pytest.mark.parametrize(
    "entry", ["src/**", "docs/**", "src/x.py", "scripts/issues/check_issue.py"]
)
def test_owned_paths_outside_infra_do_not_count(entry: str) -> None:
    assert ci.owns_infra(entry) is False


def test_parse_wait_kinds() -> None:
    assert ci.parse_wait("- Not before: 2027-01-09") == ci.Wait(
        "date", "2027-01-09", "Not before: 2027-01-09"
    )
    assert ci.parse_wait("Not before: next release after v3.5.0").value == "v3.5.0"
    assert ci.parse_wait("Not before: next release after v3.5.0").kind == "release"
    assert ci.parse_wait("* Waits for: the starter release").kind == "event"
    assert ci.parse_wait("Not before: soon").kind == "invalid"
    assert ci.parse_wait("no line here") is None


def test_waiting_issue_needs_a_valid_wait_line() -> None:
    labels = ["area:ci", "waiting"]
    assert ci.dor_problems("Task", TITLE, good(), 7, labels) == [
        "waiting issue has no `Not before:` or `Waits for:` line"
    ]
    bad = good() | {"links": "- Not before: 9 Jan"}
    assert ci.dor_problems("Task", TITLE, bad, 7, labels) == [
        "`Not before:` takes YYYY-MM-DD or `next release after vX.Y.Z`: got 9 Jan"
    ]
    dated = good() | {"links": "- Not before: 2027-01-09"}
    assert ci.dor_problems("Task", TITLE, dated, 7, labels) == []


def test_waiting_issue_cannot_move_to_todo_or_in_progress() -> None:
    fields = {"labels": "area:ci,waiting", "assignees": "bot"}
    expected = ["waiting issue: not due yet; due-dates.yml removes the flag when it is"]
    assert ci.transition_problems(BACKLOG, "ready", fields, "none") == expected
    assert ci.transition_problems("todo", "in-progress", fields, "none") == expected


def _guide(fields_extra: dict[str, str], labels: list[str]) -> list[str]:
    fields = good() | fields_extra
    problems: list[str] = ci.dor_problems("Task", TITLE, fields, 7, labels)
    return problems


def test_guide_impact_not_needed_for_non_ui_issue() -> None:
    assert _guide({}, ["area:ci"]) == []


def test_guide_impact_missing_on_ui_area_or_templates() -> None:
    assert _guide({}, ["area:ledger"]) == ["missing field: guide_impact"]
    owned = {"owned_files": "src/budget_planner/web/templates/pages/x.html"}
    assert _guide(owned, ["area:ci"]) == ["missing field: guide_impact"]
    assert _guide({"guide_impact": "_No response_"}, ["area:plan"]) == [
        "missing field: guide_impact"
    ]


def test_guide_impact_passes_and_rejects_bad_value() -> None:
    assert _guide({"guide_impact": "tour-update"}, ["area:ledger"]) == []
    assert _guide({"guide_impact": "none"}, ["area:ledger"]) == []
    assert _guide({"guide_impact": "maybe"}, ["area:ledger"]) == [
        "guide impact must be one of none, tour-update, new-tour, new-step: got maybe"
    ]


def test_new_tour_needs_guide_blocker_or_ac_naming_tour() -> None:
    msg = "guide impact new-tour needs a `Blocked by` guide task or an AC naming the tour"
    assert _guide({"guide_impact": "new-tour"}, ["area:ledger"]) == [msg]
    assert _guide({"guide_impact": "new-tour", "links": "Blocked by #353"}, ["area:ledger"]) == []
    ac = {"guide_impact": "new-tour", "acceptance_criteria": "- [ ] the ledger tour has 3 steps"}
    assert _guide(ac, ["area:ledger"]) == []
