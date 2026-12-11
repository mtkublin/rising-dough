"""No workflow may run on the public `feedback-snapshots` branch (T-FB08, ADR-0182).

Snapshots are user HTML on a public orphan branch: CI must never build or execute them, and a
push there must not cost a runner. Every `push`, `pull_request`, `pull_request_target`, `create`
and `workflow_run` trigger of every workflow is checked: no filter, or a filter that matches the
branch, fails. A `tags`-only push filter never matches a branch.
"""

from __future__ import annotations

from collections.abc import Mapping
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import pytest
import yaml

BRANCH = "feedback-snapshots"
WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
BRANCH_TRIGGERS = ("push", "pull_request", "pull_request_target", "workflow_run")


def _glob(pattern: str, name: str) -> bool:
    """GitHub filter glob: `**` crosses `/`, `*` does not; the name has no `/`, so fnmatch fits."""
    return fnmatchcase(name, pattern.replace("**", "*"))


def _selected(patterns: list[str], name: str) -> bool:
    """GitHub semantics: the last matching pattern wins, a `!` pattern excludes."""
    matched = False
    for pattern in patterns:
        negate = pattern.startswith("!")
        if _glob(pattern.lstrip("!"), name):
            matched = not negate
    return matched


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    return [value] if isinstance(value, str) else [str(v) for v in value]


def matches_branch(trigger: str, config: Any, name: str = BRANCH) -> bool:
    """Could this trigger start a run for a ref/branch called `name`?"""
    if trigger == "create":
        return True  # fires for any branch or tag creation and takes no filter
    cfg: Mapping[str, Any] = config if isinstance(config, Mapping) else {}
    branches = _as_list(cfg.get("branches"))
    ignore = _as_list(cfg.get("branches-ignore"))
    if trigger == "push" and cfg.get("tags") is not None and not branches and not ignore:
        return False  # tags-only filter: branch pushes never match
    if branches:
        return _selected(branches, name)
    if ignore:
        return not any(_glob(p, name) for p in ignore)
    return True


def offending(on: Any, name: str = BRANCH) -> list[str]:
    """Triggers of one workflow's `on:` value that could match the branch."""
    if isinstance(on, str):
        on = {on: None}
    elif isinstance(on, list):
        on = dict.fromkeys(on)
    if not isinstance(on, Mapping):
        return []
    return [
        t
        for t, cfg in on.items()
        if (t == "create" or t in BRANCH_TRIGGERS) and matches_branch(t, cfg, name)
    ]


def _on(doc: Mapping[Any, Any]) -> Any:
    # YAML 1.1 reads the bare key `on` as boolean True.
    return doc.get("on", doc.get(True))


def _workflow_files() -> list[Path]:
    return sorted(WORKFLOWS.glob("*.yml"))


@pytest.mark.parametrize("path", _workflow_files(), ids=lambda p: p.name)
def test_no_trigger_matches_feedback_snapshots(path: Path) -> None:
    doc = yaml.safe_load(path.read_text())
    assert offending(_on(doc)) == [], f"{path.name} would run on {BRANCH}"


def test_workflows_found() -> None:
    assert len(_workflow_files()) > 10


@pytest.mark.parametrize(
    ("on_block", "expected"),
    [
        ("push", ["push"]),
        (["push", "workflow_dispatch"], ["push"]),
        ({"push": None}, ["push"]),
        ({"push": {"branches": ["**"]}}, ["push"]),
        ({"push": {"branches": ["feedback-*"]}}, ["push"]),
        ({"push": {"branches-ignore": ["main"]}}, ["push"]),
        ({"push": {"branches": ["*", "!feedback-snapshots"]}}, []),
        ({"push": {"branches": ["main"]}}, []),
        ({"push": {"tags": ["v*"]}}, []),
        ({"pull_request": {"types": ["opened"]}}, ["pull_request"]),
        ({"pull_request": {"branches": ["main"]}}, []),
        ({"create": None}, ["create"]),
        ({"workflow_run": {"workflows": ["x"]}}, ["workflow_run"]),
        ({"workflow_run": {"workflows": ["x"], "branches": ["main"]}}, []),
        ({"workflow_dispatch": None, "schedule": [{"cron": "0 0 * * 1"}]}, []),
    ],
)
def test_matcher_cases(on_block: Any, expected: list[str]) -> None:
    assert offending(on_block) == expected
