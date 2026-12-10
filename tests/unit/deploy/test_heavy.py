"""One-call heavy lock wrapper (T-OR05, ADR-0178)."""

from __future__ import annotations

import importlib.util
import os
import signal
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("heavy", ROOT / "scripts/ci/heavy.py")
assert _spec is not None and _spec.loader is not None
heavy = importlib.util.module_from_spec(_spec)
sys.modules["heavy"] = heavy
_spec.loader.exec_module(heavy)


def _to_main(sig: int) -> None:
    signal.pthread_kill(threading.main_thread().ident or 0, sig)


def _no_spawn(*_a: object, **_kw: object) -> None:
    pytest.fail("spawned")


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _run(tmp_path: Path, command: list[str], load: float, cores: int, wait_min: float = 20) -> int:
    clock = Clock()
    code = heavy.run(
        "p",
        command,
        lock_dir=tmp_path,
        wait_min=wait_min,
        load=lambda: load,
        cores=lambda: cores,
        clock=clock.time,
        sleep=clock.sleep,
    )
    assert isinstance(code, int)
    return code


def _hold(path: Path) -> int:
    fd = heavy.try_lock(path)
    assert fd is not None
    return int(fd)


def test_slot_two_only_below_twice_cores(tmp_path: Path) -> None:
    assert heavy.slots(1.9, 1) == 2
    assert heavy.slots(2.0, 1) == 1
    assert heavy.slots(7.9, 4) == 2
    assert heavy.slots(8.0, 4) == 1


def test_returns_command_exit_code(tmp_path: Path) -> None:
    assert _run(tmp_path, [sys.executable, "-c", "raise SystemExit(7)"], 0.0, 4) == 7
    assert _run(tmp_path, [sys.executable, "-c", "pass"], 0.0, 4) == 0


def test_uses_slot_two_when_one_is_held_and_load_low(tmp_path: Path) -> None:
    held = _hold(tmp_path / "p-heavy.lock")
    code = _run(tmp_path, [sys.executable, "-c", "pass"], 0.5, 4)
    heavy.unlock(held)
    assert code == 0


