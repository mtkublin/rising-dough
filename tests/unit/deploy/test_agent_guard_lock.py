"""agent_guard denies the retired mkdir heavy lock (T-OR05, ADR-0177)."""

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

ROLES = ["implementer", "reviewer", "tester", "visual-auditor", "scribe", "explorer"]
WAIT = "until mkdir /tmp/x-heavy.lock 2>/dev/null; do sleep 20; done; echo locked"
PLAIN = "mkdir /tmp/x.lock"
WRAPPER = "uv run python scripts/ci/heavy.py run --plan x -- echo ok"


def _reason(role: str | None, command: str, background: bool) -> str | None:
    reason: str | None = guard.decide_pre(role, command, background, guard.AgentState()).reason
    return reason


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("background", [False, True])
@pytest.mark.parametrize("command", [WAIT, PLAIN])
def test_mkdir_lock_is_denied_for_every_role(role: str, background: bool, command: str) -> None:
    assert _reason(role, command, background) == guard.LOCK_REASON


def test_reason_names_the_wrapper_command() -> None:
    assert guard.LOCK_REASON.endswith(
        "`uv run python scripts/ci/heavy.py run --plan <plan> -- <cmd>`"
    )


@pytest.mark.parametrize("background", [False, True])
def test_main_thread_and_rmdir_and_wrapper_are_allowed(background: bool) -> None:
    assert _reason(None, WAIT, background) is None
    assert _reason("tester", "rmdir /tmp/x-heavy.lock", background) is None
    assert _reason("tester", WRAPPER, background) is None
