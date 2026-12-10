"""T-CS16 (audit D8/D9): a run lints Terraform once; PRs list no call-only apply job. Static."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[3] / ".github" / "workflows"
TERRAFORM = "./.github/workflows/terraform.yml"

# (workflow, job) -> value of `with.lint` (absent = default true = this call lints).
CALLS: dict[tuple[str, str], bool] = {
    ("drill.yml", "apply"): True,
    ("drill.yml", "apply-baseline"): False,
    ("drill.yml", "apply-upgrade"): False,
    ("drill.yml", "apply-rollback"): False,
    ("drill.yml", "teardown"): False,
    ("release.yml", "tf-apply-prod"): False,
    ("restore-drill.yml", "apply"): True,
    ("restore-drill.yml", "destroy"): False,
    ("replace-rehearsal.yml", "apply-empty"): True,
    ("replace-rehearsal.yml", "apply-seed"): False,
    ("replace-rehearsal.yml", "apply-replace"): False,
    ("replace-rehearsal.yml", "teardown"): False,
    ("rollback.yml", "apply"): True,
    ("drill-sweeper.yml", "destroy"): False,
}


def _load(name: str) -> dict[Any, Any]:
    loaded: dict[Any, Any] = yaml.safe_load((WORKFLOWS / name).read_text())
    return loaded


def test_every_terraform_call_is_in_the_table() -> None:
    found = {
        (path.name, job_id)
        for path in WORKFLOWS.glob("*.yml")
        for job_id, job in _load(path.name)["jobs"].items()
        if job.get("uses") == TERRAFORM
    }
    assert found == set(CALLS)


@pytest.mark.parametrize(("key", "lints"), CALLS.items(), ids=str)
def test_call_lint_flag(key: tuple[str, str], lints: bool) -> None:
    job = _load(key[0])["jobs"][key[1]]
    assert job["with"].get("lint", True) is lints


def test_one_lint_per_run_of_each_workflow() -> None:
    """Drill modes are exclusive: explore lints in `apply`, upgrade in the drill's `lint` job."""
    for wf in ("restore-drill.yml", "replace-rehearsal.yml", "rollback.yml"):
        n = sum(1 for (w, _), lints in CALLS.items() if w == wf and lints)
        assert n == 1, wf


def test_upgrade_drill_lints_beside_the_baseline_lookup_not_before_the_apply() -> None:
    """T-CS28/T-MT31: one parallel lint job; the baseline apply does not wait, the verdict does."""
    jobs = _load("drill.yml")["jobs"]
    lint = jobs["lint"]
    assert lint["uses"] == "./.github/workflows/terraform-lint.yml"
    assert lint["needs"] == "drill-lock"
    assert lint["if"] == "${{ inputs.mode == 'upgrade' }}"
    assert set(jobs["apply-baseline"]["needs"]) == {"baseline", "image", "ttl"}
    assert "lint" in jobs["drill-verdict"]["needs"]


def test_release_prod_apply_still_needs_the_linting_drill() -> None:
    assert "drill" in _load("release.yml")["jobs"]["tf-apply-prod"]["needs"]


def test_apply_waits_for_a_skipped_lint_but_not_a_failed_one() -> None:
    wf = _load("terraform.yml")
    assert wf["jobs"]["lint"]["if"] == "${{ inputs.lint }}"
    assert wf["jobs"]["lint"]["uses"] == "./.github/workflows/terraform-lint.yml"
    apply = wf["jobs"]["apply"]
    assert apply["needs"] == "lint"
    assert "!cancelled()" in apply["if"]
    assert '\'["success","skipped"]\'' in apply["if"]
    assert wf[True]["workflow_call"]["inputs"]["lint"]["default"] is True


def test_terraform_yml_is_call_only_and_pr_workflow_has_no_apply() -> None:
    assert set(_load("terraform.yml")[True]) == {"workflow_call"}
    pr = _load("terraform-pr.yml")
    assert set(pr[True]) == {"workflow_call"}  # #191: a PR starts pr.yml only
    caller = _load("pr.yml")["jobs"]["terraform"]
    assert caller["uses"] == "./.github/workflows/terraform-pr.yml"
    assert caller["if"] == "needs.changes.outputs.terraform == 'true'"
    assert caller["permissions"]["pull-requests"] == "write"
    assert "terraform" in _load("pr.yml")["jobs"]["pr-gate"]["needs"]
    assert set(pr["jobs"]) == {"lint", "plan"}
    assert set(_load("terraform-lint.yml")[True]) == {"workflow_call"}
