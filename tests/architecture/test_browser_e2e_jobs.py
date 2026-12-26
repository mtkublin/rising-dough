"""Firefox/WebKit e2e run on a frontend PR (required via pr-gate, T-UR40) and weekly on main."""

from __future__ import annotations

from typing import Any

import yaml

from tests.architecture._ratchet import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github/workflows"


def _load(name: str) -> dict[Any, Any]:
    loaded = yaml.safe_load((WORKFLOWS / name).read_text())
    assert isinstance(loaded, dict)
    return loaded


def test_pr_runs_browsers_and_perf_as_frontend_only_jobs() -> None:
    jobs = _load("pr.yml")["jobs"]

    assert jobs["e2e"]["with"]["browsers"] is False
    assert "browsers_only" not in jobs["e2e"]["with"]
    assert jobs["e2e-browsers"]["uses"] == "./.github/workflows/e2e.yml"
    assert jobs["e2e-browsers"]["with"]["browsers"] is True
    assert jobs["e2e-browsers"]["with"]["browsers_only"] is True
    assert jobs["e2e-browsers"]["with"]["fail_on_error"] is True
    assert "needs.changes.outputs.frontend == 'true'" in jobs["e2e-browsers"]["if"]
    assert "needs.changes.outputs.frontend == 'true'" in jobs["a11y-perf"]["if"]


def test_pr_gate_needs_exactly_the_required_jobs_and_not_the_advisory_perf_job() -> None:
    needs = _load("pr.yml")["jobs"]["pr-gate"]["needs"]

    assert sorted(needs) == [
        "changes",
        "ci",
        "e2e",
        "e2e-browsers",
        "security",
        "terraform",
        "visual",
    ]
    assert "a11y-perf" not in needs


def test_e2e_browsers_job_is_conditional_and_required_when_fail_on_error() -> None:
    wf = _load("e2e.yml")
    job = wf["jobs"]["e2e-browsers"]

    assert wf[True]["workflow_call"]["inputs"]["browsers"]["default"] is True
    assert job["if"] == "${{ inputs.browsers }}"
    assert job["continue-on-error"] == "${{ !inputs.fail_on_error }}"
    assert "matrix.browser" in job["name"]
    assert job["env"]["E2E_SHARD"] == "${{ matrix.shard }}"
    entries = job["strategy"]["matrix"]["include"]
    assert entries[0] == {"browser": "firefox", "shard": ""}
    assert [e["shard"] for e in entries if e["browser"] == "webkit"] == [1, 2, 3, 4]
    assert "'4'" in job["env"]["E2E_SHARDS"]


def test_axe_sweep_runs_in_the_chromium_shards_not_a_separate_job() -> None:
    e2e = _load("e2e.yml")
    perf = _load("a11y-perf.yml")

    assert e2e["jobs"]["e2e-shard"]["env"]["A11Y_SWEEP"] == "1"
    assert list(perf["jobs"]) == ["perf"]


def test_weekly_runs_browsers_and_perf_and_reports_to_area_ci() -> None:
    wf = _load("weekly.yml")
    jobs = wf["jobs"]

    assert wf[True]["schedule"] == [{"cron": "17 4 * * 1"}]
    assert jobs["browsers"]["with"] == {
        "browsers": True,
        "browsers_only": True,
        "fail_on_error": True,
    }
    assert jobs["perf"]["with"] == {"fail_on_error": True}
    assert jobs["report"]["needs"] == ["browsers", "perf"]
    # T-CS32: the issue logic is scripts/ci/ci_failure_issue.py, which labels `area:ci`.
    run = " ".join(jobs["report"]["steps"][-1]["run"].split())
    assert run == (
        "python3 -I scripts/ci/ci_failure_issue.py "
        '--title "Weekly advisory browser/perf run failed" --body "$RESULTS: $RUN_URL"'
    )
    assert 'LABEL = "area:ci"' in (REPO_ROOT / "scripts/ci/ci_failure_issue.py").read_text()
