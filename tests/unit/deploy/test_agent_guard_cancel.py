"""agent_guard denies raw `gh run cancel` and raw drill dispatch for every session (T-OR12)."""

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

CANCEL = "gh run cancel 1"
DISPATCH = "gh workflow run drill.yml --ref x -f mode=gate"


def _pre(command: str, role: str | None = None) -> dict[str, object] | None:
    payload: dict[str, object] = {
        "session_id": "s-cancel",
        "tool_name": "Bash",
        "tool_input": {"command": command},
    }
    if role:
        payload["agent_type"] = role
        payload["agent_id"] = "a1"
    out: dict[str, object] | None = guard.run_pre(payload, 1.0)
    return out


def _reason(out: dict[str, object] | None) -> str:
    assert out is not None
    spec = out["hookSpecificOutput"]
    assert isinstance(spec, dict) and spec["permissionDecision"] == "deny"
    return str(spec["permissionDecisionReason"])


def test_main_thread_cancel_denied() -> None:
    assert _reason(_pre(CANCEL)) == guard.CANCEL_REASON
    assert "`just run-cancel <run id>`" in guard.CANCEL_REASON


@pytest.mark.parametrize(
    "name", ["drill.yml", "drill-destroy.yml", "restore-drill.yml", "replace-rehearsal.yml"]
)
def test_main_thread_drill_dispatch_denied(name: str) -> None:
    out = _pre(f"gh workflow run {name} --ref x -f mode=gate")
    assert _reason(out) == guard.DISPATCH_REASON
    assert guard.DISPATCH_REASON.endswith("`just drill-gate <pr>`")


def test_chained_and_env_prefixed_denied() -> None:
    assert _reason(_pre("echo hi && GH_TOKEN=x gh run cancel 9")) == guard.CANCEL_REASON


def test_other_workflow_dispatch_allowed() -> None:
    assert _pre("gh workflow run ci.yml --ref x") is None


def test_wrappers_allowed() -> None:
    assert _pre("just run-cancel 1") is None
    assert _pre("just drill-gate 5 --yes") is None
    assert _pre("uv run python scripts/ci/run_cancel.py 1") is None


def test_quoted_mention_is_not_a_command() -> None:
    assert _pre("git commit -m 'never gh run cancel 1 raw'") is None


@pytest.mark.parametrize("role", ["implementer", "tester", "reviewer"])
def test_role_agents_denied(role: str) -> None:
    assert _reason(_pre(CANCEL, role)) == guard.CANCEL_REASON
    assert _reason(_pre(DISPATCH, role)) == guard.DISPATCH_REASON


@pytest.mark.parametrize(
    "command",
    [
        "gh workflow run drill",
        'gh workflow run "drill"',
        'gh workflow run "Restore drill"',
        "gh workflow run 12345",
        "gh workflow run -R o/r drill.yml",
        "gh -R o/r workflow run drill.yml",
        "gh workflow run --ref b -f k=v replace-rehearsal",
        "bash -c 'gh run cancel 1'",
        'sh -c "gh workflow run drill.yml"',
        "eval 'gh run cancel 1'",
        "env FOO=1 gh run cancel 1",
        "command gh run cancel 1",
        "/usr/bin/gh run cancel 1",
        "(gh run cancel 1)",
        "echo $(gh run cancel 1)",
        "echo `gh run cancel 1`",
        "gh run list | xargs -n1 gh run cancel",
        "gh api -X POST repos/o/r/actions/runs/1/cancel",
        "gh api -X POST repos/o/r/actions/runs/1/force-cancel",
        "gh api repos/o/r/actions/workflows/drill.yml/dispatches -f ref=x",
    ],
)
def test_wrapped_and_alias_forms_denied(command: str) -> None:
    assert _reason(_pre(command)) in {guard.CANCEL_REASON, guard.DISPATCH_REASON}


@pytest.mark.parametrize(
    "command",
    [
        "gh workflow run ci.yml --ref x",
        "gh run view 1",
        "gh run rerun 1",
        "just run-cancel 1",
        'git commit -m "mentions gh run cancel 1 and gh workflow run drill.yml"',
    ],
)
def test_benign_commands_allowed(command: str) -> None:
    assert _pre(command) is None
