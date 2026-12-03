"""Backlog import (T-DD05): parse_tasks, issue_plan, preview. Pure functions, no gh."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "import_backlog", ROOT / "scripts/issues/import_backlog.py"
)
assert _spec is not None and _spec.loader is not None
ib = importlib.util.module_from_spec(_spec)
sys.modules["import_backlog"] = ib
_spec.loader.exec_module(ib)
ci = sys.modules["check_issue"]

DETAILED = """# Plan — Tasks

### ✅ T-XX01 [S] Already done
- **Acceptance**: it works

### ◻ T-XX02 [P] Split the fixture → T-XX01
- **Context**: Fixtures are duplicated.
- **Deliverables**: `src/budget_planner/services/split.py`, `tests/unit/test_split.py`
- **Acceptance**:
  - total is 1200 minor units
  - audit row written
- **References**: ADR-0019.

### ◻ T-XX03 [S] Thin row → T-XX02
Just a paragraph.

### ◻ T-XX04 [P] Needs sweep → T-XX02..T-XX03
- **Acceptance**: ok
"""


def _by_id(specs: list[Any]) -> dict[str, Any]:
    return {s.id: s for s in specs}


def test_parse_marks_done_and_titles_without_tags_or_deps() -> None:
    specs = ib.parse_tasks(DETAILED, "xx")
    assert [(s.id, s.title, s.done) for s in specs] == [
        ("T-XX01", "Already done", True),
        ("T-XX02", "Split the fixture", False),
        ("T-XX03", "Thin row", False),
        ("T-XX04", "Needs sweep", False),
    ]


def test_deps_from_arrow_with_range_expansion() -> None:
    specs = _by_id(ib.parse_tasks(DETAILED, "xx"))
    assert specs["T-XX02"].deps == ("T-XX01",)
    assert specs["T-XX04"].deps == ("T-XX02", "T-XX03")


def test_title_with_inner_arrow_keeps_it() -> None:
    specs = ib.parse_tasks("### ◻ T-GS06 [P] Plan → Goals tab → T-GS05\n", "gs")
    assert specs[0].title == "Plan → Goals tab"
    assert specs[0].deps == ("T-GS05",)


def test_sub_range_heading_maps_to_one_id() -> None:
    specs = ib.parse_tasks("### ◻ T-E09a..e [P] Sweep → T-E08\n- x\n", "v4")
    assert specs[0].id == "T-E09"
    assert specs[0].title == "Sweep (a..e)"
    assert ib.expand_deps("T-E09a..e, T-E02") == ("T-E09", "T-E02")


def test_fields_map_to_form_sections() -> None:
    fields = ib.parse_tasks(DETAILED, "xx")[1].fields
    assert fields["why"] == "Context: Fixtures are duplicated."
    assert fields["acceptance_criteria"] == (
        "- [ ] total is 1200 minor units\n- [ ] audit row written"
    )
    assert fields["owned_files"] == (
        "- `src/budget_planner/services/split.py`\n- `tests/unit/test_split.py`"
    )
    assert fields["links"] == "ADR-0019.\nBlocked by T-XX01"
    assert fields["docs_impact"] == "none"


def test_docs_impact_guesses() -> None:
    assert ib.guess_docs_impact("Amend ADR-0048 with the rule") == "adr-amend"
    assert ib.guess_docs_impact("Capture in a new ADR") == "adr-new"
    assert ib.guess_docs_impact("update docs/requirements.md section 3") == "requirements"
    assert ib.guess_docs_impact("Refactor the loader") == "none"


def test_plan_has_feature_and_only_open_tasks() -> None:
    issues = ib.issue_plan(ib.parse_tasks(DETAILED, "xx"), {"xx": "Plan xx"})
    assert [(i.kind, i.title) for i in issues] == [
        ("Feature", "Plan xx"),
        ("Task", "T-XX02 Split the fixture"),
        ("Task", "T-XX03 Thin row"),
        ("Task", "T-XX04 Needs sweep"),
    ]
    assert issues[0].labels == ("plan:xx", "status:triage")
    assert issues[3].blocked_by == ("T-XX02", "T-XX03")


def test_done_dependency_is_not_a_blocker_and_row_is_ready() -> None:
    issues = ib.issue_plan(ib.parse_tasks(DETAILED, "xx"))
    task = next(i for i in issues if i.task_id == "T-XX02")
    assert task.blocked_by == ()
    assert task.labels == ("plan:xx", "status:ready")
    assert task.problems == ()


def test_rendered_body_passes_dor_for_detailed_row() -> None:
    issues = ib.issue_plan(ib.parse_tasks(DETAILED, "xx"))
    task = next(i for i in issues if i.task_id == "T-XX02")
    fields = ci.parse_form(task.body)
    assert fields["acceptance_criteria"].splitlines() == [
        "- [ ] total is 1200 minor units",
        "- [ ] audit row written",
    ]
    assert fields["docs_impact"] == "none"
    assert ci.dor_problems("Task", task.title, fields, 1, ()) == []


def test_thin_row_is_triage_with_missing_fields() -> None:
    issues = ib.issue_plan(ib.parse_tasks(DETAILED, "xx"))
    task = next(i for i in issues if i.task_id == "T-XX03")
    assert "status:triage" in task.labels
    assert "missing field: acceptance_criteria" in task.problems
    assert "missing field: owned_files" in task.problems
    assert "blocked by open T-XX02" in task.problems
    assert ci.parse_form(task.body)["acceptance_criteria"] == "_No response_"


def test_external_dependency_forces_triage() -> None:
    md = (
        "### ◻ T-YY01 [S] Design round → PR #59 merged\n"
        "- **Context**: c\n- **Deliverables**: `a/b.py`\n- **Acceptance**: ok\n"
    )
    task = ib.issue_plan(ib.parse_tasks(md, "yy"))[1]
    assert task.labels == ("plan:yy", "status:triage")
    assert task.problems == ("external dependency: PR #59 merged",)
    assert "Depends on: PR #59 merged" in task.body


def test_adr_only_tail_is_not_an_external_blocker() -> None:
    md = (
        "### ◻ T-YY02 [S] Measure → ADR-0151\n"
        "- **Context**: c\n- **Deliverables**: `a/b.py`\n- **Acceptance**: ok\n"
    )
    task = ib.issue_plan(ib.parse_tasks(md, "yy"))[1]
    assert task.problems == ()
    assert "ADR-0151" in task.body


def test_feature_body_has_form_headings() -> None:
    feature = ib.issue_plan(ib.parse_tasks(DETAILED, "xx"))[0]
    assert list(ci.parse_form(feature.body)) == [
        "why",
        "acceptance_criteria",
        "scope_out",
        "docs_impact",
        "links",
        "status_section",
    ]


def test_unmapped_headings_lists_open_headings_that_do_not_match() -> None:
    md = "### ◻ T-OK01 fine\n### ◻ not a task row\n### ✅ T-OK02 done\n"
    assert ib.unmapped_headings(md) == ["### ◻ not a task row"]


def test_preview_counts_and_table_row() -> None:
    issues = ib.issue_plan(ib.parse_tasks(DETAILED, "xx"), {"xx": "Plan xx"})
    text = ib.render_preview(issues, ["xx: ### ◻ odd"], {"xx": "docs/plans/xx/tasks.md"})
    assert "| xx | docs/plans/xx/tasks.md | 3 | 1 | 2 |" in text
    assert "| T-XX02 | Split the fixture | Task | plan:xx, status:ready | - | yes |" in text
    assert "| T-XX04 | Needs sweep | Task | plan:xx, status:triage | T-XX02, T-XX03 | no |" in text
    assert "- xx: ### ◻ odd" in text


class FakeGh:
    """Records argv; serves issue list, label list, issue create and id lookups."""

    def __init__(self, issues: list[dict[str, Any]], labels: list[str]) -> None:
        self.calls: list[list[str]] = []
        self.issues = list(issues)
        self.labels = labels
        self.next_number = 100
        self.fail_on = ""
        self.subs: dict[int, list[int]] = {}
        self.deps: dict[int, list[int]] = {}

    def __call__(self, argv: Sequence[str]) -> str:
        args = list(argv)
        self.calls.append(args)
        if self.fail_on and self.fail_on in args:
            raise RuntimeError("boom")
        if args[:2] == ["issue", "list"]:
            return json.dumps(self.issues)
        if args[:2] == ["label", "list"]:
            return json.dumps([{"name": n} for n in self.labels])
        if args[:2] == ["issue", "create"]:
            self.next_number += 1
            title = args[args.index("--title") + 1]
            self.issues.append({"number": self.next_number, "title": title})
            return f"https://github.com/mtkublin/rising-dough/issues/{self.next_number}\n"
        if args[0] == "api" and args[-1] == ".id":
            return str(int(args[1].rsplit("/", 1)[1]) * 10) + "\n"
        if args[0] == "api" and "POST" not in args:
            number = int(args[1].split("/")[4])
            edges = self.subs if "/sub_issues" in args[1] else self.deps
            return json.dumps([self._row(n) for n in edges.get(number, [])])
        if args[0] == "api":
            parts = args[3].split("/")
            number, kind = int(parts[4]), parts[5]
            other = int(args[-1].split("=")[1]) // 10
            (self.subs if kind == "sub_issues" else self.deps).setdefault(number, []).append(other)
        return ""

    def _row(self, number: int) -> dict[str, Any]:
        return next(i for i in self.issues if i["number"] == number)

    def writes(self) -> list[list[str]]:
        reads = (["issue", "list"], ["label", "list"])
        return [
            c
            for c in self.calls
            if c[:2] not in reads and c[-1] != ".id" and (c[0] != "api" or "POST" in c)
        ]


def _selected() -> list[Any]:
    issues: list[Any] = ib.issue_plan(ib.parse_tasks(DETAILED, "xx"), {"xx": "Plan xx"})
    return issues


def _apply(fake: FakeGh, issues: list[Any], tmp_path: Path) -> tuple[int, list[str]]:
    out: list[str] = []
    rc = ib.apply_import(issues, fake, tmp_path / "map.tsv", out=out.append)
    return rc, out


def _all_labels() -> list[str]:
    return [*ib.LABEL_COLORS, "plan:xx"]


def test_labels_created_only_when_missing(tmp_path: Path) -> None:
    fake = FakeGh([], ["status:triage", "type:task", "bug"])
    _apply(fake, _selected(), tmp_path)
    created = {c[2] for c in fake.calls if c[:2] == ["label", "create"]}
    assert created == {
        "status:ready",
        "status:in-progress",
        "status:in-review",
        "status:blocked",
        "needs-info",
        "type:feature",
        "type:bug",
        "plan:xx",
    }


def test_issues_are_created_attached_then_blocked_in_order(tmp_path: Path) -> None:
    fake = FakeGh([], _all_labels())
    rc, out = _apply(fake, _selected(), tmp_path)
    assert rc == 0
    flat = [c[1] if c[0] == "issue" else c[3] for c in fake.writes()]
    repo = "repos/mtkublin/rising-dough/issues"
    assert flat == [
        "create",  # Feature #101
        "create",  # T-XX02 #102
        f"{repo}/101/sub_issues",
        "create",  # T-XX03 #103
        f"{repo}/101/sub_issues",
        "create",  # T-XX04 #104
        f"{repo}/101/sub_issues",
        f"{repo}/103/dependencies/blocked_by",
        f"{repo}/104/dependencies/blocked_by",
        f"{repo}/104/dependencies/blocked_by",
    ]
    posts = [c[-1] for c in fake.calls if "POST" in c]
    assert posts[0] == "sub_issue_id=1020"  # database id of #102
    assert posts[3:] == ["issue_id=1020", "issue_id=1020", "issue_id=1030"]
    assert out[1:4] == ["T-XX02\t102", "T-XX03\t103", "T-XX04\t104"]
    assert (tmp_path / "map.tsv").read_text() == "T-XX02\t102\nT-XX03\t103\nT-XX04\t104\n"


def test_create_argv_carries_labels_title_and_dor_status(tmp_path: Path) -> None:
    fake = FakeGh([], _all_labels())
    _apply(fake, _selected(), tmp_path)
    creates = {
        c[c.index("--title") + 1]: [c[i + 1] for i, a in enumerate(c) if a == "--label"]
        for c in fake.calls
        if c[:2] == ["issue", "create"]
    }
    assert creates["T-XX02 Split the fixture"] == ["plan:xx", "status:ready", "type:task"]
    assert creates["T-XX03 Thin row"] == ["plan:xx", "status:triage", "type:task"]
    assert creates["Plan xx"] == ["plan:xx", "status:triage", "type:feature"]


def test_second_run_creates_nothing(tmp_path: Path) -> None:
    fake = FakeGh([], _all_labels())
    _apply(fake, _selected(), tmp_path)
    assert len(fake.writes()) == 10
    fake.calls.clear()
    rc, out = _apply(fake, _selected(), tmp_path)
    assert rc == 0
    assert fake.writes() == []
    assert "created 0 issues" in out[-1]


def test_rerun_repairs_missing_sub_issue_and_blocked_by_edges(tmp_path: Path) -> None:
    existing = [
        {"number": 7, "title": "Plan xx"},
        {"number": 8, "title": "T-XX02 Split the fixture"},
        {"number": 9, "title": "T-XX03 Thin row"},
        {"number": 10, "title": "T-XX04 Needs sweep"},
    ]
    fake = FakeGh(existing, _all_labels())
    fake.subs[7] = [8]  # only T-XX02 is attached
    fake.deps[10] = [8]  # T-XX04 already blocked by T-XX02
    rc, out = _apply(fake, _selected(), tmp_path)
    assert rc == 0
    repo = "repos/mtkublin/rising-dough/issues"
    posted = [(c[3], c[-1]) for c in fake.calls if "POST" in c]
    assert posted == [
        (f"{repo}/7/sub_issues", "sub_issue_id=90"),
        (f"{repo}/7/sub_issues", "sub_issue_id=100"),
        (f"{repo}/9/dependencies/blocked_by", "issue_id=80"),
        (f"{repo}/10/dependencies/blocked_by", "issue_id=90"),
    ]
    assert not [c for c in fake.calls if c[:2] == ["issue", "create"]]
    gets = [c[1] for c in fake.calls if c[0] == "api" and "POST" not in c and c[-1] != ".id"]
    assert gets == [
        f"{repo}/7/sub_issues?per_page=100",
        f"{repo}/9/dependencies/blocked_by?per_page=100",
        f"{repo}/10/dependencies/blocked_by?per_page=100",
    ]
    fake.calls.clear()
    _apply(fake, _selected(), tmp_path)
    assert fake.writes() == []
    assert out[-1].startswith("created 0 issues")


def test_failure_stops_reports_and_rerun_resumes(tmp_path: Path) -> None:
    fake = FakeGh([], _all_labels())
    fake.fail_on = "T-XX03 Thin row"
    rc, out = _apply(fake, _selected(), tmp_path)
    assert rc == 1
    assert [i["title"] for i in fake.issues] == ["Plan xx", "T-XX02 Split the fixture"]
    assert any(line.startswith("FAILED: boom") for line in out)
    fake.fail_on = ""
    rc, _ = _apply(fake, _selected(), tmp_path)
    assert rc == 0
    assert [i["title"] for i in fake.issues] == [
        "Plan xx",
        "T-XX02 Split the fixture",
        "T-XX03 Thin row",
        "T-XX04 Needs sweep",
    ]


def test_dry_plan_runs_no_write(tmp_path: Path) -> None:
    fake = FakeGh([], [])
    out: list[str] = []
    rc = ib.apply_import(_selected(), fake, tmp_path / "m.tsv", dry_plan=True, out=out.append)
    assert rc == 0
    assert fake.writes() == []
    assert out[-1] == "20 planned calls (4 issues)"
    assert not (tmp_path / "m.tsv").exists()


def test_select_plan_and_limit() -> None:
    both = _selected() + ib.issue_plan(ib.parse_tasks(DETAILED, "zz"))
    assert {i.plan for i in ib.select(both, plan="zz")} == {"zz"}
    first = ib.select(both, limit=1)
    assert [i.title for i in first] == ["Plan xx", "T-XX02 Split the fixture"]
    assert ib.select(both, plan="none") == []