def test_busy_slot_one_and_high_load_times_out_75(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    held = _hold(tmp_path / "p-heavy.lock")
    code = _run(tmp_path, [sys.executable, "-c", "pass"], 9.0, 4, wait_min=1)
    heavy.unlock(held)
    assert code == 75
    err = capsys.readouterr().err.strip().splitlines()
    assert len(err) == 1 and "1 min" in err[0] and "p-heavy.lock" in err[0]


def test_killed_holder_frees_the_lock(tmp_path: Path) -> None:
    lock = tmp_path / "p-heavy.lock"
    script = textwrap.dedent(
        f"""
        import fcntl, sys, time
        f = open({str(lock)!r}, "a")
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("held", flush=True)
        time.sleep(60)
        """
    )
    child = subprocess.Popen(  # noqa: S603 - fixed interpreter and test script
        [sys.executable, "-c", script], stdout=subprocess.PIPE, text=True
    )
    try:
        assert child.stdout is not None and child.stdout.readline().strip() == "held"
        assert heavy.try_lock(lock) is None
    finally:
        child.kill()
        child.wait()
        if child.stdout is not None:
            child.stdout.close()
    deadline = time.time() + 5
    fd = None
    while fd is None and time.time() < deadline:
        fd = heavy.try_lock(lock)
    assert fd is not None
    heavy.unlock(fd)


def test_sigterm_reaches_child_and_lock_is_released(tmp_path: Path) -> None:
    pidfile = tmp_path / "child.pid"
    child_cmd = f"import os,time;open({str(pidfile)!r},'w').write(str(os.getpid()));time.sleep(60)"
    proc = subprocess.Popen(  # noqa: S603 - fixed interpreter and repo script
        [
            sys.executable,
            str(ROOT / "scripts/ci/heavy.py"),
            "run",
            "--plan",
            "p",
            "--lock-dir",
            str(tmp_path),
            "--",
            sys.executable,
            "-c",
            child_cmd,
        ]
    )
    deadline = time.time() + 10
    while time.time() < deadline and not (pidfile.exists() and pidfile.read_text()):
        time.sleep(0.05)
    child_pid = int(pidfile.read_text())
    proc.send_signal(signal.SIGTERM)
    assert proc.wait(timeout=10) == 128 + signal.SIGTERM
    with pytest.raises(ProcessLookupError):
        os.kill(child_pid, 0)
    fd = heavy.try_lock(tmp_path / "p-heavy.lock")
    assert fd is not None
    heavy.unlock(fd)


def test_signal_between_acquire_and_spawn_leaves_no_child_and_no_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spawned: list[object] = []
    real_try_lock = heavy.try_lock

    def lock_then_signal(path: Path) -> int | None:
        fd = real_try_lock(path)
        _to_main(signal.SIGTERM)  # lands right after the acquire, before Popen
        return int(fd) if fd is not None else None

    monkeypatch.setattr(heavy, "try_lock", lock_then_signal)
    monkeypatch.setattr(heavy.subprocess, "Popen", lambda *a, **_kw: spawned.append(a))
    old_term = signal.getsignal(signal.SIGTERM)
    code = _run(tmp_path, [sys.executable, "-c", "pass"], 0.0, 4)
    assert code == 128 + signal.SIGTERM
    assert spawned == []
    assert signal.getsignal(signal.SIGTERM) is old_term
    monkeypatch.setattr(heavy, "try_lock", real_try_lock)
    fd = heavy.try_lock(tmp_path / "p-heavy.lock")
    assert fd is not None
    heavy.unlock(fd)


def test_signal_in_acquire_window_with_a_live_other_thread_leaves_no_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kernel may hand a process-directed signal to another thread (T-MT30)."""
    stop = threading.Event()
    other = threading.Thread(target=stop.wait, daemon=True)
    other.start()
    real_try_lock = heavy.try_lock

    def lock_then_signal(path: Path) -> int | None:
        fd = real_try_lock(path)
        os.kill(os.getpid(), signal.SIGTERM)  # any thread may take it; the handler runs in main
        return int(fd) if fd is not None else None

    monkeypatch.setattr(heavy, "try_lock", lock_then_signal)
    monkeypatch.setattr(heavy.subprocess, "Popen", _no_spawn)
    try:
        code = _run(tmp_path, [sys.executable, "-c", "pass"], 0.0, 4)
    finally:
        stop.set()
        other.join()
    assert code == 128 + signal.SIGTERM
    monkeypatch.setattr(heavy, "try_lock", real_try_lock)
    fd = heavy.try_lock(tmp_path / "p-heavy.lock")
    assert fd is not None
    heavy.unlock(fd)


def _signal_on_first_restore(monkeypatch: pytest.MonkeyPatch) -> None:
    """SIGTERM to main at the first handler restore, i.e. inside `run`'s cleanup."""
    real = signal.signal
    seen: list[int] = []

    def wrapper(sig: int, handler: Any) -> Any:
        if getattr(handler, "__name__", "") != "handle" and not seen:
            seen.append(sig)
            _to_main(signal.SIGTERM)
        return real(sig, handler)

    monkeypatch.setattr(heavy.signal, "signal", wrapper)


def test_signal_during_cleanup_after_success_is_not_swallowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _signal_on_first_restore(monkeypatch)
    old_term = signal.getsignal(signal.SIGTERM)
    code = _run(tmp_path, [sys.executable, "-c", "pass"], 0.0, 4)
    monkeypatch.undo()
    assert code == 128 + signal.SIGTERM
    assert signal.getsignal(signal.SIGTERM) is old_term
    fd = heavy.try_lock(tmp_path / "p-heavy.lock")
    assert fd is not None
    heavy.unlock(fd)


def test_signal_during_cleanup_after_timeout_keeps_75_and_restores_handlers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = heavy.try_lock(tmp_path / "p-heavy.lock")
    assert held is not None
    _signal_on_first_restore(monkeypatch)
    old_term = signal.getsignal(signal.SIGTERM)
    try:
        code = _run(tmp_path, [sys.executable, "-c", "pass"], 99.0, 1, wait_min=0.0)
        monkeypatch.undo()
        assert code == heavy.EXIT_TIMEOUT
        assert signal.getsignal(signal.SIGTERM) is old_term
    finally:
        heavy.unlock(held)


def test_signal_right_after_popen_kills_the_child_and_frees_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pidfile = tmp_path / "child.pid"
    child_cmd = f"import os,time;open({str(pidfile)!r},'w').write(str(os.getpid()));time.sleep(60)"
    real_popen: Any = subprocess.Popen

    def popen_then_signal(*args: Any, **kwargs: Any) -> Any:
        child = real_popen(*args, **kwargs)
        deadline = time.time() + 10
        while time.time() < deadline and not (pidfile.exists() and pidfile.read_text()):
            time.sleep(0.02)
        _to_main(signal.SIGTERM)  # after Popen, before the handler sees the child
        return child

    monkeypatch.setattr(heavy.subprocess, "Popen", popen_then_signal)
    code = _run(tmp_path, [sys.executable, "-c", child_cmd], 0.0, 4)
    assert code == 128 + signal.SIGTERM
    with pytest.raises(ProcessLookupError):
        os.kill(int(pidfile.read_text()), 0)
    monkeypatch.undo()
    fd = heavy.try_lock(tmp_path / "p-heavy.lock")
    assert fd is not None
    heavy.unlock(fd)
