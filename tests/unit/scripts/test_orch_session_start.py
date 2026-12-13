"""T-OR16: SessionStart hook re-injects the run ledger after compaction."""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("orch_ledger_ss", ROOT / "scripts/orch/ledger.py")
assert _spec is not None and _spec.loader is not None
lg = importlib.util.module_from_spec(_spec)
sys.modules["orch_ledger_ss"] = lg
_spec.loader.exec_module(lg)

NOW = datetime(2026, 12, 7, 10, 0, 0, tzinfo=UTC)


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ORCH_RUN", raising=False)
    return tmp_path


def _orch(argv: list[str]) -> None:
    assert lg.main(argv, out=lambda _l: None, now=NOW) == 0


def _hook(source: str, payload: str | None = None) -> tuple[int, list[str]]:
    out: list[str] = []
    text = payload if payload is not None else json.dumps({"source": source})
    rc: int = lg.main(["session-start"], out=out.append, stdin=lambda: text)
    return rc, out


def _seed() -> None:
    _orch(["--run", "r1", "run", "set", "--work-branch", "orch-remediation"])
    _orch(["--run", "r1", "charter", "set", "auth"])
    _orch(["--run", "r1", "item", "add", "T-A", "--issue", "11", "--branch", "wi/x/T-A"])
    move = ["--run", "r1", "item", "move", "T-A", "in-flight", "--sha", "0123456789ab"]
    _orch([*move, "--agent", "ag1"])
    _orch(["--run", "r1", "item", "add", "T-B", "--issue", "12"])
    _orch(["--run", "r1", "item", "move", "T-B", "merged"])
    _orch(["--run", "r1", "question", "add", "which colour?"])
    for n in range(7):
        _orch(["--run", "r1", "decision", "add", f"d{n}"])


def test_compact_prints_block(home: Path) -> None:
    _seed()
    rc, out = _hook("compact")
    assert rc == 0
    assert len(out) <= 40
    assert "run=r1 work_branch=orch-remediation charter=auth" in out[0]
    assert "merged=1 in-flight=1 queued=0 blocked=0 questions=1" in out
    assert "item T-A #11 in-flight verdict=- branch=wi/x/T-A agent=ag1 sha=01234567" in out
    assert not any("T-B" in ln for ln in out)
    assert "question: which colour?" in out
    decisions = [ln for ln in out if ln.startswith("decision:")]
    assert decisions == [f"decision: d{n}" for n in range(2, 7)]
    assert out[-1] == (
        "next: act on pending reports (merge MERGE verdicts, return RETURN findings), then "
        "dispatch queued items; read the ledger with `just orch status --run r1`"
    )
    assert "reports pending: 0 (-)" in out


def test_resume_prints_and_env_run_wins(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed()
    _orch(["--run", "r2", "item", "add", "T-Z", "--issue", "99"])
    monkeypatch.setenv("ORCH_RUN", "r1")
    out = _hook("resume")[1]
    assert "run=r1" in out[0]


def test_most_recent_unfinished_run(home: Path) -> None:
    _seed()
    _orch(["--run", "r2", "item", "add", "T-Z", "--issue", "99"])
    _orch(["--run", "r2", "run", "set", "--finished"])
    assert "run=r1" in _hook("compact")[1][0]


@pytest.mark.parametrize("source", ["startup", "clear"])
def test_other_sources_silent(home: Path, source: str) -> None:
    _seed()
    assert _hook(source) == (0, [])


def test_no_run_silent(home: Path) -> None:
    assert _hook("compact") == (0, [])


@pytest.mark.parametrize("payload", ["not json", "[1]", ""])
def test_malformed_silent(home: Path, payload: str) -> None:
    _seed()
    assert _hook("compact", payload) == (0, [])


def test_corrupt_state_silent(home: Path) -> None:
    _seed()
    (home / ".cache/budget-orch/r1/state.json").write_text("{broken")
    assert _hook("compact") == (0, [])


def test_merge_stamps_merged_at(home: Path) -> None:
    _seed()
    state: dict[str, Any] = json.loads((home / ".cache/budget-orch/r1/state.json").read_text())
    by_id = {i["id"]: i for i in state["items"]}
    assert by_id["T-B"]["merged_at"] == "2026-12-07T10:00:00+00:00"
    assert by_id["T-A"]["merged_at"] is None


def test_pending_reports_and_verdict(home: Path) -> None:
    _seed()
    _orch(["--run", "r1", "item", "add", "T-C", "--issue", "13"])
    _orch(["--run", "r1", "item", "move", "T-C", "review", "--verdict", "RETURN"])
    out = _hook("compact")[1]
    assert "reports pending: 1 (T-C)" in out
    assert any(ln.startswith("item T-C #13 review verdict=RETURN ") for ln in out)
    assert "merged=1 in-flight=1 queued=0 blocked=0 questions=1" in out


def test_cap_keeps_next_line(home: Path) -> None:
    block = lg.session_block("r1", lg.Run(decisions=tuple(f"d{n}" for n in range(60))))
    assert len(block) <= 40
    assert block[-1].startswith("next: act on pending reports")


def test_stale_run_ignored_without_env(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed()
    old = time.time() - 13 * 3600
    os.utime(home / ".cache/budget-orch/r1/state.json", (old, old))
    assert _hook("compact") == (0, [])
    monkeypatch.setenv("ORCH_RUN", "r1")
    assert "run=r1" in _hook("compact")[1][0]


def test_corrupt_run_skipped_valid_used(home: Path) -> None:
    _seed()
    bad = home / ".cache/budget-orch/bad"
    bad.mkdir(parents=True)
    (bad / "state.json").write_text("{broken")
    assert "run=r1" in _hook("compact")[1][0]


def test_legacy_state_without_new_fields(home: Path) -> None:
    legacy = {
        "items": [{"id": "T-L", "issue": 5, "branch": None, "sha": None, "stage": "queued",
                   "agent_id": None, "verdict": None, "tier": None}],
        "questions": [],
        "decisions": [],
        "charter": [],
    }  # fmt: skip
    path = home / ".cache/budget-orch/old/state.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(legacy))
    status: list[str] = []
    assert lg.main(["--run", "old", "status", "--line"], out=status.append) == 0
    assert status == ["merged=0 in-flight=0 queued=1 blocked=0 questions=0"]
    out = _hook("compact")[1]
    assert "run=old work_branch=- charter=-" in out[0]
    assert "item T-L #5 queued verdict=- branch=- agent=- sha=-" in out


def test_module_parses_under_python39_grammar() -> None:
    src = (ROOT / "scripts/orch/ledger.py").read_text()
    ast.parse(src, feature_version=(3, 9))
    assert "datetime import UTC" not in src
    assert not any(ln.startswith("import tomllib") for ln in src.splitlines())


def test_block_goal_and_precedence_lines(home: Path) -> None:
    _seed()
    _orch(["--run", "r1", "goal", "set", "live on prod"])
    _orch(["--run", "r1", "phase", "set", "release"])
    out = _hook("compact")[1]
    assert len(out) <= 40
    assert out[1] == "goal: live on prod phase=release"
    assert out[2] == (
        "No-stop run: decide, record, file a follow-up; only the prod approval click waits"
    )


def test_phase_done_run_not_reinjected(home: Path) -> None:
    _seed()
    _orch(["--run", "r1", "phase", "set", "done"])
    assert _hook("compact") == (0, [])
