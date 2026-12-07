"""The force-unlock lock id reaches the shell via env only, validated (ADR-0101, T-PR15)."""

from __future__ import annotations

from typing import Any

import yaml

from tests.architecture._ratchet import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github" / "workflows"
INPUT = "force_unlock_lock_id"
UUID_RE = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def _workflow(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((WORKFLOWS / name).read_text())
    return loaded


def _steps(name: str) -> list[dict[str, Any]]:
    return [s for job in _workflow(name)["jobs"].values() for s in job.get("steps") or []]


def test_lock_id_is_never_interpolated_into_run() -> None:
    for name in ("terraform.yml", "drill-sweeper.yml"):
        for step in _steps(name):
            run = str(step.get("run", ""))
            assert f"inputs.{INPUT}" not in run, (
                f"{name}: step {step.get('name')!r} interpolates the input"
            )


def test_unlock_step_validates_uuid_uses_env_and_is_drill_destroy_only() -> None:
    steps = [s for s in _steps("terraform.yml") if "force-unlock" in str(s.get("run", ""))]
    assert len(steps) == 1
    run = str(steps[0]["run"])
    condition = str(steps[0]["if"])
    assert "inputs.destroy" in condition
    assert "inputs.env == 'drill'" in condition
    assert UUID_RE in run
    assert '"${FORCE_UNLOCK_LOCK_ID}"' in run
    job_env = _workflow("terraform.yml")["jobs"]["apply"]["env"]
    assert "inputs.env == 'drill'" in str(job_env["FORCE_UNLOCK_LOCK_ID"])
    assert INPUT in str(job_env["FORCE_UNLOCK_LOCK_ID"])


def test_sweeper_passes_the_input_and_sweeps_on_manual_teardown() -> None:
    wf = _workflow("drill-sweeper.yml")
    triggers = {str(k): v for k, v in wf.items()}.get("True") or wf["on"]  # YAML reads `on` as True
    assert triggers["workflow_dispatch"]["inputs"][INPUT]["default"] == ""
    call = wf["jobs"]["destroy"]["with"]
    assert call[INPUT] == "${{ inputs.force_unlock_lock_id }}"
    assert "workflow_dispatch" in call["sweep_orphans"]
    assert "inputs.teardown_now || inputs.force_unlock_lock_id != ''" in call["sweep_orphans"]
