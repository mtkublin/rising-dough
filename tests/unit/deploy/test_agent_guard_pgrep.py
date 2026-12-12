"""agent_guard: a wait loop polling the process table matches itself (T-MT78, #669)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("agent_guard", ROOT / "scripts/ci/agent_guard.py")
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard"] = guard
_spec.loader.exec_module(guard)

FRESH = guard.AgentState()
INCIDENT = (
    'until ! pgrep -f "agent-a2b1a30b5090cb50e/.venv/bin/python .*pre-commit" '
    ">/dev/null; do sleep 5; done; echo done"
)


def _reason(role: str | None, command: str, background: bool) -> str | None:
    reason: str | None = guard.decide_pre(role, command, background, FRESH).reason
    return reason


@pytest.mark.parametrize("role", sorted(guard.ROLES))
@pytest.mark.parametrize("background", [False, True])
@pytest.mark.parametrize(
    "command",
    [
        INCIDENT,
        "while pgrep -x foo; do sleep 1; done",
        "while ps aux | grep -q pytest; do sleep 2; done",
    ],
)
def test_process_poll_loop_is_denied(role: str, background: bool, command: str) -> None:
    assert _reason(role, command, background) == guard.PROC_WAIT_REASON


def test_gh_run_view_loop_stays_allowed_in_background() -> None:
    command = (
        "until gh run view 5 --json conclusion --jq .conclusion | grep -q .; do sleep 20; done"
    )
    assert _reason("implementer", command, True) is None


def test_plain_pgrep_is_allowed() -> None:
    assert _reason(None, "pgrep -fl pytest", False) is None
    assert _reason("implementer", "pgrep -fl uvicorn", False) is None
