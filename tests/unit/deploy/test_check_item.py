"""Executable Definition of Done for orchestrated items (T-Q326, ADR-0150 §4). No git."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("check_item", ROOT / "scripts/ci/check_item.py")
assert _spec is not None and _spec.loader is not None
check_item = importlib.util.module_from_spec(_spec)
sys.modules["check_item"] = check_item
_spec.loader.exec_module(check_item)


def test_branch_without_commits_fails() -> None:
    assert check_item.check_ahead(0).line() == (
        "FAIL ahead: the item branch has no commits beyond the work branch"
    )
    assert check_item.check_ahead(3).line() == "PASS ahead: 3 commit(s)"


def test_unowned_file_fails_and_names_it() -> None:
    changed = ["src/a.py", "tests/unit/test_a.py", "src/b.py"]
    finding = check_item.check_owned(changed, ["src/a.py", "tests/unit/*"])
    assert finding.line() == "FAIL owned: not owned: src/b.py"


def test_missing_owned_list_only_warns() -> None:
    assert check_item.check_owned(["src/a.py"], []).level == "WARN"


def test_hotspot_needs_a_literal_owned_path() -> None:
    changed = ["docs/CHANGELOG.md", "docs/plans/v3/tasks.md", "src/a.py"]
    broad = check_item.check_hotspots(changed, ["docs/*", "src/a.py"])
    assert broad.line() == (
        "FAIL hotspots: scribe-owned, not listed literally in --owned: "
        "docs/CHANGELOG.md, docs/plans/v3/tasks.md"
    )
    literal = check_item.check_hotspots(changed, changed)
    assert literal.line() == "PASS hotspots"


def test_subjects_must_carry_the_item_id() -> None:
    ok = ["feat(T-Q326): add check", "fix(T-Q326b)!: tighten", "docs(T-Q326, ADR-0150): note"]
    assert check_item.check_subjects(ok, "T-Q326").level == "PASS"
    bad = check_item.check_subjects(["feat(T-Q327): other item", "wip"], "T-Q326")
    assert bad.line() == "FAIL subjects: not '<type>(T-Q326): ...': feat(T-Q327): other item | wip"


def test_subjects_accept_the_issue_number_form() -> None:
    ok = ["feat(#703): accept issue ids", "fix(#703)!: tighten", "docs(#703, ADR-0150): note"]
    assert check_item.check_subjects(ok, "#703").line() == "PASS subjects"
    bad = check_item.check_subjects(
        [
            "feat(#7031): other issue",
            "feat(#70): prefix",
            "feat(T-MT91): legacy",
            "feat(703): no hash",
        ],
        "#703",
    )
    assert bad.line() == (
        "FAIL subjects: not '<type>(#703): ...': feat(#7031): other issue | feat(#70): prefix"
        " | feat(T-MT91): legacy | feat(703): no hash"
    )


def test_t_id_item_with_issue_accepts_both_forms() -> None:
    both = ["feat(T-MT91): legacy form", "feat(#703): issue form", "merge(#703): x"]
    finding = check_item.check_subjects(both, "T-MT91", ("#703",))
    assert finding.line() == (
        "FAIL subjects: not '<type>(T-MT91): ...' or '<type>(#703): ...': merge(#703): x"
    )
    assert check_item.check_subjects(both[:2], "T-MT91", ("#703",)).line() == "PASS subjects"


def test_main_rejects_a_malformed_item_id(capsys: pytest.CaptureFixture[str]) -> None:
    for bad in ("#abc", "MT91", "#0", "wi/x/703", ""):
        assert check_item.main(["--item", bad]) == 1
        out = capsys.readouterr().out
        assert out.startswith(f"FAIL item: bad work id {bad!r}: use the issue number"), out


def test_allowlist_total_sums_counts_across_tables() -> None:
    text = """guard = "sql_sites"

[[entry]]
path = "a.py"
count = 2

[[entry]]
path = "b.py"

