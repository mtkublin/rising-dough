"""Stop hook: the RUN-STATE line carries the `orch status --line` counts (T-OR22)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "agent_guard.py"
_spec = importlib.util.spec_from_file_location("agent_guard_runstate", _PATH)
assert _spec and _spec.loader
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard_runstate"] = guard
_spec.loader.exec_module(guard)

COUNTS = "merged=3 in-flight=2 queued=5 blocked=0 questions=1"


@pytest.mark.parametrize("word", ["waiting", "question", "blocked", "paused", "done"])
def test_each_state_word_with_counts_passes(word: str) -> None:
    assert guard.decide_stop(True, False, f"RUN-STATE: {word} {COUNTS}") is None


def test_extra_text_after_counts_passes() -> None:
    msg = f"Merged.\nRUN-STATE: waiting {COUNTS} — T-OR06 in review"
    assert guard.decide_stop(True, False, msg) is None


@pytest.mark.parametrize(
    "line",
    [
        "RUN-STATE: waiting T-OR06",
        "RUN-STATE: done",
        "RUN-STATE: paused merged=3 in-flight=2",
        "RUN-STATE: waiting in-flight=2 merged=3 queued=5 blocked=0 questions=1",
        "RUN-STATE: waiting merged=x in-flight=2 queued=5 blocked=0 questions=1",
        "RUN-STATE: maybe " + COUNTS,
        COUNTS,
    ],
)
def test_missing_or_misordered_counts_refuse(line: str) -> None:
    assert guard.decide_stop(True, False, line) == guard.STOP_REASON


def test_reason_ends_with_copy_ready_command() -> None:
    assert guard.STOP_REASON.endswith("`just orch status --line --run <run>`")


def test_second_stop_and_non_orchestrator_allowed() -> None:
    assert guard.decide_stop(True, True, "nothing") is None  # format refusal: once only
    assert guard.decide_stop(False, False, "nothing") is None
