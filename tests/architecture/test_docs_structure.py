"""Docs structure guards (docs-diet ADR sections 1 and 2, T-DD07, T-DD12).

* ``docs/`` top level matches the target structure; transitional entries are explicit and
  fail once they no longer exist, so the list only shrinks.
* A plan whose tasks are all done is deleted.
* No test or script reads ``docs/plans/**``.
* Design handoff markup is hidden from search (``.rgignore``).
* ``CLAUDE.md`` and the searchable docs stay under a word budget (ratchet in both directions,
  ``tests/architecture/data/docs_budget.toml``; 5% tolerance on the way down).
"""

from __future__ import annotations

import ast
import subprocess
import tomllib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BUDGET_FILE = Path(__file__).resolve().parent / "data" / "docs_budget.toml"
SELF = "tests/architecture/test_docs_structure.py"

TARGET_TOP_LEVEL = frozenset(
    {"requirements.md", "adr", "reference", "plans", "audits", "design", "CHANGELOG.md"}
)
# Current extras, each deleted by the named task; a stale entry fails the guard.
TRANSITIONAL_TOP_LEVEL: dict[str, str] = {}

# Readers that exist today. Each is retired with its task; a stale entry fails the guard.
# (scripts/issues/import_backlog.py reads plans through module constants, not literals in the
# call, so this scan does not see it; T-DD05 deletes it.)
PLAN_READERS: dict[str, str] = {}

# Closed plans that still exist; each is deleted by the named task. Stale entry = fail.
TRANSITIONAL_CLOSED_PLANS: dict[str, str] = {}

RGIGNORE_LINES = (
    "docs/design/**/*.html",
    "docs/design/**/*.css",
    "docs/design/**/*.js",
)
READ_CALLS = frozenset(
    {"open", "read_text", "read_bytes", "Path", "glob", "rglob", "iterdir", "walk", "listdir"}
)
PLANS = "docs/plans"
WORD_TOLERANCE = 0.05


def unexpected_top_level(entries: Iterable[str], transitional: Iterable[str]) -> list[str]:
    """Top-level names that are neither target nor transitional.

    Hidden names (``.DS_Store`` and other dotfiles) are OS or editor metadata, not docs
    structure, so they are never reported.
    """
    allowed = TARGET_TOP_LEVEL | set(transitional)
    return sorted(e for e in entries if not e.startswith(".") and e not in allowed)


def stale_transitional(entries: Iterable[str], transitional: Iterable[str]) -> list[str]:
    present = set(entries)
    return sorted(t for t in transitional if t not in present)


def closed_plans(plans_dir: Path) -> list[str]:
    """Plans with task headings where every heading is done (no open marker)."""
    closed = []
    for tasks in sorted(plans_dir.glob("*/tasks.md")):
        headings = [
            ln for ln in tasks.read_text(encoding="utf-8").splitlines() if ln.startswith("###")
        ]
        if headings and not any("◻" in h for h in headings):
            closed.append(tasks.parent.name)
    return closed


def _call_name(node: ast.Call) -> str:
    fn = node.func
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return fn.id if isinstance(fn, ast.Name) else ""


def _div_chain(node: ast.AST) -> list[str] | None:
    """String parts of ``a / "docs" / "plans"``-style chains, None if not a division."""
    if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)):
        return None
    parts: list[str] = []
    cur: ast.AST = node
    while isinstance(cur, ast.BinOp) and isinstance(cur.op, ast.Div):
        if isinstance(cur.right, ast.Constant) and isinstance(cur.right.value, str):
            parts.append(cur.right.value)
        cur = cur.left
    if isinstance(cur, ast.Constant) and isinstance(cur.value, str):
        parts.append(cur.value)
    return parts[::-1]


def plan_read_lines(source: str) -> list[int]:
    """Lines where a read/open/Path call (or a path join) names docs/plans in a literal."""
    hits: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and _call_name(node) in READ_CALLS:
            for sub in ast.walk(node):
                if (
                    isinstance(sub, ast.Constant)
                    and isinstance(sub.value, str)
                    and PLANS in sub.value.replace("\\", "/")
                ):
                    hits.add(node.lineno)
        chain = _div_chain(node) if isinstance(node, ast.BinOp) else None
        if isinstance(node, ast.BinOp) and chain and PLANS in "/".join(chain).replace("\\", "/"):
            hits.add(node.lineno)
    return sorted(hits)


def rgignore_missing(text: str) -> list[str]:
    lines = {ln.strip() for ln in text.splitlines()}
    return [p for p in RGIGNORE_LINES if p not in lines]


def word_count(text: str) -> int:
    return len(text.split())


