"""Every step using the drill-ssh composite is time-bounded (ADR-0094 amendment 2026-12-03, T-PR14).

Composite action steps cannot take ``timeout-minutes``, so the bound lives on each calling step.
Without it a runner-side hang (gate drill run 47117379942: 23 min in the tailscale install)
burns the whole job timeout.
"""

from __future__ import annotations

from typing import Any

import yaml

from tests.architecture._ratchet import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github" / "workflows"
ACTION = "./.github/actions/drill-ssh"
MAX_MINUTES = 10


def _is_drill_ssh(uses: object) -> bool:
    """True for ``./.github/actions/drill-ssh`` with an optional trailing ``/`` or ``@ref``."""
    if not isinstance(uses, str):
        return False
    return uses.split("@", 1)[0].rstrip("/") == ACTION


def drill_ssh_steps(text: str) -> list[tuple[str, dict[str, Any]]]:
    workflow: dict[str, Any] = yaml.safe_load(text) or {}
    return [
        (job_name, step)
        for job_name, job in (workflow.get("jobs") or {}).items()
        for step in job.get("steps") or []
        if _is_drill_ssh(step.get("uses"))
    ]


def violations(rel: str, text: str) -> list[str]:
    found: list[str] = []
    for job_name, step in drill_ssh_steps(text):
        bound = step.get("timeout-minutes")
        label = f"{rel}: job {job_name!r} step {step.get('name')!r}"
        if not isinstance(bound, int) or isinstance(bound, bool):
            found.append(f"{label} has no integer timeout-minutes")
        elif bound > MAX_MINUTES:
            found.append(f"{label} timeout-minutes {bound} exceeds {MAX_MINUTES}")
    return found


def test_every_drill_ssh_step_is_bounded() -> None:
    found: list[str] = []
    uses = 0
    for path in sorted(WORKFLOWS.glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        uses += len(drill_ssh_steps(text))
        found += violations(path.relative_to(REPO_ROOT).as_posix(), text)
    assert uses > 0
    assert found == []


def test_detects_missing_and_too_large_bound() -> None:
    text = (
        "jobs:\n  a:\n    steps:\n"
        f"      - name: x\n        uses: {ACTION}\n"
        f"      - name: y\n        timeout-minutes: 11\n        uses: {ACTION}\n"
        f"      - name: z\n        timeout-minutes: 10\n        uses: {ACTION}\n"
    )
    found = violations("w.yml", text)
    assert len(found) == 2
    assert "no integer timeout-minutes" in found[0]
    assert "exceeds 10" in found[1]


def test_detects_uses_variants() -> None:
    text = (
        "jobs:\n  a:\n    steps:\n"
        f"      - name: x\n        uses: {ACTION}/\n"
        f"      - name: y\n        uses: {ACTION}@main\n"
    )
    assert len(violations("w.yml", text)) == 2
