#!/usr/bin/env python3
"""One-call heavy lock for orchestrated runs (T-OR05, ADR-0178 heavy lock).

    uv run python scripts/ci/heavy.py run --plan <plan> [--wait-min 20] -- <cmd...>

Takes /tmp/<plan>-heavy.lock (slot 1) or /tmp/<plan>-heavy-2.lock (slot 2, only while the
5-min load average is under 2 x cores), runs <cmd> as a child while holding it and returns
its exit code. The locks are plain files under fcntl.flock: the OS frees one when its holder
dies, so there is no stale-lock judgement. Waiting past --wait-min exits 75 with one line.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

EXIT_TIMEOUT = 75
POLL_S = 5.0
DEFAULT_WAIT_MIN = 20.0
_SIGNALS = (signal.SIGTERM, signal.SIGINT)


def slots(load: float, cores: int) -> int:
    """Lock slots usable now: the second one only while load is under 2 x cores."""
    return 2 if load < 2 * cores else 1


def lock_path(lock_dir: Path, plan: str, slot: int) -> Path:
    return lock_dir / (f"{plan}-heavy.lock" if slot == 1 else f"{plan}-heavy-{slot}.lock")


def try_lock(path: Path) -> int | None:
    """Non-blocking exclusive flock; the open fd while held, None when someone holds it."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def unlock(fd: int) -> None:
    os.close(fd)  # closing drops the flock


class _InterruptedError(Exception):
    """SIGTERM/SIGINT arrived while no child ran: unwind (the lock drops in `finally`)."""

    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def _run_child(command: Sequence[str], state: dict[str, Any]) -> int:
    """Run the child in its own group; a signal that landed before it started kills it at once."""
    # A signal during the spawn is only recorded (masking it would hand the child a blocked
    # SIGTERM); it is forwarded as soon as the child is known.
    state["spawning"] = True
    try:
        child = subprocess.Popen(list(command), start_new_session=True)  # noqa: S603 - caller's own command
        state["child"] = child
    finally:
        state["spawning"] = False
    if state["caught"]:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(child.pid, state["caught"][0])
    code = child.wait()
    return 128 + state["caught"][0] if state["caught"] else code


def _acquire(
    plan: str,
    *,
    lock_dir: Path,
    deadline: float,
    wait_min: float,
    load: Callable[[], float],
    cores: Callable[[], int],
    clock: Callable[[], float],
    sleep: Callable[[float], None],
    state: dict[str, Any],
) -> int | None:
    """The held lock fd (also in `state`, so `run` frees it), None after the wait ran out."""
    while True:
        for slot in range(1, slots(load(), cores()) + 1):
            # A signal in the flock-to-store window would leak the fd. Masking is per thread (the
            # kernel may deliver to another one), so the handler only records while `acquiring`.
            state["acquiring"] = True
            try:
                fd = try_lock(lock_path(lock_dir, plan, slot))
                state["fd"] = fd
            finally:
                state["acquiring"] = False
            if state["caught"]:
                raise _InterruptedError(state["caught"][0])  # fd is in `state`: `run` frees it
            if fd is not None:
                return fd
        if clock() >= deadline:
            first = lock_path(lock_dir, plan, 1)
            print(f"heavy: waited {wait_min:g} min, {first} still held", file=sys.stderr)
            return None
        sleep(POLL_S)


def run(
    plan: str,
    command: Sequence[str],
    *,
    lock_dir: Path,
    wait_min: float = DEFAULT_WAIT_MIN,
    load: Callable[[], float] = lambda: os.getloadavg()[1],
    cores: Callable[[], int] = lambda: os.cpu_count() or 1,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Handlers go in before the lock and the child; every path drops the lock in `finally`."""
    state: dict[str, Any] = {
        "child": None,
        "caught": [],
        "fd": None,
        "spawning": False,
        "acquiring": False,
        "closing": False,
    }

    def handle(signum: int, _frame: object) -> None:
        state["caught"].append(signum)
        child = state["child"]
        if child is None:
            if state["spawning"] or state["acquiring"] or state["closing"]:
                return  # recorded; acted on once the window closes
            raise _InterruptedError(signum)
        if child.poll() is None:  # a reaped child's group id may already belong to someone else
            with contextlib.suppress(ProcessLookupError):
                os.killpg(child.pid, signum)

    old = {sig: signal.signal(sig, handle) for sig in _SIGNALS}
    result = 0
    try:
        deadline = clock() + wait_min * 60
        fd = _acquire(
            plan,
            lock_dir=lock_dir,
            deadline=deadline,
            wait_min=wait_min,
            load=load,
            cores=cores,
            clock=clock,
            sleep=sleep,
            state=state,
        )
        result = EXIT_TIMEOUT if fd is None else _run_child(command, state)
    except _InterruptedError as stop:
        result = 128 + stop.signum
    finally:
        state["closing"] = True  # record-only: a signal here must not skip the unlock
        if state["fd"] is not None:
            unlock(state["fd"])
        for sig, handler in old.items():
            signal.signal(sig, handler)
    if result == 0 and state["caught"]:
        return 128 + state["caught"][0]  # a signal recorded during cleanup is not swallowed
    return result


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="heavy.py")
    sub = parser.add_subparsers(dest="action", required=True)
    runner = sub.add_parser("run", help="run a command under the heavy lock")
    runner.add_argument("--plan", required=True)
    runner.add_argument("--wait-min", type=float, default=DEFAULT_WAIT_MIN)
    runner.add_argument("--lock-dir", type=Path, default=Path("/tmp"))  # noqa: S108 - shared lock files
    runner.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("a command is required after --")
    return run(args.plan, command, lock_dir=args.lock_dir, wait_min=args.wait_min)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
