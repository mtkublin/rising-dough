"""T-OR16: SessionStart hook re-injects the run ledger after compaction."""

from __future__ import annotations

import importlib.util
import json
import sys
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
    assert "item T-A #11 in-flight branch=wi/x/T-A agent=ag1 sha=01234567" in out
    assert not any("T-B" in ln for ln in out)
    assert "question: which colour?" in out
    decisions = [ln for ln in out if ln.startswith("decision:")]
    assert decisions == [f"decision: d{n}" for n in range(2, 7)]
    assert out[-1] == "next: read the ledger with `just orch status --run r1`"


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