def _tracked(*patterns: str) -> list[str]:
    out = subprocess.run(  # noqa: S603 - fixed git argv, patterns are literals in this file
        ["git", "ls-files", "-z", "--", *patterns],  # noqa: S607 - git on PATH, as in the hooks
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [p for p in out.split("\0") if p]


def searchable_docs(paths: Iterable[str]) -> list[str]:
    """Tracked docs/**/*.md and *.txt outside adr, requirements.md and design."""
    return [
        p
        for p in paths
        if p.startswith("docs/")
        and p.endswith((".md", ".txt"))
        and not p.startswith(("docs/adr/", "docs/design/"))
        and p != "docs/requirements.md"
    ]


def count_words(paths: Iterable[str], root: Path) -> int:
    total = 0
    for p in paths:
        f = root / p
        if f.is_file():
            total += word_count(f.read_text(encoding="utf-8", errors="replace"))
    return total


BUDGET_KEYS = frozenset({"claude_md_words", "searchable_docs_baseline", "growth"})


def docs_budget(budget: dict[str, Any]) -> int:
    """Searchable-docs budget: release baseline plus the signed per-item growth entries."""
    unknown = sorted(set(budget) - BUDGET_KEYS)
    assert not unknown, (
        f"unknown key(s) in {BUDGET_FILE.name}: {unknown}: the old single-line format is gone, "
        'move your delta into a [growth] line ("#<issue>" = { words = N, reason = "..." })'
    )
    growth = budget.get("growth", {})
    for key, entry in growth.items():
        assert isinstance(entry, dict), (
            f'growth {key}: expected a table ("#<issue>" = {{ words = N, reason = "..." }}), '
            f"got {type(entry).__name__}; a top-level legacy key such as searchable_docs_words "
            "appended after [growth] lands here, delete it and add a measured growth line"
        )
        assert isinstance(entry.get("words"), int), f"growth {key}: words must be an integer"
        assert str(entry.get("reason", "")).strip(), f"growth {key}: a reason is required"
    return int(budget["searchable_docs_baseline"]) + sum(int(e["words"]) for e in growth.values())


def budget_verdict(name: str, current: int, baseline: int) -> str | None:
    if current > baseline:
        return f"{name} is {current} words, over the baseline {baseline}: shrink it."
    if current < baseline * (1 - WORD_TOLERANCE):
        return (
            f"{name} is {current} words, more than 5% under the baseline {baseline}: "
            f"lower the baseline in {BUDGET_FILE.name} to {current}."
        )
    return None


# --- guards on the real repo ---------------------------------------------------------------


def test_docs_top_level_matches_target() -> None:
    entries = [p.name for p in (REPO_ROOT / "docs").iterdir()]
    assert unexpected_top_level(entries, TRANSITIONAL_TOP_LEVEL) == [], (
        "docs/ top level must be requirements.md, adr/, reference/, plans/, audits/, design/, "
        "CHANGELOG.md (docs-diet ADR section 2)"
    )
    assert stale_transitional(entries, TRANSITIONAL_TOP_LEVEL) == [], (
        "transitional docs/ entry no longer exists: delete it from TRANSITIONAL_TOP_LEVEL"
    )


def test_no_closed_plan() -> None:
    closed = closed_plans(REPO_ROOT / "docs" / "plans")
    new = sorted(set(closed) - set(TRANSITIONAL_CLOSED_PLANS))
    assert new == [], f"closed plan: move durable facts up, delete the dir: {new}"
    stale = sorted(set(TRANSITIONAL_CLOSED_PLANS) - set(closed))
    assert stale == [], f"TRANSITIONAL_CLOSED_PLANS entry is gone or open: delete it: {stale}"


def _reader_files() -> dict[str, list[int]]:
    found: dict[str, list[int]] = {}
    for rel in _tracked("tests/**/*.py", "scripts/**/*.py"):
        if rel == SELF:
            continue
        lines = plan_read_lines((REPO_ROOT / rel).read_text(encoding="utf-8"))
        if lines:
            found[rel] = lines
    return found


def test_no_test_or_script_reads_plans() -> None:
    found = _reader_files()
    new = sorted(set(found) - set(PLAN_READERS))
    assert new == [], f"reads docs/plans/** (plans are prose, not data): {new}"
    stale = sorted(set(PLAN_READERS) - set(found))
    assert stale == [], f"PLAN_READERS entry no longer reads plans: delete it: {stale}"


def test_rgignore_hides_design_markup() -> None:
    text = (REPO_ROOT / ".rgignore").read_text(encoding="utf-8")
    assert rgignore_missing(text) == []


def test_word_budgets() -> None:
    budget = tomllib.loads(BUDGET_FILE.read_text(encoding="utf-8"))
    claude = count_words(["CLAUDE.md"], REPO_ROOT)
    docs = count_words(searchable_docs(_tracked("docs")), REPO_ROOT)
    problems = [
        v
        for v in (
            budget_verdict("CLAUDE.md", claude, budget["claude_md_words"]),
            budget_verdict("searchable docs", docs, docs_budget(budget)),
        )
        if v
    ]
    assert problems == []


# --- value tests for the helpers -----------------------------------------------------------


def test_top_level_extra_dir_fails_and_stale_entry_fails() -> None:
    base = sorted(TARGET_TOP_LEVEL)
    assert unexpected_top_level([*base, "scratch"], ["runs"]) == ["scratch"]
    assert unexpected_top_level([*base, "runs"], ["runs"]) == []
    assert stale_transitional(base, ["runs"]) == ["runs"]
    assert stale_transitional([*base, "runs"], ["runs"]) == []


def test_top_level_ignores_hidden_files_such_as_ds_store() -> None:
    base = sorted(TARGET_TOP_LEVEL)
    assert unexpected_top_level([*base, ".DS_Store"], []) == []
    assert unexpected_top_level([*base, ".DS_Store", "scratch"], []) == ["scratch"]


def test_top_level_passes_with_real_ds_store_in_docs(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    for name in sorted(TARGET_TOP_LEVEL):
        if name.endswith(".md"):
            (docs / name).write_text("x", encoding="utf-8")
        else:
            (docs / name).mkdir()
    (docs / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")
    entries = [p.name for p in docs.iterdir()]
    assert ".DS_Store" in entries
    assert unexpected_top_level(entries, TRANSITIONAL_TOP_LEVEL) == []
    (docs / "scratch").mkdir()
    entries = [p.name for p in docs.iterdir()]
    assert unexpected_top_level(entries, TRANSITIONAL_TOP_LEVEL) == ["scratch"]


def test_closed_plan_detected_open_plan_kept(tmp_path: Path) -> None:
    for name, body in {
        "done": "### ✅ T-1 a\n### ✅ T-2 b\n",
        "open": "### ✅ T-1 a\n### ◻ T-2 b\n",
        "empty": "no headings\n",
    }.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "tasks.md").write_text(body, encoding="utf-8")
    assert closed_plans(tmp_path) == ["done"]


def test_reader_call_flagged_plain_string_not() -> None:
    read = 'from pathlib import Path\nx = Path("docs/plans/v1/tasks.md").read_text()\n'
    opened = 'f = open("docs/plans/a/b.md")\n'
    joined = 'p = root / "docs" / "plans" / "x.md"\n'
    plain = 'NAME = "docs/plans/v1/tasks.md"\nassert "docs/plans/x" in msg\n'
    assert plan_read_lines(read) == [2]
    assert plan_read_lines(opened) == [1]
    assert plan_read_lines(joined) == [1]
    assert plan_read_lines(plain) == []


def test_rgignore_missing_reports_exact_lines() -> None:
    assert rgignore_missing("# c\ndocs/design/**/*.html\n") == [
        "docs/design/**/*.css",
        "docs/design/**/*.js",
    ]
    assert rgignore_missing("\n".join(RGIGNORE_LINES)) == []


def test_searchable_docs_selection() -> None:
    paths = [
        "docs/adr/0001-x.md",
        "docs/requirements.md",
        "docs/design/a/README.md",
        "docs/plans/p/tasks.md",
        "docs/initial_reqirements.txt",
        "docs/reference/guards.md",
        "docs/reference/x.toml",
        "src/a.md",
    ]
    assert searchable_docs(paths) == [
        "docs/plans/p/tasks.md",
        "docs/initial_reqirements.txt",
        "docs/reference/guards.md",
    ]


def test_count_words_and_budget_verdict(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("one two\nthree", encoding="utf-8")
    (tmp_path / "b.md").write_text("four", encoding="utf-8")
    assert count_words(["a.md", "b.md", "missing.md"], tmp_path) == 4
    assert budget_verdict("x", 101, 100) is not None
    assert budget_verdict("x", 100, 100) is None
    assert budget_verdict("x", 96, 100) is None
    assert "lower the baseline" in (budget_verdict("x", 94, 100) or "")


def test_docs_budget_sums_growth_entries() -> None:
    parsed = tomllib.loads(
        "searchable_docs_baseline = 1000\n[growth]\n"
        'T-A1 = { words = 50, reason = "audit record" }\n'
        'T-B2 = { words = -20, reason = "record deleted" }\n'
        '"#703" = { words = 7, reason = "issue-number key (T-ids stay valid)" }\n'
    )
    assert sorted(parsed["growth"]) == ["#703", "T-A1", "T-B2"]
    assert docs_budget(parsed) == 1037
    assert docs_budget({"searchable_docs_baseline": 7}) == 7
    with pytest.raises(AssertionError) as exc:
        docs_budget({"searchable_docs_baseline": 1, "searchable_docs_words": 5})
    assert str(exc.value).startswith(
        "unknown key(s) in docs_budget.toml: ['searchable_docs_words']: "
        "the old single-line format is gone, move your delta into a [growth] line"
    )
    with pytest.raises(AssertionError) as int_exc:
        docs_budget({"searchable_docs_baseline": 1, "growth": {"searchable_docs_words": 67967}})
    assert str(int_exc.value).startswith(
        "growth searchable_docs_words: expected a table "
        '("#<issue>" = { words = N, reason = "..." }), '
        "got int; a top-level legacy key such as searchable_docs_words appended after [growth] "
        "lands here, delete it and add a measured growth line"
    )
    with pytest.raises(AssertionError, match="reason is required"):
        docs_budget({"searchable_docs_baseline": 1, "growth": {"T-C": {"words": 1, "reason": " "}}})