[[permanent]]
path = "c.py"
count = 3
reason = "x"
"""
    assert check_item.allowlist_total(text) == 6
    assert check_item.allowlist_total("") == 0


def test_risen_allowlist_fails_and_shrunk_one_passes() -> None:
    risen = check_item.check_allowlists({"tests/architecture/allowlists/purity.toml": (4, 5)})
    assert risen.line() == "FAIL allowlists: rose: tests/architecture/allowlists/purity.toml 4->5"
    shrunk = check_item.check_allowlists({"tests/architecture/allowlists/purity.toml": (4, 2)})
    assert shrunk.line() == (
        "PASS allowlists: shrank: tests/architecture/allowlists/purity.toml 4->2"
    )


def test_template_change_without_audit_record_fails() -> None:
    template, css = (
        "src/budget_planner/web/templates/home.html",
        "src/budget_planner/web/static/rd/css/app.bundle.css",
    )
    changed = [template, css]
    missing = check_item.check_audit(changed, [])
    assert missing.level == "FAIL"
    assert missing.detail.endswith(f"{template}, {css}")
    assert check_item.check_audit(changed, ["docs/audits/2026-11-24-t-x.md"]).level == "PASS"
    no_frontend = check_item.check_audit(["src/a.py"], [])
    assert no_frontend.line() == "PASS audit: no template or CSS change"


DIFF = """diff --git a/src/budget_planner/services/x.py b/src/budget_planner/services/x.py
--- a/src/budget_planner/services/x.py
+++ b/src/budget_planner/services/x.py
@@ -0,0 +1,4 @@
+def month_window(d):
+    return d  # type: ignore[no-any-return]  # reason
+async def load_rows():
+class Row:
diff --git a/tests/unit/test_x.py b/tests/unit/test_x.py
--- /dev/null
+++ b/tests/unit/test_x.py
@@ -0,0 +1 @@
+def test_month_window():  # noqa: D103
diff --git a/src/gone.py b/src/gone.py
--- a/src/gone.py
+++ /dev/null
@@ -1 +0,0 @@
-def removed():
"""


def test_added_lines_track_the_file_and_skip_deletions() -> None:
    lines = check_item.added_lines(DIFF)
    assert lines[0] == ("src/budget_planner/services/x.py", "def month_window(d):")
    assert lines[-1] == ("tests/unit/test_x.py", "def test_month_window():  # noqa: D103")
    assert len(lines) == 5


def test_suppressions_are_listed_as_warnings() -> None:
    found = [f.line() for f in check_item.suppression_findings(check_item.added_lines(DIFF))]
    assert found == [
        "WARN suppression: src/budget_planner/services/x.py: "
        "return d  # type: ignore[no-any-return]  # reason",
        "WARN suppression: tests/unit/test_x.py: def test_month_window():  # noqa: D103",
    ]


def test_new_src_definitions_flag_canonical_concepts() -> None:
    found = [f.line() for f in check_item.definition_findings(check_item.added_lines(DIFF))]
    assert found == [
        "WARN new-def: src/budget_planner/services/x.py: month_window"
        " (canonical concept: check the Canonical modules table)",
        "WARN new-def: src/budget_planner/services/x.py: load_rows",
        "WARN new-def: src/budget_planner/services/x.py: Row",
    ]


def test_work_branch_is_never_double_prefixed() -> None:
    assert check_item.resolve_work("wi/ui/sourdough/QCI1", "QCI1") == "ui/sourdough"
    assert check_item.resolve_work("ui/sourdough", "QCI1") == "ui/sourdough"
    assert check_item.resolve_work("main", "QCI1", "wi/main/QCI1") == "main"
    assert check_item.resolve_work("wi/x/OTHER", "QCI1") == "wi/x/OTHER"


def test_work_branch_of_an_issue_item_drops_the_hash() -> None:
    assert check_item.resolve_work("wi/feat/x/703", "#703") == "feat/x"
    assert check_item.resolve_work("wi/feat/x/T-MT91", "T-MT91") == "feat/x"
    assert check_item.resolve_work("wi/feat/x/7031", "#703") == "wi/feat/x/7031"


def test_hotspots_flag_allows_listed_scribe_files_and_reports_them() -> None:
    changed = ["docs/CHANGELOG.md", "docs/plans/v3/tasks.md"]
    only = check_item.check_hotspots(changed, [], ["docs/CHANGELOG.md"])
    assert only.line() == (
        "FAIL hotspots: scribe-owned, not listed literally in --owned: docs/plans/v3/tasks.md"
    )
    both = check_item.check_hotspots(changed, [], ["docs/CHANGELOG.md", "docs/plans/*/tasks.md"])
    assert both.line() == (
        "PASS hotspots: allowed via --hotspots: docs/CHANGELOG.md, docs/plans/v3/tasks.md"
    )


def test_allowlist_total_can_skip_the_framework_section() -> None:
    text = '[[entry]]\npath = "a"\n\n[[framework]]\npath = "b"\ncount = 2\n'
    assert check_item.allowlist_total(text) == 3
    assert check_item.allowlist_total(text, skip="framework") == 1


def test_framework_row_growth_fails_unless_allowed() -> None:
    path = "tests/architecture/allowlists/functional_first.toml"
    totals, framework = {path: (4, 6)}, {path: (1, 3)}
    failing = check_item.check_allowlists(totals, framework)
    assert failing.line() == f"FAIL allowlists: rose: {path} 4->6"
    warned = check_item.check_allowlists(totals, framework, allow_framework=True)
    assert warned.line() == f"WARN allowlists: framework rows added: {path} 1->3"


def test_allowed_framework_flag_does_not_hide_other_growth() -> None:
    path = "tests/architecture/allowlists/functional_first.toml"
    finding = check_item.check_allowlists({path: (4, 7)}, {path: (1, 3)}, allow_framework=True)
    assert finding.line() == f"FAIL allowlists: rose: {path} 3->4"


def test_docs_impact_values_pass_and_fail() -> None:
    f = check_item.check_docs_impact
    assert f("none", [], []).line() == "PASS docs-impact: none declared"
    assert f("adr-new", ["docs/adr/0160-x.md"], ["docs/adr/0160-x.md"]).level == "PASS"
    assert f("adr-new", ["docs/adr/0150-x.md"], []).line() == (
        "FAIL docs-impact: adr-new declared but the diff has no a new docs/adr/NNNN-*.md"
    )
    assert f("adr-new", ["docs/adr/README.md"], ["docs/adr/README.md"]).level == "FAIL"
    assert f("adr-amend", ["docs/adr/0150-x.md"], []).level == "PASS"
    assert f("adr-amend", ["src/a.py"], []).level == "FAIL"
    assert f("requirements", ["docs/requirements.md"], []).level == "PASS"
    assert f("requirements", ["docs/other.md"], []).level == "FAIL"
    assert f("reference", ["docs/reference/a/b.md"], []).level == "PASS"
    assert f("reference", ["docs/guide.md"], []).level == "FAIL"
    assert f("bogus", [], []).line() == "FAIL docs-impact: unknown docs impact: bogus"


def test_issue_acceptance_needs_every_criterion_ticked() -> None:
    assert check_item.check_issue_acceptance([True, True]).line() == (
        "PASS issue-ac: 2 criteria ticked"
    )
    assert check_item.check_issue_acceptance([True, False, False]).line() == (
        "FAIL issue-ac: 2 of 3 criteria not ticked"
    )
    assert check_item.check_issue_acceptance([]).level == "FAIL"


def test_closes_keyword_names_the_issue() -> None:
    assert check_item.check_closes("feat(X): y\n\nCloses #12\n", 12).line() == "PASS closes: #12"
    assert check_item.check_closes("Closes #123", 12).level == "FAIL"
    assert (
        check_item.check_closes("refs #12", 12).line() == "FAIL closes: no commit says 'Closes #12'"
    )


def test_nul_separated_paths_keep_spaces() -> None:
    path = "docs/application_redesign_handoff/mockups/Rising Dough Redesign.dc.html"
    names = check_item.split_z(f"{path}\0src/a.py\0")
    assert names == [path, "src/a.py"]
    assert check_item.check_owned(names, [path, "src/a.py"]).line().startswith("PASS owned")


_STATUS = "- **Status**: Accepted"
_ADR = "docs/adr/0130-prevention.md"


def _fail(path: str = _ADR) -> list[str]:
    return [
        f"{path}: frozen ADR changed outside its status line and link targets "
        "(edit docs/reference/ instead; ADR-0156 §7)"
    ]


def test_frozen_adr_status_line_change_passes() -> None:
    f = check_item.frozen_adr_problems
    hunk = ["-- **Status**: Accepted", "+- **Status**: Superseded"]
    assert f({"0130-prevention"}, {_ADR: [hunk]}) == []
    assert f({"0130-prevention"}, {"docs/adr/0001-other.md": [["+anything"]]}) == []
    assert f(set(), {_ADR: [["+anything"]]}) == []


def test_frozen_adr_link_target_only_change_passes() -> None:
    hunk = ["-See [a](../plans/x.md) and [b](y.md).", "+See [a](https://h/x.md) and [b](z.md)."]
    assert check_item.frozen_adr_problems({"0130-prevention"}, {_ADR: [hunk]}) == []


def test_frozen_adr_link_text_change_fails() -> None:
    hunk = ["-See [a](x.md).", "+See [renamed](y.md)."]
    assert check_item.frozen_adr_problems({"0130-prevention"}, {_ADR: [hunk]}) == _fail()


def test_frozen_adr_prose_change_fails() -> None:
    hunk = ["-See [a](x.md) now.", "+See [a](y.md) later."]
    f = check_item.frozen_adr_problems
    assert f({"0130-prevention"}, {_ADR: [hunk]}) == _fail()
    assert check_item.check_frozen_adrs({"0130-prevention"}, {_ADR: [hunk]}).level == "FAIL"
    assert (
        check_item.check_frozen_adrs(set(), {_ADR: [hunk]}).line() == "PASS frozen-adrs: 0 frozen"
    )


def test_frozen_adr_unequal_line_count_fails() -> None:
    hunk = ["-[a](x.md)", "+[a](y.md)", "+a new rule"]
    assert check_item.frozen_adr_problems({"0130-prevention"}, {_ADR: [hunk]}) == _fail()
    assert check_item.frozen_adr_problems({"0130-prevention"}, {_ADR: [["+[a](y.md)"]]}) == _fail()


def test_changed_hunks_splits_signed_lines_per_hunk() -> None:
    diff = (
        "--- a/docs/adr/a.md\n+++ b/docs/adr/a.md\n@@ -1 +1 @@\n-old\n+new\n@@ -5 +5 @@\n-x\n+y\n"
    )
    assert check_item.changed_hunks(diff) == {"docs/adr/a.md": [["-old", "+new"], ["-x", "+y"]]}


def test_load_frozen_reads_stems() -> None:
    assert check_item.load_frozen('frozen = ["0130-x"]') == {"0130-x"}
    assert check_item.load_frozen("") == set()


def test_docs_threshold_needs_a_declared_impact() -> None:
    f = check_item.docs_impact_problems
    assert f(["uv.lock", "src/a.py"], "none") == [
        "docs impact none but uv.lock changed: "
        "declare ADR new/amend or requirements, or add 'Docs impact justification: <text>' "
        "to the issue"
    ]
    assert f(["uv.lock"], "requirements") == []
    assert f(["src/a.py"], "none") == []
    assert f([".github/workflows/ci.yml", "terraform/main.tf"], "none")
    assert f(["src/budget_planner/domain/ports.py"], "none")
    assert f(["pyproject.toml"], None) == []


def test_adapters_count_only_when_the_file_is_new() -> None:
    adapter = "src/budget_planner/adapters/mail/x.py"
    assert check_item.impact_paths([adapter, "uv.lock"], []) == ["uv.lock"]
    assert check_item.impact_paths([adapter], [adapter]) == [adapter]


def test_threshold_findings_warn_without_issue_and_pass_with_impact() -> None:
    f = check_item.impact_findings
    assert f(["uv.lock"], None)[0].level == "WARN"
    assert f(["src/a.py"], None) == []
    assert f(["uv.lock"], "requirements")[0].line() == "PASS docs-threshold: requirements"
    assert f(["uv.lock"], "none")[0].level == "FAIL"


def _tier(rc: int, findings: list[object], changed: list[str]) -> int:
    return int(check_item.review_tier(rc, findings, changed))


def test_tier_zero_for_docs_and_tests_only() -> None:
    ok = [check_item.Finding("PASS", "ahead")]
    assert _tier(0, ok, ["docs/reference/x.md", "tests/unit/test_x.py"]) == 0
    assert _tier(0, ok, []) == 1


def test_tier_one_for_code_gates_config_and_templates() -> None:
    ok = [check_item.Finding("PASS", "ahead")]
    for path in (
        "src/budget_planner/services/a.py",
        "src/budget_planner/web/static/app.css",
        "src/budget_planner/web/templates/x.html",
        "README.md",
        "scripts/x.py",
        ".claude/agents/reviewer.md",
        "CLAUDE.md",
        "tests/architecture/allowlists/x.toml",
        "tests/architecture/data/x",
        ".github/workflows/pr.yml",
        "justfile",
        "pyproject.toml",
        "tests/conftest.py",
        "tests/unit/conftest.py",
        "tests/unit/fixtures/a.txt",
        "docs/x.json",
    ):
        assert _tier(0, ok, ["docs/a.md", path]) == 1, path


def test_tier_one_on_failure_or_any_warn() -> None:
    docs = ["docs/a.md"]
    assert _tier(1, [check_item.Finding("FAIL", "owned")], docs) == 1
    new_def = check_item.definition_findings([("src/budget_planner/a.py", "def pub():")])
    assert _tier(0, new_def, ["tests/unit/test_a.py"]) == 1
    supp = check_item.suppression_findings([("tests/a.py", "x = 1  # noqa: E501  # why")])
    assert _tier(0, supp, ["tests/a.py"]) == 1
    assert _tier(0, [check_item.Finding("WARN", "owned")], docs) == 1


def test_adr_new_matches_numbered_and_draft_names() -> None:
    assert check_item._ADR_NEW.match("docs/adr/NNNN-x.md")
    assert check_item._ADR_NEW.match("docs/adr/0177-x.md")
    assert not check_item._ADR_NEW.match("docs/adr/README.md")
    draft = ["docs/adr/NNNN-x.md"]
    finding = check_item.check_docs_impact("adr-new", draft, draft)
    assert finding.level == "PASS"


_CLASSES = {"auth": ["src/budget_planner/services/auth.py"], "migrations": ["migrations/*"]}


def test_risk_declared_class_passes() -> None:
    got = check_item.risk_findings(["migrations/0099_x.sql"], _CLASSES, ["migrations"])
    assert [f.line() for f in got] == ["PASS risk-class: migrations declared in the run charter"]


def test_risk_undeclared_class_fails() -> None:
    got = check_item.risk_findings(
        ["migrations/0099_x.sql", "src/budget_planner/services/auth.py"], _CLASSES, ["auth"]
    )
    assert [f.line() for f in got] == [
        "PASS risk-class: auth declared in the run charter",
        "FAIL risk-class: migrations not declared in the run charter (migrations/0099_x.sql)",
    ]


def test_risk_no_charter_warns_with_classes() -> None:
    got = check_item.risk_findings(["migrations/0099_x.sql"], _CLASSES, None)
    assert [f.line() for f in got] == [
        "WARN risk-class: no run charter; risk classes not checked (migrations)"
    ]


def test_risk_no_match_passes() -> None:
    got = check_item.risk_findings(["docs/a.md"], _CLASSES, None)
    assert [f.line() for f in got] == ["PASS risk-class: no risk-class path changed"]
    assert check_item.risk_findings(["docs/a.md"], _CLASSES, [])[0].level == "PASS"


def test_risk_classes_toml_is_well_formed() -> None:
    classes = check_item.load_risk_classes()
    assert set(classes) == {"csp-headers", "infra-drill-workflows", "migrations", "auth"}
    assert all(globs for globs in classes.values())
    got = check_item.risk_findings(["migrations/0001_schema_meta.sql"], classes, [])
    assert got[0].level == "FAIL"


def test_read_charter_from_ledger(tmp_path: Path) -> None:
    state = tmp_path / ".cache/budget-orch/r1/state.json"
    state.parent.mkdir(parents=True)
    state.write_text('{"charter": ["auth"]}')
    assert check_item.read_charter("r1", home=tmp_path) == ["auth"]
    assert check_item.read_charter("nope", home=tmp_path) is None
    assert check_item.read_charter("", home=tmp_path) is None


def test_every_auth_like_source_file_is_classified() -> None:
    out = subprocess.run(  # fixed git argv, test only
        ["git", "ls-files", "src/*.py"],  # noqa: S607  # git on PATH
        capture_output=True,
        text=True,
        check=True,
        cwd=ROOT,
    ).stdout.split()
    word = re.compile(
        r"login|session|password|invite|token|csrf|reauth|webauthn|setup|security|users|rate_limit"
    )
    classes = check_item.load_risk_classes()
    unclassified = [
        p
        for p in out
        if word.search(p) and check_item.risk_findings([p], classes, None)[0].level == "PASS"
    ]
    assert unclassified == []


def test_justification_turns_the_threshold_fail_into_pass() -> None:
    f = check_item.impact_findings
    assert f(["uv.lock"], "none", "lockfile bump only")[0].line() == (
        "PASS docs-threshold: justified: lockfile bump only"
    )
    assert f(["uv.lock"], "none", "")[0].level == "FAIL"
    assert f(["uv.lock"], "none")[0].level == "FAIL"


def test_justification_is_read_from_body_or_comment_case_insensitively() -> None:
    f = check_item.justification
    assert f(["intro\nDocs impact justification: Moves files, no rule.\n"]) == (
        "Moves files, no rule."
    )
    assert f(["x", "docs IMPACT Justification:   only comment "]) == "only comment"
    assert f(["Docs impact justification:   "]) == ""
    assert f(["nothing here"]) == ""
