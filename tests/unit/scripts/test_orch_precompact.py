"""T-OA04: PreCompact hook prints summarizer instructions for a live run."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("orch_ledger_pc", ROOT / "scripts/orch/ledger.py")
assert _spec is not None and _spec.loader is not None
lg = importlib.util.module_from_spec(_spec)
sys.modules["orch_ledger_pc"] = lg
_spec.loader.exec_module(lg)

NOW = datetime(2026, 12, 7, 10, 0, 0, tzinfo=UTC)


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ORCH_RUN", raising=False)
    return tmp_path


def _orch(argv: list[str]) -> None:
    assert lg.main(argv, out=lambda _l: None, now=NOW) == 0


def _hook(payload: str) -> tuple[int, list[str]]:
    out: list[str] = []
    rc: int = lg.main(["precompact"], out=out.append, stdin=lambda: payload)
    return rc, out


def _seed() -> None:
    _orch(["--run", "r1", "run", "set", "--work-branch", "feat/x"])
    _orch(["--run", "r1", "goal", "set", "green PR"])
    _orch(["--run", "r1", "charter", "set", "auth"])
    _orch(["--run", "r1", "item", "add", "T-A", "--issue", "11", "--branch", "wi/x/T-A"])
    move = ["--run", "r1", "item", "move", "T-A", "in-flight", "--sha", "0123456789ab"]
    _orch([*move, "--agent", "ag1"])
    _orch(["--run", "r1", "item", "add", "T-B", "--issue", "12"])
    _orch(["--run", "r1", "item", "move", "T-B", "merged", "--sha", "ffffffffffff"])
    for n in range(7):
        _orch(["--run", "r1", "decision", "add", f"d{n}"])


def test_exact_output(home: Path) -> None:
    _seed()
    rc, out = _hook(json.dumps({"trigger": "auto", "custom_instructions": ""}))
    assert rc == 0
    assert out == [
        "Orchestrator run `r1` is active. In the compaction summary keep VERBATIM:",
        "- run goal: green PR (phase items, work branch feat/x)",
        "- charter / pre-approvals: auth",
        "- precedence rule: No-stop run: decide, record, file a follow-up; "
        "only the prod approval click waits",
        "- open items with branch and agent ids: T-A #11 in-flight branch=wi/x/T-A agent=ag1",
        "- last 5 decisions: d2 | d3 | d4 | d5 | d6",
        "- CI run ids / shas the ledger knows: T-A=01234567",
        "Then re-read the ledger with `just orch status --run r1`.",
    ]
    assert sum(len(ln) + 1 for ln in out) < 2000


def test_silent_without_run(home: Path) -> None:
    assert _hook('{"trigger": "manual"}') == (0, [])


def test_silent_when_done(home: Path) -> None:
    _seed()
    _orch(["--run", "r1", "phase", "set", "done"])
    assert _hook("{}") == (0, [])


@pytest.mark.parametrize("payload", ["not json", "[1]"])
def test_silent_on_malformed_stdin(home: Path, payload: str) -> None:
    _seed()
    assert _hook(payload) == (0, [])


def test_silent_on_corrupt_state(home: Path) -> None:
    _seed()
    (home / ".cache/budget-orch/r1/state.json").write_text("{broken")
    assert _hook("{}") == (0, [])


def test_cli_exit_zero_without_run(home: Path) -> None:
    proc = subprocess.run(  # noqa: S603  # nosec B603 (fixed argv, no shell)
        [sys.executable, str(ROOT / "scripts/orch/ledger.py"), "precompact"],
        input="",
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
        check=False,
    )
    assert (proc.returncode, proc.stdout) == (0, "")
