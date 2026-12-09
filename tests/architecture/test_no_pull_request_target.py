"""No workflow may use the ``pull_request_target`` trigger (ADR-0177, ADR-0099; T-MT34).

``pull_request_target`` runs with the base repo's secrets on fork-controlled input. ADR-0177 removed
the last user (``drill-gate-skip.yml``); ``pr.yml`` triggers on ``pull_request``
and ``workflow_dispatch`` only. The matching Actions policy exception is a repo setting
that no REST field exposes (see ``scripts/check_github_settings.py``), so this repo-side check
is the guard.
"""

from __future__ import annotations

from typing import Any

import yaml

from tests.architecture._ratchet import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github" / "workflows"
TRIGGER = "pull_request_target"


def uses_pull_request_target(text: str) -> bool:
    doc: Any = yaml.safe_load(text)
    if not isinstance(doc, dict):
        return False
    # PyYAML (YAML 1.1) parses the bare key `on` as boolean True.
    triggers = doc.get("on", doc.get(True))
    if isinstance(triggers, str):
        return triggers == TRIGGER
    if isinstance(triggers, list):
        return TRIGGER in triggers
    if isinstance(triggers, dict):
        return TRIGGER in triggers
    return False


def test_fixture_workflow_with_the_trigger_is_detected() -> None:
    bad = "name: x\non:\n  pull_request_target:\n    types: [opened]\njobs: {}\n"
    assert uses_pull_request_target(bad) is True
    assert uses_pull_request_target("name: x\non: pull_request_target\njobs: {}\n") is True
    assert uses_pull_request_target("name: x\non: [push, pull_request_target]\njobs: {}\n") is True


def test_fixture_workflow_without_the_trigger_passes() -> None:
    good = "name: x\non:\n  pull_request:\n  workflow_dispatch:\njobs: {}\n"
    assert uses_pull_request_target(good) is False


def test_no_workflow_declares_pull_request_target() -> None:
    offenders = sorted(
        p.name
        for p in WORKFLOWS.glob("*.yml")
        if uses_pull_request_target(p.read_text(encoding="utf-8"))
    )
    assert offenders == [], f"{TRIGGER} is banned (ADR-0177): {offenders}"
