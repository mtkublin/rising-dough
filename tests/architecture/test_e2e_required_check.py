"""e2e runs on every PR to main inside pr.yml; the one required check is ``pr-gate`` (ADR-0177).

``pr-gate`` is the status-check context of the ``protect-main`` ruleset, so it must be the only
entry in ``scripts/check_github_settings.py`` ``REQUIRED_CHECKS`` (the operator-run G17b check).
"""

from __future__ import annotations

import ast
from typing import Any

import yaml

from tests.architecture._ratchet import REPO_ROOT

E2E_JOB_NAME = "tests/e2e (Chromium, Playwright container)"


def _workflow() -> dict[Any, Any]:
    loaded = yaml.safe_load((REPO_ROOT / ".github/workflows/e2e.yml").read_text())
    assert isinstance(loaded, dict)
    return loaded


def _required_checks() -> tuple[str, ...]:
    tree = ast.parse((REPO_ROOT / "scripts/check_github_settings.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "REQUIRED_CHECKS" for t in node.targets
        ):
            value = ast.literal_eval(node.value)
            return tuple(value)
    raise AssertionError("REQUIRED_CHECKS not found")


def test_pr_gate_is_the_only_required_check() -> None:
    jobs = _workflow()["jobs"]
    assert isinstance(jobs, dict)

    assert jobs["e2e"]["name"] == E2E_JOB_NAME
    assert _required_checks() == ("pr-gate",)
    pr = yaml.safe_load((REPO_ROOT / ".github/workflows/pr.yml").read_text())
    assert pr["jobs"]["pr-gate"]["name"] == "pr-gate"


def test_e2e_runs_on_pull_requests_through_pr_workflow() -> None:
    """ADR-0177 section 3: no push or pull_request trigger of its own; pr.yml calls it."""
    triggers = _workflow()[True]  # YAML 1.1 parses the key `on` as True
    assert isinstance(triggers, dict)
    assert set(triggers) == {"workflow_call", "workflow_dispatch"}

    pr = yaml.safe_load((REPO_ROOT / ".github/workflows/pr.yml").read_text())
    pr_triggers = pr[True]
    assert set(pr_triggers) == {"pull_request", "workflow_dispatch"}
    assert pr_triggers["pull_request"] == {"branches": ["main"]}
    assert pr["jobs"]["e2e"]["uses"] == "./.github/workflows/e2e.yml"
    assert "e2e" in pr["jobs"]["pr-gate"]["needs"]
