"""Static assertions on host-diagnostics.yml (T-MT36, ADR-0111). No network."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github" / "workflows" / "host-diagnostics.yml"


def _wf() -> dict[Any, Any]:
    loaded: dict[Any, Any] = yaml.safe_load(WORKFLOW.read_text())
    return loaded


def test_dispatch_only_and_read_only_permissions() -> None:
    wf = _wf()

    assert set(wf[True]) == {"workflow_dispatch"}  # YAML parses `on` as True
    assert wf["permissions"] == {"contents": "read"}


def test_job_runs_only_from_main() -> None:
    job = _wf()["jobs"]["fetch"]

    assert job["if"] == "github.ref == 'refs/heads/main'"
    assert job["environment"] == "prod-plan"
