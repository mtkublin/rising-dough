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


Script = list[Exception | list[dict[str, Any]]]


def _failing_gh(script: Script, calls: list[str | None]) -> Any:
    items = iter(script)
    last: Script = [[]]

    def gh(branch: str | None) -> list[dict[str, Any]]:
        calls.append(branch)
        last[0:1] = [next(items, last[0])]
        step = last[0]
        if isinstance(step, Exception):
            raise step
        return step

    return gh


def _watch_gh(tmp_path: Path, ft: FakeTime, gh: Any, **kw: Any) -> tuple[int, str]:
    result: tuple[int, str] = wt.watch(
        "r1",
        shas=(SHA_A,),
        gh=gh,
        clock=ft.clock,
        sleep=ft.sleep,
        base_dir=tmp_path,
        wall=kw.pop("wall", lambda: 0.0),
        **kw,
    )
    return result


def test_three_consecutive_gh_failures_are_an_event(tmp_path: Path) -> None:
    ft = FakeTime()
    calls: list[str | None] = []
    gh = _failing_gh([wt.GhError("boom")], calls)
    assert _watch_gh(tmp_path, ft, gh) == (0, "WATCH: gh-error boom")
    assert len(calls) == 3
    assert ft.sleeps == [120, 120]


def test_gh_success_resets_the_failure_streak(tmp_path: Path) -> None:
    ft = FakeTime()
    ok: list[dict[str, Any]] = []
    errs = [wt.GhError("a"), wt.GhError("b"), ok, wt.GhError("c"), wt.GhError("d"), ok]
    assert _watch_gh(tmp_path, ft, _failing_gh(errs, [])) == (0, "tick")


def test_rate_limit_backs_off_and_reports_only_at_the_exit(tmp_path: Path) -> None:
    ft = FakeTime()
    calls: list[str | None] = []
    gh = _failing_gh([wt.GhError("HTTP 403: API rate limit exceeded", rate_limited=True)], calls)
    assert _watch_gh(tmp_path, ft, gh) == (0, "WATCH: gh-error rate-limited")
    assert ft.sleeps == [240, 480, 600, 600]
    assert len(calls) == 4


def test_rate_limit_recovery_returns_to_normal_polling(tmp_path: Path) -> None:
    ft = FakeTime()
    limited = wt.GhError("rate limit", rate_limited=True)
    gh = _failing_gh([limited, limited, []], [])
    assert _watch_gh(tmp_path, ft, gh) == (0, "tick")
    assert ft.sleeps[:3] == [240, 480, 120]


def test_is_rate_limited_matches_text_and_status() -> None:
    assert wt.is_rate_limited("gh: API rate limit exceeded for user")
    assert wt.is_rate_limited("gh: HTTP 429: too many")
    assert wt.is_rate_limited("HTTP 403: forbidden")
    assert not wt.is_rate_limited("HTTP 500: server error")


NOW = 1_800_000_000.0


def test_agent_events_new_commit_silent_and_baseline() -> None:
    old = NOW - 46 * 60
    agents = {"T-1": ("1" * 40, NOW - 60), "T-2": ("2" * 40, old), "T-3": ("3" * 40, NOW)}
    events, tips = wt.agent_events(None, agents, NOW, frozenset())
    assert events == ["WATCH: item T-2 silent 46m"]
    assert tips == {"T-1": "1" * 40, "T-2": "2" * 40, "T-3": "3" * 40}
    events, _ = wt.agent_events({"T-1": "9" * 40, "T-2": "2" * 40}, agents, NOW, frozenset({"T-2"}))
    assert events == ["WATCH: item T-1 new-commit 11111111"]
    fresh = {"T-1": ("1" * 40, NOW - 44 * 60)}
    assert wt.agent_events({"T-1": "1" * 40}, fresh, NOW, frozenset()) == ([], {"T-1": "1" * 40})


def test_silent_agent_event_exact_line(tmp_path: Path) -> None:
    agents = {"T-2": ("2" * 40, NOW - 50 * 60)}
    calls: list[str | None] = []
    result = _watch_gh(
        tmp_path, FakeTime(), _failing_gh([[]], calls), agents=lambda: agents, wall=lambda: NOW
    )
    assert result == (0, "WATCH: item T-2 silent 50m")
    assert calls == []


def test_new_commit_after_baseline_is_an_event(tmp_path: Path) -> None:
    ft = FakeTime()
    tips = [{"T-1": ("1" * 40, NOW)}, {"T-1": ("1" * 40, NOW)}, {"T-1": ("4" * 40, NOW)}]
    it = iter(tips)
    cur = [tips[0]]

    def agents() -> dict[str, tuple[str, float]]:
        cur[0] = next(it, cur[0])
        return cur[0]

    result = _watch_gh(tmp_path, ft, _failing_gh([[]], []), agents=agents, wall=lambda: NOW)
    assert result == (0, "WATCH: item T-1 new-commit 44444444")
    assert ft.sleeps == [120, 120]


def test_timer_event_exact_line(tmp_path: Path) -> None:
    until = wt.parse_until("2026-12-13T17:30Z")
    assert until.isoformat() == "2026-12-13T17:30:00+00:00"
    wall = {"t": until.timestamp() - 300}
    ft = FakeTime()

    def sleep(s: float) -> None:
        ft.sleep(s)
        wall["t"] += s

    result = wt.watch(
        "r1",
        shas=(SHA_A,),
        gh=_failing_gh([[]], []),
        clock=ft.clock,
        sleep=sleep,
        base_dir=tmp_path,
        wall=lambda: wall["t"],
        until=until,
    )
    assert result == (0, "WATCH: timer 2026-12-13T17:30Z")
    assert ft.sleeps == [120, 120, 120]


def test_worktree_branches_parses_porcelain() -> None:
    text = (
        "worktree /a\nHEAD abc\nbranch refs/heads/main\n\n"
        "worktree /b\nHEAD def\nbranch refs/heads/wi/feat/x/T-1\n\nworktree /c\nHEAD e\ndetached\n"
    )
    assert wt.worktree_branches(text) == {"main": "/a", "wi/feat/x/T-1": "/b"}


def test_silent_event_not_refired_after_restart(tmp_path: Path) -> None:
    agents = {"T-2": ("2" * 40, NOW - 50 * 60)}
    first = _watch_gh(
        tmp_path, FakeTime(), _failing_gh([[]], []), agents=lambda: agents, wall=lambda: NOW
    )
    assert first == (0, "WATCH: item T-2 silent 50m")
    stored = json.loads((tmp_path / "r1" / "agents.json").read_text())
    assert stored == {"T-2": "2" * 40, "silent:T-2": "2" * 40}
    second = _watch_gh(
        tmp_path, FakeTime(), _failing_gh([[]], []), agents=lambda: agents, wall=lambda: NOW
    )
    assert second == (0, "tick")
    moved = {"T-2": ("3" * 40, NOW - 50 * 60)}
    third = _watch_gh(
        tmp_path, FakeTime(), _failing_gh([[]], []), agents=lambda: moved, wall=lambda: NOW
    )
    assert third == (0, "WATCH: item T-2 new-commit 33333333")
