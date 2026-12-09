"""Drill fails closed when its jobs were skipped (T-CR09, release run 48028247256)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
_spec = importlib.util.spec_from_file_location(
    "drill_verdict", ROOT / "scripts/ci/drill_verdict.py"
)
assert _spec is not None and _spec.loader is not None
drill_verdict = importlib.util.module_from_spec(_spec)
sys.modules["drill_verdict"] = drill_verdict
_spec.loader.exec_module(drill_verdict)

UPGRADE_JOBS = (
    "lint",
    "baseline",
    "apply-baseline",
    "smoke-baseline",
    "seed",
    "detect",
    "apply-upgrade",
    "converge",
    "verify",
)


def _needs(replaced: str = "false", **overrides: str) -> dict[str, Any]:
    needs: dict[str, Any] = {job: {"result": "success", "outputs": {}} for job in UPGRADE_JOBS}
    needs["detect"]["outputs"] = {"replaced": replaced}
    needs["apply-upgrade"]["outputs"] = {"server_replaced": replaced}
    rollback = "skipped" if replaced == "true" else "success"
    needs["apply-rollback"] = {"result": rollback, "outputs": {}}
    needs["verify-rollback"] = {"result": rollback, "outputs": {}}
    for job in ("apply", "smoke", "writer", "writer-started"):
        needs[job] = {"result": "skipped", "outputs": {}}
    for job, result in overrides.items():
        needs[job.replace("_", "-")]["result"] = result
    return needs


def test_in_place_upgrade_all_success_passes() -> None:
    assert drill_verdict.problems("upgrade", _needs()) == []


def test_replaced_upgrade_with_rollback_skipped_passes() -> None:
    assert drill_verdict.problems("upgrade", _needs(replaced="true")) == []


def test_release_v333_scenario_everything_after_baseline_skipped_fails() -> None:
    needs = _needs()
    for job in UPGRADE_JOBS[2:]:
        needs[job]["result"] = "skipped"
    needs["apply-rollback"]["result"] = "skipped"
    needs["verify-rollback"]["result"] = "skipped"
    found = drill_verdict.problems("upgrade", needs)
    assert "apply-baseline is skipped, expected success" in found
    assert "verify is skipped, expected success" in found
    assert len(found) == 8  # 7 skipped phases + rollback may not skip when not replaced


@pytest.mark.parametrize("job", UPGRADE_JOBS)
def test_any_required_upgrade_job_not_success_fails(job: str) -> None:
    found = drill_verdict.problems("upgrade", _needs(**{job: "skipped"}))
    assert found == [f"{job} is skipped, expected success"]


def test_rollback_skipped_while_not_replaced_fails() -> None:
    needs = _needs(apply_rollback="skipped", verify_rollback="skipped")
    assert len(drill_verdict.problems("upgrade", needs)) == 1


def test_rollback_half_done_fails() -> None:
    assert len(drill_verdict.problems("upgrade", _needs(verify_rollback="failure"))) == 1


def test_explore_needs_apply_and_smoke() -> None:
    ok = {"apply": {"result": "success"}, "smoke": {"result": "success"}}
    assert drill_verdict.problems("explore", ok) == []
    bad = {"apply": {"result": "success"}, "smoke": {"result": "skipped"}}
    assert drill_verdict.problems("explore", bad) == ["smoke is skipped, expected success"]


def test_unknown_mode_fails() -> None:
    assert drill_verdict.problems("gate", {}) == ["unknown drill mode 'gate'"]


def test_main_exit_codes() -> None:
    assert drill_verdict.main(["--mode", "upgrade", "--needs", json.dumps(_needs())]) == 0
    assert drill_verdict.main(["--mode", "upgrade", "--needs", "{}"]) == 1


def _load(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((WORKFLOWS / name).read_text())
    return loaded


def _needs_of(job: dict[str, Any]) -> list[str]:
    raw = job.get("needs", [])
    return [raw] if isinstance(raw, str) else list(raw)


def _ancestors(jobs: dict[str, Any], name: str) -> set[str]:
    seen: set[str] = set()
    todo = _needs_of(jobs[name])
    while todo:
        cur = todo.pop()
        if cur not in seen:
            seen.add(cur)
            todo.extend(_needs_of(jobs[cur]))
    return seen


def test_jobs_downstream_of_build_do_not_use_implicit_success() -> None:
    jobs = _load("drill.yml")["jobs"]
    downstream = [n for n in jobs if "build" in _ancestors(jobs, n)]
    assert {"image", "apply-baseline", "verify", "apply-rollback", "smoke"} <= set(downstream)
    for name in downstream:
        cond = str(jobs[name].get("if", ""))
        assert "!failure()" in cond or "always()" in cond, (
            f"{name}: implicit success() skips behind build"
        )


def test_verdict_job_is_always_and_needs_every_phase_job() -> None:
    jobs = _load("drill.yml")["jobs"]
    verdict = jobs["drill-verdict"]
    assert verdict["name"] == "drill verdict"
    assert verdict["if"] == "always()"
    not_phases = {
        "drill-lock",
        "ci",
        "build",
        "image",
        "ttl",
        "teardown",
        "tailnet-cleanup",
        "drill-verdict",
    }
    assert set(_needs_of(verdict)) == set(jobs) - not_phases
    assert "drill_verdict.py" in json.dumps(verdict["steps"])


def test_release_prod_apply_needs_the_drill() -> None:
    assert "drill" in _needs_of(_load("release.yml")["jobs"]["tf-apply-prod"])


def test_failed_lint_fails_the_upgrade_verdict() -> None:
    """T-MT31: lint no longer gates the baseline apply, so the verdict must require it."""
    assert drill_verdict.problems("upgrade", _needs(lint="failure")) == [
        "lint is failure, expected success"
    ]
