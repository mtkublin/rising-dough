"""Session-scoped runs in agent_guard (T-OA07): each session is judged by its own run only."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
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
COUNTS = "merged=1 in-flight=0 queued=0 blocked=0 questions=1"
QUESTION = f"RUN-STATE: question {COUNTS} x"
STATE = "must not wait on the operator"


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ORCH_RUN", raising=False)


def _run(tmp_path: Path, name: str, session: str, phase: str = "items") -> None:
    folder = tmp_path / "home" / ".cache" / "budget-orch" / name
    folder.mkdir(parents=True)
    (folder / "state.json").write_text(json.dumps({"session": session, "phase": phase}))


def _stop(tmp_path: Path, session: str) -> str | None:
    transcript = tmp_path / f"{session}.jsonl"
    transcript.write_text(json.dumps(SKILL) + "\n")
    payload = {
        "session_id": session,
        "transcript_path": str(transcript),
        "last_assistant_message": QUESTION,
    }
    reason: str | None = guard.run_stop(payload)
    return reason


def test_each_session_is_judged_only_by_its_own_run(tmp_path: Path) -> None:
    _run(tmp_path, "run-a", "sess-A", phase="done")
    _run(tmp_path, "run-b", "sess-B", phase="items")
    assert _stop(tmp_path, "sess-A") is None  # own run is done; B's live run is not counted
    assert STATE in str(_stop(tmp_path, "sess-B"))


def test_session_without_a_run_is_not_mid_run(tmp_path: Path) -> None:
    _run(tmp_path, "run-b", "sess-B")
    _run(tmp_path, "legacy", "")
    assert _stop(tmp_path, "sess-X") is None
    assert guard.run_in_progress("sess-X") is False
    assert guard.run_in_progress("") is False
    assert guard.run_in_progress("sess-B") is True


def test_orch_run_env_still_selects_explicitly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _run(tmp_path, "legacy", "")
    monkeypatch.setenv("ORCH_RUN", "legacy")
    assert guard.run_in_progress("sess-X") is True


def test_watcher_check_compares_the_run_name(tmp_path: Path) -> None:
    _run(tmp_path, "run-a", "sess-A")
    _run(tmp_path, "run-b", "sess-B")
    (tmp_path / "home/.cache/budget-orch/run-a/watch.pid").write_text(str(os.getpid()))
    assert guard.second_watcher_reason("just orch-watch --run run-b", True, None, "sess-B") is None
    reason = guard.second_watcher_reason("just orch-watch --run run-a", True, None, "sess-B")
    assert reason is not None and "already running" in reason
    heartbeat = "sleep 240; echo heartbeat"
    assert guard.second_watcher_reason(heartbeat, True, None, "sess-B") is None
    assert guard.second_watcher_reason(heartbeat, True, None, "sess-A") is not None
