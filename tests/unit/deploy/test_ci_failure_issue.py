"""scripts/ci/ci_failure_issue.py: create-vs-comment decision and body (T-CS10)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "ci_failure_issue", Path(__file__).parents[3] / "scripts" / "ci" / "ci_failure_issue.py"
)
assert _SPEC
assert _SPEC.loader
mod = importlib.util.module_from_spec(_SPEC)
sys.modules["ci_failure_issue"] = mod
_SPEC.loader.exec_module(mod)


def test_creates_when_no_issue_has_the_title() -> None:
    issues = [{"number": 7, "title": "Shifted-clock or main CI failing again"}]
    assert mod.plan(issues, body="b") == mod.Action("create", None, "b")


def test_creates_when_list_is_empty() -> None:
    assert mod.plan([], body="b") == mod.Action("create", None, "b")


def test_comments_on_lowest_numbered_exact_title() -> None:
    issues = [
        {"number": 31, "title": mod.TITLE},
        {"number": 12, "title": mod.TITLE},
        {"number": 5, "title": "other"},
    ]
    assert mod.plan(issues, body="b") == mod.Action("comment", 12, "b")


def test_body_nightly_and_push() -> None:
    nightly = mod.render_body(
        event="schedule", ref="refs/heads/main", sha="0123456789abcdef", run_url="https://x/1"
    )
    assert nightly.startswith("CI failed (nightly schedule) at `0123456789`.\n\nRun: https://x/1\n")
    push = mod.render_body(event="push", ref="main", sha="abcdef0123456", run_url="u")
    assert push.startswith("CI failed (push on main) at `abcdef0123`.")


def test_plan_matches_a_custom_title_only() -> None:
    issues = [{"number": 3, "title": mod.TITLE}, {"number": 9, "title": "Weekly"}]
    assert mod.plan(issues, body="b", title="Weekly") == mod.Action("comment", 9, "b")
    assert mod.plan(issues, body="b", title="Other") == mod.Action("create", None, "b")
