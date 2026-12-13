"""agent_guard Stop hook (T-OA05): refuse stops without a live wake source, operator waits."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "agent_guard_wake", ROOT / "scripts/ci/agent_guard.py"
)
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard_wake"] = guard
_spec.loader.exec_module(guard)

SKILL = {
    "type": "user",
    "message": {
        "content": "Base directory for this skill: /r/.claude/skills/orchestrator-mode\n\n# Skill"
    },
}
COUNTS = "merged=1 in-flight=2 queued=0 blocked=0 questions=0"
NO_WAKE = "no live wake source"
OPERATOR = "must not wait on the operator"


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ORCH_RUN", "r1")


def _run(tmp_path: Path, phase: str = "items", raw: str | None = None) -> None:
    folder = tmp_path / "home" / ".cache" / "budget-orch" / "r1"
    folder.mkdir(parents=True)
    items = [{"id": "T-1", "issue": 1, "stage": "in-flight"}]
    (folder / "state.json").write_text(raw or json.dumps({"items": items, "phase": phase}))


def _stop(tmp_path: Path, message: str, **extra: object) -> str | None:
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps(SKILL) + "\n")
    payload = {
        "session_id": "s1",
        "transcript_path": str(transcript),
        "last_assistant_message": message,
        **extra,
    }
    reason: str | None = guard.run_stop(payload)
    return reason


def _waiting(text: str = "") -> str:
    return f"RUN-STATE: waiting {COUNTS} {text}"


def test_no_wake_source_refused(tmp_path: Path) -> None:
    _run(tmp_path)
    reason = _stop(tmp_path, _waiting(), background_tasks=[], session_crons=[])
    assert reason is not None and NO_WAKE in reason
    assert "just orch-watch" in reason and "just orch decision add" in reason
    assert "blocked" not in reason


def test_background_task_allowed(tmp_path: Path) -> None:
    _run(tmp_path)
    assert _stop(tmp_path, _waiting(), background_tasks=[{"id": "b1"}], session_crons=[]) is None


def test_session_cron_allowed(tmp_path: Path) -> None:
    _run(tmp_path)
    assert _stop(tmp_path, _waiting(), background_tasks=[], session_crons=[{"id": "c1"}]) is None


def test_wake_fields_absent_skips_check(tmp_path: Path) -> None:
    _run(tmp_path)
    assert _stop(tmp_path, _waiting()) is None


def test_blocked_operator_refused_even_with_wake_source(tmp_path: Path) -> None:
    _run(tmp_path)
    msg = f"RUN-STATE: blocked {COUNTS} operator D-DORMANT a/b"
    reason = _stop(tmp_path, msg, background_tasks=[{"id": "b1"}])
    assert reason is not None and OPERATOR in reason


@pytest.mark.parametrize(
    "text",
    ["your call", "awaiting operator", "needs your go", "waits on your answer", "your choice"],
)
def test_operator_waiting_text_refused(tmp_path: Path, text: str) -> None:
    _run(tmp_path)
    reason = _stop(tmp_path, _waiting(text), background_tasks=[{"id": "b1"}])
    assert reason is not None and OPERATOR in reason


def test_prod_approval_with_watcher_allowed(tmp_path: Path) -> None:
    _run(tmp_path)
    msg = f"RUN-STATE: blocked {COUNTS} awaiting operator: prod approval click"
    assert _stop(tmp_path, msg, background_tasks=[{"id": "w"}]) is None


def test_prod_approval_without_wake_source_refused(tmp_path: Path) -> None:
    _run(tmp_path)
    msg = f"RUN-STATE: blocked {COUNTS} awaiting operator: prod approval click"
    reason = _stop(tmp_path, msg, background_tasks=[], session_crons=[])
    assert reason is not None and OPERATOR in reason


def test_phase_done_allowed(tmp_path: Path) -> None:
    _run(tmp_path, phase="done")
    msg = f"RUN-STATE: question {COUNTS} your call"
    assert _stop(tmp_path, msg, background_tasks=[], session_crons=[]) is None


def test_release_phase_still_guarded(tmp_path: Path) -> None:
    _run(tmp_path, phase="release")
    reason = _stop(tmp_path, _waiting(), background_tasks=[], session_crons=[])
    assert reason is not None and NO_WAKE in reason


def test_stop_hook_active_still_refuses_mid_run(tmp_path: Path) -> None:
    _run(tmp_path)
    kw: dict[str, object] = {"stop_hook_active": True, "background_tasks": [], "session_crons": []}
    reason = _stop(tmp_path, _waiting(), **kw)
    assert reason is not None and NO_WAKE in reason
    reason = _stop(tmp_path, f"RUN-STATE: question {COUNTS}", **kw)
    assert reason is not None and OPERATOR in reason


def test_missing_run_state_refused_once(tmp_path: Path) -> None:
    _run(tmp_path)
    kw: dict[str, object] = {"background_tasks": [{"id": "b"}]}
    assert _stop(tmp_path, "no state line", **kw) == guard.STOP_REASON
    assert _stop(tmp_path, "no state line", stop_hook_active=True, **kw) is None


def test_ledger_error_fails_open(tmp_path: Path) -> None:
    _run(tmp_path, raw="{not json")
    assert _stop(tmp_path, _waiting(), background_tasks=[], session_crons=[]) is None


def test_decide_stop_non_orchestrator_allowed() -> None:
    assert guard.decide_stop(False, False, "x", True, False) is None
