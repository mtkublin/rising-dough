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

EXIT_TIMEOUT = 75
POLL_S = 5.0
DEFAULT_WAIT_MIN = 20.0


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


def _run_child(command: Sequence[str]) -> int:
    """Run the child in its own group; SIGTERM/SIGINT to us reach it before the lock drops."""
    child = subprocess.Popen(list(command), start_new_session=True)  # noqa: S603 - caller's own command
    caught: list[int] = []

    def forward(signum: int, _frame: object) -> None:
        caught.append(signum)
        with contextlib.suppress(ProcessLookupError):
            os.killpg(child.pid, signum)

    old = {sig: signal.signal(sig, forward) for sig in (signal.SIGTERM, signal.SIGINT)}
    try:
        code = child.wait()
    finally:
        for sig, handler in old.items():
            signal.signal(sig, handler)
    return 128 + caught[0] if caught else code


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
    deadline = clock() + wait_min * 60
    while True:
        for slot in range(1, slots(load(), cores()) + 1):
            fd = try_lock(lock_path(lock_dir, plan, slot))
            if fd is not None:
                try:
                    return _run_child(command)
                finally:
                    unlock(fd)
        if clock() >= deadline:
            first = lock_path(lock_dir, plan, 1)
            print(f"heavy: waited {wait_min:g} min, {first} still held", file=sys.stderr)
            return EXIT_TIMEOUT
        sleep(POLL_S)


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
