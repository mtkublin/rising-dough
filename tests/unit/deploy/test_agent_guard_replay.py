"""agent_guard replay and reason format (T-OR07, ADR-0150 §5).

The fixture holds commands in the shapes the retro sample of denials came from (the sample itself
only kept the denial texts, not the commands), each with the decision the rule intends.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("agent_guard", ROOT / "scripts/ci/agent_guard.py")
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard"] = guard
_spec.loader.exec_module(guard)

FIXTURE = Path(__file__).parent / "fixtures" / "agent_guard" / "errsamples.json"
CASES = json.loads(FIXTURE.read_text())
FRESH = guard.AgentState()

_WAIT, _WORKERS = "wait", "workers"
_KIND_MARKERS = {
    "dir": "directory runs",
    "full": "full test suite",
    "e2e-suite": "e2e/visual suite",
    "e2e-file": "e2e evidence",
    _WAIT: "foreground waits",
    _WORKERS: "more than 2 workers",
    "ci-watch": "never watch CI",
}


@pytest.mark.parametrize(
    "case", CASES, ids=[f"{i}:{c['command'][:50]}" for i, c in enumerate(CASES)]
)
def test_replay(case: dict[str, object]) -> None:
    decision = guard.decide_pre(case["role"], str(case["command"]), bool(case["background"]), FRESH)
    if case["expected"] == "allow":
        assert decision.reason is None
        return
    assert decision.reason is not None
    assert _KIND_MARKERS[str(case["kind"])] in decision.reason


def test_glob_arguments_are_not_test_runs() -> None:
    assert guard.run_kind("rg -n pytest docs/**") is None
    assert guard.run_kind("ls docs/**/*.md") is None
    assert guard.run_kind("uv run pytest docs/**") is None
    assert guard.run_kind("uv run pytest tests/unit/**") == guard.DIR


def test_env_prefixed_commit_with_quoted_newlines_is_allowed() -> None:
    command = 'SKIP=pytest-fast git commit -m "subject\n\npytest tests/unit\n\nCloses #1"'
    assert guard.decide_pre("implementer", command, False, FRESH).reason is None
    assert guard.segments(command) == [command]


def _reasons() -> dict[str, str]:
    found = {n: v for n, v in vars(guard).items() if n.endswith("_REASON") and isinstance(v, str)}
    found.update({f"_SCOPE_REASON[{k}]": v for k, v in guard._SCOPE_REASON.items()})
    return found


def test_reason_constants_are_discovered() -> None:
    names = set(_reasons())
    assert {"WAIT_REASON", "WORKERS_REASON", "E2E_BUDGET_REASON", "BUDGET_REASON"} <= names
    assert {"STOP_REASON", "RETIRED_REASON"} <= names
    assert len([n for n in names if n.startswith("_SCOPE_REASON")]) == 4


@pytest.mark.parametrize("name", sorted(_reasons()))
def test_every_reason_ends_with_a_backticked_command(name: str) -> None:
    text = _reasons()[name].rstrip()
    assert re.search(r"`[^`\s][^`]*`$", text), f"{name} must end with a backticked command"


_STALE = ("heartbeat", "skip=pytest-fast", "wave tester", "ci.yml", "e2e.yml", "am. §")


@pytest.mark.parametrize("name", sorted(_reasons()))
def test_no_reason_carries_stale_guidance(name: str) -> None:
    text = _reasons()[name].lower()
    assert [p for p in _STALE if p in text] == []


def test_stop_reason_points_at_run_watcher() -> None:
    assert "ADR-0178" in guard.STOP_REASON
    assert "just orch-watch --run <run> --branch <work branch>" in guard.STOP_REASON
    assert guard.STOP_REASON.rstrip().endswith("`just orch status --line --run <run>`")
