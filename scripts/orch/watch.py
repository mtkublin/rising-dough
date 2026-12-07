"""Single run watcher (T-OR15, ADR-0177 §1): replaces the ``sleep 1200`` heartbeat.

Polls CI with ONE ``gh run list`` call per 120 s, filters the ledger's tracked shas client-side
and exits on the first state change of a (sha, workflow) pair with ONE line
``<sha8> <workflow> <status>/<conclusion>``, or after 30 min with the line ``tick``. Run it in a
background Bash call; its exit re-invokes the orchestrator, which restarts it. It is the one
heartbeat of a run.

Scope: only the work branch is watched (``--branch``, one gh call per poll). Item ``wi/**``
branches are not: role agents never wait on CI (T-OR04) and items have no per-push CI to gate on.
The first poll of a run only records a baseline, so look at CI once before the first start.

State per run lives in ``~/.cache/budget-orch/<run>/``: ``watch.json`` (last seen state) and
``watch.pid`` (single instance). ``pidfile_path(run)`` is the pidfile location other tools
(the T-OR09 guard rule) reuse. A second start while the pid is alive prints ``already running``
and exits 0; a stale pid is replaced.

Usage: ``just orch-watch --run <run> [--branch <work branch>]``. Stdlib only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

POLL_S = 120
TICK_S = 30 * 60
GH_LIMIT = 100

GhList = Callable[[str | None], list[dict[str, Any]]]


def run_dir(run: str, base_dir: Path | None = None) -> Path:
    return (base_dir or Path.home() / ".cache" / "budget-orch") / run


def pidfile_path(run: str, base_dir: Path | None = None) -> Path:
    """Pidfile of the run's watcher: ``~/.cache/budget-orch/<run>/watch.pid``."""
    return run_dir(run, base_dir) / "watch.pid"


def _state_file(run: str, base_dir: Path | None) -> Path:
    return run_dir(run, base_dir) / "watch.json"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _read_pid(path: Path) -> int | None:
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None


def gh_run_list(branch: str | None) -> list[dict[str, Any]]:
    cmd = [
        "gh",
        "run",
        "list",
        "--json",
        "databaseId,headSha,name,status,conclusion",
        "--limit",
        str(GH_LIMIT),
    ]
    if branch:
        cmd += ["--branch", branch]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603 (fixed argv, no shell)
    if proc.returncode != 0:
        return []
    runs: list[dict[str, Any]] = json.loads(proc.stdout or "[]")
    return runs


def _snapshot(runs: list[dict[str, Any]], shas: frozenset[str]) -> dict[str, tuple[str, str, str]]:
    """``"<sha>|<workflow>"`` -> (sha, workflow, ``status/conclusion``); newest run wins."""
    out: dict[str, tuple[str, str, str]] = {}
    for r in runs:  # gh lists newest first: keep the first seen per key
        sha = str(r.get("headSha", ""))
        if sha not in shas:
            continue
        name = str(r.get("name", ""))
        out.setdefault(
            f"{sha}|{name}", (sha, name, f"{r.get('status') or ''}/{r.get('conclusion') or ''}")
        )
    return out


def _load_seen(path: Path) -> dict[str, str] | None:
    if not path.exists():
        return None
    seen: dict[str, str] = json.loads(path.read_text())
    return seen


def _save_seen(path: Path, seen: dict[str, str]) -> None:
    path.write_text(json.dumps(seen, indent=2, sort_keys=True) + "\n")


def _raise_exit(_signum: int, _frame: object) -> None:
    raise SystemExit(0)


def watch(  # injected ports (gh, clock, sleep, pid) keep the loop testable
    run: str,
    *,
    shas: Sequence[str],
    gh: GhList = gh_run_list,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    base_dir: Path | None = None,
    branch: str | None = None,
    pid_alive: Callable[[int], bool] = _pid_alive,
    pid: Callable[[], int] = os.getpid,
) -> tuple[int, str]:
    """Return ``(exit code, the one output line)``."""
    pidfile = pidfile_path(run, base_dir)
    pidfile.parent.mkdir(parents=True, exist_ok=True)
    other = _read_pid(pidfile)
    if other is not None and pid_alive(other):
        return 0, "already running"
    pidfile.write_text(str(pid()))
    previous = signal.signal(signal.SIGTERM, _raise_exit)  # so `finally` removes the pidfile
    try:
        return 0, _loop(
            run,
            shas=frozenset(shas),
            gh=gh,
            clock=clock,
            sleep=sleep,
            base_dir=base_dir,
            branch=branch,
        )
    finally:
        signal.signal(signal.SIGTERM, previous)
        pidfile.unlink(missing_ok=True)


def _loop(
    run: str,
    *,
    shas: frozenset[str],
    gh: GhList,
    clock: Callable[[], float],
    sleep: Callable[[float], None],
    base_dir: Path | None,
    branch: str | None,
) -> str:
    state = _state_file(run, base_dir)
    seen = _load_seen(state)  # None: first ever poll is the baseline, not a change
    start = clock()
    while clock() - start < TICK_S:
        snap = _snapshot(gh(branch), shas)
        current = {k: v[2] for k, v in snap.items()}
        if seen is None:
            seen = current
            _save_seen(state, seen)
        else:
            for key, (sha, name, label) in snap.items():
                if seen.get(key) != label:
                    _save_seen(state, {**seen, key: label})
                    return f"{sha[:8]} {name} {label}"
        sleep(POLL_S)
    return "tick"


def _tracked_shas(run: str) -> list[str]:
    spec = importlib.util.spec_from_file_location(
        "orch_ledger", Path(__file__).with_name("ledger.py")
    )
    assert spec is not None and spec.loader is not None  # sibling file always exists
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("orch_ledger", mod)
    spec.loader.exec_module(mod)
    return [i.sha for i in mod.load(run).items if i.sha and i.stage != "merged"]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("--run", required=True, help="ledger run name")
    ap.add_argument("--branch", help="work branch to list runs for (gh --branch)")
    args = ap.parse_args(argv)
    rc, line = watch(args.run, shas=_tracked_shas(args.run), branch=args.branch)
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
