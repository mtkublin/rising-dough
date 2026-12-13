"""agent_guard: the no-interruption lock (T-GS40): AskUserQuestion and RUN-STATE question."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "agent_guard_ask", ROOT / "scripts/ci/agent_guard.py"
)
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard_ask"] = guard
_spec.loader.exec_module(guard)

SKILL = {
    "type": "user",
    "message": {
        "content": "Base directory for this skill: /r/.claude/skills/orchestrator-mode\n\n# Skill"
    },
}
ASK = (
    "agent_guard: no-interruption lock: during a run the orchestrator never calls AskUserQuestion "
    "(SKILL.md Human contract). Take the option you would recommend, record it with "
    "`just orch decision add` and in the PR's 'Decisions and questions', keep dispatching, and ask "
    "once at the finish. Park the question with `just orch question add`"
)
STATE = "must not wait on the operator"
COUNTS = "merged=1 in-flight=0 queued=0 blocked=0 questions=1"


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ORCH_RUN", "r1")


def _run(tmp_path: Path, stages: list[str], phase: str = "items") -> None:
    folder = tmp_path / "home" / ".cache" / "budget-orch" / "r1"
    folder.mkdir(parents=True)
    items = [{"id": f"T-{n}", "issue": n, "stage": s} for n, s in enumerate(stages)]
    (folder / "state.json").write_text(json.dumps({"items": items, "phase": phase}))


def _ask(tmp_path: Path, orchestrator: bool = True) -> str | None:
    transcript = tmp_path / "t.jsonl"
    record = SKILL if orchestrator else {"type": "user", "message": {"content": "hi"}}
    transcript.write_text(json.dumps(record) + "\n")
    payload = {
        "tool_name": "AskUserQuestion",
        "tool_input": {"questions": []},
        "session_id": "s1",
        "transcript_path": str(transcript),
    }
    out = guard.run_pre(payload, 1.0)
    if out is None:
        return None
    reason: str = out["hookSpecificOutput"]["permissionDecisionReason"]
    return reason


def test_ask_refused_mid_run(tmp_path: Path) -> None:
    _run(tmp_path, ["merged", "in-flight"])
    assert _ask(tmp_path) == ASK


def test_ask_allowed_at_finish(tmp_path: Path) -> None:
    _run(tmp_path, ["merged", "merged"], phase="done")
    assert _ask(tmp_path) is None


def test_ask_refused_in_release_phase_with_all_merged(tmp_path: Path) -> None:
    _run(tmp_path, ["merged", "merged"], phase="release")
    assert _ask(tmp_path) == ASK


def test_ask_allowed_without_run(tmp_path: Path) -> None:
    assert _ask(tmp_path) is None


def test_ask_untouched_outside_orchestrator_session(tmp_path: Path) -> None:
    _run(tmp_path, ["queued"])
    assert _ask(tmp_path, orchestrator=False) is None


def test_question_state_refused_mid_run() -> None:
    msg = f"RUN-STATE: question {COUNTS} which canvas?"
    assert STATE in guard.decide_stop(True, False, msg, mid_run=True)


def test_question_state_allowed_at_finish_and_other_words_mid_run() -> None:
    msg = f"RUN-STATE: question {COUNTS} which canvas?"
    assert guard.decide_stop(True, False, msg, mid_run=False) is None
    assert guard.decide_stop(True, False, f"RUN-STATE: waiting {COUNTS}", mid_run=True) is None
    assert guard.decide_stop(True, False, f"RUN-STATE: waiting {COUNTS}", True, True) is None


def test_run_stop_reads_ledger(tmp_path: Path) -> None:
    _run(tmp_path, ["review"])
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps(SKILL) + "\n")
    payload = {
        "session_id": "s2",
        "transcript_path": str(transcript),
        "last_assistant_message": f"RUN-STATE: question {COUNTS} x",
    }
    assert STATE in guard.run_stop(payload)
