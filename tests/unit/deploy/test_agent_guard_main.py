"""agent_guard: orchestrator main-thread rules (T-OR09)."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("agent_guard", ROOT / "scripts/ci/agent_guard.py")
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard"] = guard
_spec.loader.exec_module(guard)

SKILL = {
    "type": "user",
    "message": {
        "content": "Base directory for this skill: /r/.claude/skills/orchestrator-mode\n\n# Skill"
    },
}
WT = "/r/.claude/worktrees/agent-1"


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def _transcript(tmp_path: Path, orchestrator: bool) -> str:
    path = tmp_path / "t.jsonl"
    records = [SKILL] if orchestrator else [{"type": "user", "message": {"content": "hi"}}]
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    return str(path)


def _pre(
    tmp_path: Path,
    tool: str,
    tool_input: Mapping[str, object],
    *,
    orchestrator: bool = True,
    role: str | None = None,
    session: str = "s1",
) -> str | None:
    payload: dict[str, object] = {
        "tool_name": tool,
        "tool_input": tool_input,
        "session_id": session,
        "transcript_path": _transcript(tmp_path, orchestrator),
    }
    if role:
        payload["agent_type"] = role
    out = guard.run_pre(payload, 1.0)
    if out is None:
        return None
    reason: str = out["hookSpecificOutput"]["permissionDecisionReason"]
    return reason


def _tail(reason: str | None) -> str:
    assert reason is not None
    found = re.search(r"`([^`]+)`$", reason)
    assert found is not None
    return found.group(1)


@pytest.mark.parametrize("kind", ["general-purpose", "Explore", None])
def test_agent_with_other_type_is_denied(tmp_path: Path, kind: str | None) -> None:
    tool_input = {"prompt": "x"} | ({"subagent_type": kind} if kind else {})
    reason = _pre(tmp_path, "Agent", tool_input)
    assert _tail(reason) == (
        "subagent_type: implementer|reviewer|tester|visual-auditor|scribe|explorer|ui-reviewer|"
        "handoff-builder|fork"
    )


@pytest.mark.parametrize("kind", ["implementer", "reviewer", "explorer", "fork"])
def test_agent_role_or_fork_allowed(tmp_path: Path, kind: str) -> None:
    assert _pre(tmp_path, "Agent", {"subagent_type": kind}) is None


def test_agent_unchanged_outside_orchestrator_and_for_roles(tmp_path: Path) -> None:
    bad = {"subagent_type": "general-purpose"}
    assert _pre(tmp_path, "Agent", bad, orchestrator=False, session="s2") is None
    assert _pre(tmp_path, "Agent", bad, role="implementer", session="s3") is None


def test_write_in_worktree_denied(tmp_path: Path) -> None:
    reason = _pre(tmp_path, "Edit", {"file_path": f"{WT}/src/a.py"})
    assert reason is not None and reason.endswith(
        "`SendMessage to: <implementer> message: <the change>`"
    )


def test_write_in_item_worktree_dir_denied(tmp_path: Path) -> None:
    reason = _pre(tmp_path, "Write", {"file_path": "/x/budget_planner-wt-T-1/a.py"})
    assert reason is not None and "item worktree" in reason


def test_write_outside_worktree_allowed(tmp_path: Path) -> None:
    assert _pre(tmp_path, "Write", {"file_path": "/r/docs/x.md"}) is None


def test_write_with_conflict_markers_allowed(tmp_path: Path) -> None:
    target = tmp_path / ".claude" / "worktrees" / "a" / "f.py"
    target.parent.mkdir(parents=True)
    target.write_text("a\n<<<<<<< HEAD\nx\n=======\ny\n>>>>>>> m\n")
    assert _pre(tmp_path, "Edit", {"file_path": str(target)}) is None
    target.write_text("clean\n")
    assert _pre(tmp_path, "Edit", {"file_path": str(target)}) is not None


def test_write_unchanged_for_roles_and_plain_main(tmp_path: Path) -> None:
    path = {"file_path": f"{WT}/a.py"}
    assert _pre(tmp_path, "Edit", path, role="implementer", session="s2") is None
    assert _pre(tmp_path, "Edit", path, orchestrator=False, session="s3") is None


@pytest.mark.parametrize(
    "command",
    ["gh run view 12 --log", "gh run view 12 --log-failed", "gh run view 12 --job 3 --log | tail"],
)
def test_full_logs_denied(tmp_path: Path, command: str) -> None:
    reason = _pre(tmp_path, "Bash", {"command": command})
    assert _tail(reason).startswith("gh run view <id> --json jobs --jq ")


def test_run_view_json_allowed_and_roles_unaffected(tmp_path: Path) -> None:
    assert _pre(tmp_path, "Bash", {"command": "gh run view 12 --json jobs"}) is None
    log = {"command": "gh run view 12 --log"}
    assert _pre(tmp_path, "Bash", log, orchestrator=False, session="s2") is None
    assert _pre(tmp_path, "Bash", log, role="explorer", session="s3") is None


def _pidfile(tmp_path: Path, pid: int) -> None:
    folder = tmp_path / "home" / ".cache" / "budget-orch" / "run1"
    folder.mkdir(parents=True)
    (folder / "watch.pid").write_text(str(pid))


WATCH = {"command": "just orch-watch --run run1", "run_in_background": True}
HEARTBEAT = {"command": "sleep 240; echo heartbeat", "run_in_background": True}


def test_second_watcher_and_heartbeat_denied_when_running(tmp_path: Path) -> None:
    _pidfile(tmp_path, os.getpid())
    assert _tail(_pre(tmp_path, "Bash", WATCH)).startswith("cat ~/.cache/budget-orch/")
    state = tmp_path / "home" / ".cache" / "budget-orch" / "run1" / "state.json"
    state.write_text(json.dumps({"session": "s2", "phase": "items"}))
    assert _pre(tmp_path, "Bash", HEARTBEAT, session="s2") is not None
    assert _pre(tmp_path, "Bash", HEARTBEAT, session="s9") is None  # owns no run
    script = {
        "command": "uv run python scripts/orch/watch.py --run run1",
        "run_in_background": True,
    }
    assert _pre(tmp_path, "Bash", script, session="s3") is not None


def test_watcher_allowed_when_pid_dead_or_missing(tmp_path: Path) -> None:
    assert _pre(tmp_path, "Bash", WATCH) is None
    _pidfile(tmp_path, 2**22 + 12345)
    assert _pre(tmp_path, "Bash", WATCH, session="s2") is None
    assert _pre(tmp_path, "Bash", HEARTBEAT, session="s3") is None


def test_watcher_rules_skip_foreground_and_non_orchestrator(tmp_path: Path) -> None:
    _pidfile(tmp_path, os.getpid())
    foreground = {"command": "just orch-watch --run run1"}
    assert _pre(tmp_path, "Bash", foreground) is None
    assert _pre(tmp_path, "Bash", WATCH, orchestrator=False, session="s2") is None


def test_role_agent_denied_before_skill_load_and_allowed_after(tmp_path: Path) -> None:
    role = {"subagent_type": "implementer"}
    reason = _pre(tmp_path, "Agent", role, orchestrator=False, session="s9")
    assert _tail(reason) == "Skill(orchestrator-mode)"
    assert _pre(tmp_path, "Agent", role, orchestrator=True, session="s10") is None
    other = {"subagent_type": "general-purpose"}
    assert _pre(tmp_path, "Agent", other, orchestrator=False, session="s11") is None
    assert (
        _pre(tmp_path, "Agent", {"subagent_type": "fork"}, orchestrator=False, session="s12")
        is None
    )
