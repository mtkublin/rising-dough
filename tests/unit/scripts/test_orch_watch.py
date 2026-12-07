"""Orchestrator run watcher (T-OR15): one gh call per poll, exact output lines, single instance."""

from __future__ import annotations

import importlib.util
import json
import signal
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("orch_watch", ROOT / "scripts/orch/watch.py")
assert _spec is not None and _spec.loader is not None
wt = importlib.util.module_from_spec(_spec)
sys.modules["orch_watch"] = wt
_spec.loader.exec_module(wt)

SHA_A = "a" * 8 + "1" * 32
SHA_B = "b" * 8 + "2" * 32
SHA_OTHER = "c" * 40


class FakeTime:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _run(sha: str, name: str, status: str, conclusion: str = "") -> dict[str, Any]:
    return {
        "databaseId": 1,
        "headSha": sha,
        "name": name,
        "status": status,
        "conclusion": conclusion,
    }


def _watch(
    tmp_path: Path,
    ft: FakeTime,
    script: list[list[dict[str, Any]]],
    calls: list[str | None],
    **kw: Any,
) -> tuple[int, str]:
    snapshots = iter(script)
    last: list[list[dict[str, Any]]] = [[]]

    def gh(branch: str | None) -> list[dict[str, Any]]:
        calls.append(branch)
        last[0] = next(snapshots, last[0])
        return last[0]

    result: tuple[int, str] = wt.watch(
        "r1",
        shas=kw.pop("shas", (SHA_A, SHA_B)),
        gh=gh,
        clock=ft.clock,
        sleep=ft.sleep,
        base_dir=tmp_path,
        **kw,
    )
    return result


def test_change_exits_with_exact_line(tmp_path: Path) -> None:
    ft = FakeTime()
    calls: list[str | None] = []
    script = [
        [_run(SHA_A, "pr-gate", "in_progress")],
        [_run(SHA_A, "pr-gate", "in_progress")],
        [_run(SHA_A, "pr-gate", "completed", "success"), _run(SHA_OTHER, "x", "queued")],
    ]
    rc, line = _watch(tmp_path, ft, script, calls)
    assert (rc, line) == (0, "aaaaaaaa pr-gate completed/success")
    assert len(calls) == 3
    assert ft.sleeps == [120, 120]
    saved = json.loads((tmp_path / "r1" / "watch.json").read_text())
    assert saved == {f"{SHA_A}|pr-gate": "completed/success"}


def test_untracked_shas_are_ignored_and_branch_passed(tmp_path: Path) -> None:
    ft = FakeTime()
    calls: list[str | None] = []
    script = [[_run(SHA_OTHER, "x", "queued")], [_run(SHA_OTHER, "x", "completed", "failure")]]
    rc, line = _watch(tmp_path, ft, script, calls, branch="orch-remediation")
    assert (rc, line) == (0, "tick")
    assert calls == ["orch-remediation"] * 15


def test_no_change_ticks_after_30_min_with_15_calls(tmp_path: Path) -> None:
    ft = FakeTime()
    calls: list[str | None] = []
    steady = [_run(SHA_A, "pr-gate", "in_progress")]
    rc, line = _watch(tmp_path, ft, [steady], calls)
    assert (rc, line) == (0, "tick")
    assert len(calls) == 15
    assert ft.now == 1800


def test_restart_after_change_does_not_repeat_it(tmp_path: Path) -> None:
    snap = [_run(SHA_A, "pr-gate", "completed", "success")]
    _watch(tmp_path, FakeTime(), [[_run(SHA_A, "pr-gate", "queued")], snap], [])
    calls: list[str | None] = []
    rc, line = _watch(tmp_path, FakeTime(), [snap], calls)
    assert (rc, line) == (0, "tick")
    assert len(calls) == 15


def test_new_workflow_after_baseline_is_a_change(tmp_path: Path) -> None:
    ft = FakeTime()
    first = [_run(SHA_A, "pr-gate", "queued")]
    second = [*first, _run(SHA_A, "e2e", "queued")]
    rc, line = _watch(tmp_path, ft, [first, second], [])
    assert (rc, line) == (0, "aaaaaaaa e2e queued/")


def test_many_shas_one_gh_call_per_poll(tmp_path: Path) -> None:
    shas = tuple(f"{i:08x}" + "0" * 32 for i in range(12))
    calls: list[str | None] = []
    _watch(tmp_path, FakeTime(), [[_run(shas[0], "w", "queued")]], calls, shas=shas)
    assert len(calls) == 15


def test_live_pid_means_already_running(tmp_path: Path) -> None:
    pidfile = wt.pidfile_path("r1", tmp_path)
    pidfile.parent.mkdir(parents=True)
    pidfile.write_text("4242")
    calls: list[str | None] = []
    rc, line = _watch(tmp_path, FakeTime(), [[]], calls, pid_alive=lambda pid: pid == 4242)
    assert (rc, line) == (0, "already running")
    assert calls == []
    assert pidfile.read_text() == "4242"


def test_stale_pid_is_replaced_and_removed_on_exit(tmp_path: Path) -> None:
    pidfile = wt.pidfile_path("r1", tmp_path)
    pidfile.parent.mkdir(parents=True)
    pidfile.write_text("4242")
    seen: list[str] = []

    def gh(branch: str | None) -> list[dict[str, Any]]:
        seen.append(pidfile.read_text())
        return []

    ft = FakeTime()
    rc, line = wt.watch(
        "r1",
        shas=(SHA_A,),
        gh=gh,
        clock=ft.clock,
        sleep=ft.sleep,
        base_dir=tmp_path,
        pid_alive=lambda _pid: False,
        pid=lambda: 777,
    )
    assert (rc, line) == (0, "tick")
    assert seen[0] == "777"
    assert not pidfile.exists()


def test_pidfile_path_is_under_run_dir() -> None:
    assert wt.pidfile_path("r1") == Path.home() / ".cache" / "budget-orch" / "r1" / "watch.pid"


def test_two_changes_in_one_poll_are_reported_one_per_run(tmp_path: Path) -> None:
    base = [_run(SHA_A, "pr-gate", "queued"), _run(SHA_B, "e2e", "queued")]
    done = [
        _run(SHA_A, "pr-gate", "completed", "success"),
        _run(SHA_B, "e2e", "completed", "failure"),
    ]
    first = _watch(tmp_path, FakeTime(), [base, done], [])
    second = _watch(tmp_path, FakeTime(), [done], [])
    assert first == (0, "aaaaaaaa pr-gate completed/success")
    assert second == (0, "bbbbbbbb e2e completed/failure")


def test_sigterm_removes_pidfile_and_restores_handler(tmp_path: Path) -> None:
    pidfile = wt.pidfile_path("r1", tmp_path)
    before = signal.getsignal(signal.SIGTERM)

    def gh(branch: str | None) -> list[dict[str, Any]]:
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler)
        handler(signal.SIGTERM, None)
        return []

    ft = FakeTime()
    try:
        wt.watch("r1", shas=(SHA_A,), gh=gh, clock=ft.clock, sleep=ft.sleep, base_dir=tmp_path)
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("SIGTERM handler must raise SystemExit")
    assert not pidfile.exists()
    assert signal.getsignal(signal.SIGTERM) == before
