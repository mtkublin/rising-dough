"""Orchestrator run ledger (T-OR14): JSON state outside the repo, injected runners."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("orch_ledger", ROOT / "scripts/orch/ledger.py")
assert _spec is not None and _spec.loader is not None
lg = importlib.util.module_from_spec(_spec)
sys.modules["orch_ledger"] = lg
_spec.loader.exec_module(lg)

NOW = datetime(2026, 12, 7, 10, 0, 0, tzinfo=UTC)


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ORCH_RUN", raising=False)
    return tmp_path


def _state(home: Path, run: str = "r1") -> dict[str, Any]:
    data: dict[str, Any] = json.loads(
        (home / ".cache/budget-orch" / run / "state.json").read_text()
    )
    return data


def _run(argv: list[str], **kw: Any) -> tuple[int, list[str]]:
    kw.setdefault("now", NOW)
    kw.setdefault("gh", lambda _sha: [])
    kw.setdefault("worktrees", lambda: [])
    out: list[str] = []
    rc: int = lg.main(argv, out=out.append, **kw)
    return rc, out


def test_item_add_and_move_round_trip(home: Path) -> None:
    add = ["--run", "r1", "item", "add", "T-OR14", "--issue", "214", "--branch", "wi/x/T-OR14"]
    assert _run(add)[0] == 0
    move = [
        "--run", "r1", "item", "move", "T-OR14", "review",
        "--sha", "abc", "--agent", "a1", "--verdict", "PASS", "--tier", "T1",
    ]  # fmt: skip
    assert _run(move)[0] == 0
    assert _state(home)["items"] == [
        {
            "id": "T-OR14",
            "issue": 214,
            "branch": "wi/x/T-OR14",
            "sha": "abc",
            "stage": "review",
            "agent_id": "a1",
            "verdict": "PASS",
            "tier": "T1",
            "merged_at": None,
        }
    ]


def test_item_add_defaults_to_queued(home: Path) -> None:
    _run(["--run", "r1", "item", "add", "T-1", "--issue", "5"])
    item = _state(home)["items"][0]
    assert item["stage"] == "queued"
    assert item["branch"] is None and item["sha"] is None and item["tier"] is None


def test_move_unknown_item_and_bad_stage_fail(home: Path) -> None:
    assert _run(["--run", "r1", "item", "move", "nope", "merged"])[0] == 1
    _run(["--run", "r1", "item", "add", "T-1", "--issue", "5"])
    with pytest.raises(SystemExit):
        _run(["--run", "r1", "item", "move", "T-1", "bogus"])


def test_question_and_decision_add(home: Path) -> None:
    _run(["--run", "r1", "question", "add", "Ship now?"])
    _run(["--run", "r1", "decision", "add", "Use tier T1"])
    st = _state(home)
    assert st["questions"] == [{"text": "Ship now?", "added_at": "2026-12-07T10:00:00+00:00"}]
    assert st["decisions"] == ["Use tier T1"]
    assert st["charter"] == []


def test_run_from_env(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORCH_RUN", "envrun")
    _run(["question", "add", "q"])
    assert _state(home, "envrun")["questions"][0]["text"] == "q"


def test_run_missing_is_error(home: Path) -> None:
    assert _run(["status", "--line"])[0] == 2


def test_atomic_write_leaves_no_temp_file(home: Path) -> None:
    _run(["--run", "r1", "question", "add", "q"])
    files = sorted(p.name for p in (home / ".cache/budget-orch/r1").iterdir())
    assert files == ["state.json"]


def test_status_line_exact(home: Path) -> None:
    for i, stage in enumerate(["merged", "merged", "in-flight", "queued", "blocked", "review"]):
        _run(["--run", "r1", "item", "add", f"T-{i}", "--issue", str(i + 1)])
        _run(["--run", "r1", "item", "move", f"T-{i}", stage])
    _run(["--run", "r1", "question", "add", "q"])
    rc, out = _run(["--run", "r1", "status", "--line"])
    assert rc == 0
    assert out == ["merged=2 in-flight=1 queued=1 blocked=1 questions=1"]


def test_status_empty_line(home: Path) -> None:
    assert _run(["status", "--line", "--run", "smoke"])[1] == [
        "merged=0 in-flight=0 queued=0 blocked=0 questions=0"
    ]


def test_status_full_with_injected_runners(home: Path) -> None:
    _run(["--run", "r1", "item", "add", "T-1", "--issue", "5"])
    _run(["--run", "r1", "item", "move", "T-1", "in-flight", "--sha", "deadbeef"])
    seen: list[str] = []

    def gh(sha: str) -> list[dict[str, str]]:
        seen.append(sha)
        return [{"name": "e2e", "status": "completed", "conclusion": "success"}]

    rc, out = _run(["--run", "r1", "status"], gh=gh, worktrees=lambda: ["/w/agent-1", "/w/agent-2"])
    text = "\n".join(out)
    assert rc == 0 and seen == ["deadbeef"]
    assert "merged=0 in-flight=1 queued=0 blocked=0 questions=0" in text
    assert "T-1 deadbeef: e2e completed success" in text
    assert "/w/agent-1" in text and "/w/agent-2" in text


def test_default_gh_and_worktree_parsers(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if cmd[0] == "gh":
            body = '[{"name":"x","status":"queued","conclusion":""}]'
            return subprocess.CompletedProcess(cmd, 0, body, "")
        return subprocess.CompletedProcess(
            cmd, 0, "worktree /a\nHEAD 1\n\nworktree /b\nHEAD 2\n", ""
        )

    monkeypatch.setattr(lg.subprocess, "run", fake)
    assert lg.gh_runs("abc")[0]["name"] == "x"
    assert lg.git_worktrees() == ["/a", "/b"]
    assert calls[0][:4] == ["gh", "run", "list", "--commit"]


def _porcelain() -> str:
    cmd = ["git", "status", "--porcelain"]
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True).stdout  # noqa: S603  # nosec B603 (fixed git argv)


def test_no_repo_file_written(home: Path) -> None:
    before = _porcelain()
    _run(["--run", "r1", "item", "add", "T-1", "--issue", "1"])
    _run(["--run", "r1", "status"])
    assert _porcelain() == before
    assert (home / ".cache/budget-orch/r1/state.json").exists()


def test_charter_set_round_trip(home: Path) -> None:
    assert _run(["--run", "r1", "charter", "set", "auth", "migrations"])[0] == 0
    assert _state(home)["charter"] == ["auth", "migrations"]
    assert _run(["--run", "r1", "charter", "set", "csp-headers"])[0] == 0
    assert _state(home)["charter"] == ["csp-headers"]
    assert lg.load("r1").charter == ("csp-headers",)


def test_charter_set_rejects_unknown_class(home: Path) -> None:
    assert _run(["--run", "r1", "charter", "set", "auth", "bogus"])[0] == 1
    assert not (home / ".cache/budget-orch/r1/state.json").exists()


def test_goal_and_phase_set_and_status(home: Path) -> None:
    assert _run(["--run", "r1", "goal", "set", "live on prod"])[0] == 0
    assert _run(["--run", "r1", "phase", "set", "release"])[0] == 0
    data = _state(home)
    assert data["goal"] == "live on prod" and data["phase"] == "release"
    assert "finished" not in data
    out = _run(["--run", "r1", "status"])[1]
    assert out[1] == "goal: live on prod phase=release"


def test_phase_set_rejects_unknown(home: Path) -> None:
    with pytest.raises(SystemExit):
        _run(["--run", "r1", "phase", "set", "later"])


def test_legacy_file_loads_with_defaults(home: Path) -> None:
    path = home / ".cache/budget-orch/old/state.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"items": [], "work_branch": "wb"}))
    state = lg.load("old")
    assert (state.goal, state.phase, state.work_branch) == ("", "items", "wb")
    assert lg.run_active(state)


def test_legacy_finished_true_loads_as_done(home: Path) -> None:
    path = home / ".cache/budget-orch/old/state.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"finished": True}))
    assert lg.load("old").phase == "done"
    assert not lg.run_active(lg.load("old"))


def test_finished_flag_is_alias_of_phase_done(home: Path) -> None:
    _run(["--run", "r1", "run", "set", "--finished"])
    assert _state(home)["phase"] == "done"
    _run(["--run", "r1", "run", "set", "--work-branch", "wb"])
    assert _state(home)["phase"] == "done"
    assert not lg.run_active(lg.load("r1"))


def test_run_active_true_after_all_items_merged_until_done(home: Path) -> None:
    _run(["--run", "r1", "item", "add", "T-1", "--issue", "1"])
    _run(["--run", "r1", "item", "move", "T-1", "merged"])
    assert lg.run_active(lg.load("r1"))
    _run(["--run", "r1", "phase", "set", "release"])
    assert lg.run_active(lg.load("r1"))
    _run(["--run", "r1", "phase", "set", "done"])
    assert not lg.run_active(lg.load("r1"))


def test_first_write_records_session_from_env_and_keeps_it(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-A")
    _run(["--run", "r1", "run", "set", "--work-branch", "wb"])
    assert _state(home)["session"] == "sess-A"
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-B")
    _run(["--run", "r1", "goal", "set", "g"])
    assert _state(home)["session"] == "sess-A"
    _run(["--run", "r1", "run", "set", "--session", "sess-C"])
    assert _state(home)["session"] == "sess-C"


def test_run_for_session_returns_only_its_own_live_run(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    _run(["--run", "ra", "run", "set", "--session", "sess-A"])
    _run(["--run", "rb", "run", "set", "--session", "sess-B"])
    _run(["--run", "legacy", "goal", "set", "g"])
    _run(["--run", "rc", "run", "set", "--session", "sess-C"])
    _run(["--run", "rc", "phase", "set", "done"])
    assert lg.run_for_session("sess-A") == "ra"
    assert lg.run_for_session("sess-B") == "rb"
    assert lg.run_for_session("sess-C") is None
    assert lg.run_for_session("sess-none") is None
    assert lg.run_for_session("") is None
    assert lg.load("legacy").session == ""
