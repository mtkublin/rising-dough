"""Single run watcher (T-OR15, ADR-0178 §1): replaces the ``sleep 1200`` heartbeat.

Polls CI with ONE ``gh run list`` call per 120 s, filters the ledger's tracked shas client-side
and exits on the first state change of a (sha, workflow) pair with ONE line
``<sha8> <workflow> <status>/<conclusion>``, or after 30 min with the line ``tick``. Run it in a
background Bash call; its exit re-invokes the orchestrator, which restarts it. It is the one
heartbeat of a run.

Scope: only the work branch is watched (``--branch``, one gh call per poll). Item ``wi/**``
branches are not CI-watched: role agents never wait on CI (T-OR04) and items have no per-push CI
to gate on. The first poll of a run only records a baseline, so look at CI once before the first
start.

Other events (T-OA06), each ONE line starting ``WATCH:``:

- ``WATCH: gh-error <msg>``: 3 consecutive failing gh calls. A rate limit (stderr "rate limit",
  HTTP 403/429) is not counted: the poll interval doubles (max 10 min) and
  ``WATCH: gh-error rate-limited`` is printed only if gh still fails at the 30-min exit.
- ``WATCH: item <ID> new-commit <sha8>``: the branch ``wi/<work branch>/<ID>`` of an in-flight
  ledger item (``wi/<work branch>/703`` for item ``#703``, ``ids.branch_segment``) moved since
  the last look (the first look is the baseline, kept in ``agents.json``).
- ``WATCH: item <ID> silent <minutes>m``: its last commit is older than 45 min (once per item
  and commit; the mark is persisted in ``agents.json`` as ``silent:<ID>``, so a restart is quiet).
- ``WATCH: timer <iso>``: ``--until <ISO UTC>`` reached (external waits).

State per run lives in ``~/.cache/budget-orch/<run>/``: ``watch.json`` (last seen state),
``agents.json`` (item tips) and ``watch.pid`` (single instance). ``pidfile_path(run)`` is the
pidfile location other tools (the T-OR09 guard rule) reuse. A second start while the pid is alive
prints ``already running`` and exits 0; a stale pid is replaced.

Usage: ``just orch-watch --run <run> [--branch <work branch>] [--until 2026-12-13T17:30Z]``.
Stdlib only.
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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

POLL_S = 120
TICK_S = 30 * 60
GH_LIMIT = 100
GH_FAIL_LIMIT = 3
BACKOFF_MAX_S = 600
SILENT_AFTER_S = 45 * 60
UTC_TZ = timezone(timedelta(0))  # datetime.UTC is 3.11+; keep the script version-agnostic

GhList = Callable[[str | None], list[dict[str, Any]]]
# item id -> (branch tip sha, committer time as epoch seconds) for the in-flight items
Agents = Callable[[], dict[str, tuple[str, float]]]


class GhError(Exception):
    """A failing gh call; ``rate_limited`` marks a rate-limit response (backoff, not a failure)."""

    def __init__(self, message: str, *, rate_limited: bool = False) -> None:
        super().__init__(message)
        self.rate_limited = rate_limited


def is_rate_limited(stderr: str) -> bool:
    low = stderr.lower()
    return "rate limit" in low or "http 403" in low or "http 429" in low


def _no_agents() -> dict[str, tuple[str, float]]:
    return {}


def run_dir(run: str, base_dir: Path | None = None) -> Path:
    return (base_dir or Path.home() / ".cache" / "budget-orch") / run


def pidfile_path(run: str, base_dir: Path | None = None) -> Path:
    """Pidfile of the run's watcher: ``~/.cache/budget-orch/<run>/watch.pid``."""
    return run_dir(run, base_dir) / "watch.pid"


def _state_file(run: str, base_dir: Path | None) -> Path:
    return run_dir(run, base_dir) / "watch.json"


def pid_alive(pid: int) -> bool:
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
        msg = " ".join(proc.stderr.split()) or f"gh exited {proc.returncode}"
        raise GhError(msg, rate_limited=is_rate_limited(proc.stderr))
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


def next_backoff(current: float) -> float:
    """Poll interval after a rate-limit response: doubled, capped at ``BACKOFF_MAX_S``."""
    return min(current * 2, BACKOFF_MAX_S)


def agent_events(
    previous: dict[str, str] | None,
    agents: dict[str, tuple[str, float]],
    now: float,
    already_silent: frozenset[str],
) -> tuple[list[str], dict[str, str]]:
    """Event lines for the in-flight items plus the new tip map (pure; ``now`` is epoch seconds).

    ``previous`` None is the baseline look: no new-commit events. A moved tip wins over silence.
    """
    tips = {item: sha for item, (sha, _t) in agents.items()}
    events: list[str] = []
    for item, (sha, committed) in sorted(agents.items()):
        if previous is not None and item in previous and previous[item] != sha:
            events.append(f"WATCH: item {item} new-commit {sha[:8]}")
        elif now - committed > SILENT_AFTER_S and item not in already_silent:
            events.append(f"WATCH: item {item} silent {int((now - committed) // 60)}m")
    return events, tips


def timer_event(until: datetime | None, now: float) -> str | None:
    if until is not None and now >= until.timestamp():
        return f"WATCH: timer {until.strftime('%Y-%m-%dT%H:%MZ')}"
    return None


def parse_until(text: str) -> datetime:
    """``2026-12-13T17:30Z`` (or ``...+00:00``, seconds optional) -> aware UTC datetime."""
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC_TZ)
    return parsed.astimezone(UTC_TZ)


def watch(  # injected ports (gh, clock, sleep, pid) keep the loop testable
    run: str,
    *,
    shas: Sequence[str],
    gh: GhList = gh_run_list,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    base_dir: Path | None = None,
    branch: str | None = None,
    pid_alive: Callable[[int], bool] = pid_alive,
    pid: Callable[[], int] = os.getpid,
    agents: Agents = _no_agents,
    wall: Callable[[], float] = time.time,
    until: datetime | None = None,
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
            agents=agents,
            wall=wall,
            until=until,
        )
    finally:
        signal.signal(signal.SIGTERM, previous)
        pidfile.unlink(missing_ok=True)


def _agent_line(agents: Agents, wall: Callable[[], float], path: Path) -> str | None:
    """First agent event; the once-only silent mark (``silent:<item>`` -> tip sha) is persisted."""
    stored: dict[str, str] | None = json.loads(path.read_text()) if path.exists() else None
    current = agents()
    silent = frozenset(
        item for item, (sha, _t) in current.items() if (stored or {}).get(f"silent:{item}") == sha
    )
    events, new_tips = agent_events(stored, current, wall(), silent)
    merged = {**(stored or {}), **new_tips}
    if events and " silent " in events[0]:
        item = events[0].split()[2]
        merged[f"silent:{item}"] = new_tips[item]
    path.write_text(json.dumps(merged, indent=2, sort_keys=True) + "\n")
    return events[0] if events else None


def _loop(
    run: str,
    *,
    shas: frozenset[str],
    gh: GhList,
    clock: Callable[[], float],
    sleep: Callable[[float], None],
    base_dir: Path | None,
    branch: str | None,
    agents: Agents,
    wall: Callable[[], float],
    until: datetime | None,
) -> str:
    state = _state_file(run, base_dir)
    agents_file = state.with_name("agents.json")
    seen = _load_seen(state)  # None: first ever poll is the baseline, not a change
    start = clock()
    failures = 0
    interval: float = POLL_S
    rate_limited = False
    while clock() - start < TICK_S:
        line = timer_event(until, wall()) or _agent_line(agents, wall, agents_file)
        if line:
            return line
        try:
            runs = gh(branch)
        except GhError as exc:
            if exc.rate_limited:
                rate_limited = True
                interval = next_backoff(interval)
            else:
                failures += 1
                if failures >= GH_FAIL_LIMIT:
                    return f"WATCH: gh-error {exc}"
            sleep(interval)
            continue
        failures, interval, rate_limited = 0, POLL_S, False
        snap = _snapshot(runs, shas)
        current = {k: v[2] for k, v in snap.items()}
        if seen is None:
            seen = current
            _save_seen(state, seen)
        else:
            for key, (sha, name, label) in snap.items():
                if seen.get(key) != label:
                    _save_seen(state, {**seen, key: label})
                    return f"{sha[:8]} {name} {label}"
        sleep(interval)
    return "WATCH: gh-error rate-limited" if rate_limited else "tick"


def _git_out(*args: str) -> str:
    cmd = ["git", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603 (fixed argv, no shell)
    return proc.stdout if proc.returncode == 0 else ""


def worktree_branches(porcelain: str) -> dict[str, str]:
    """``branch name`` -> worktree path from ``git worktree list --porcelain`` output."""
    out: dict[str, str] = {}
    path = ""
    for ln in porcelain.splitlines():
        if ln.startswith("worktree "):
            path = ln.removeprefix("worktree ")
        elif ln.startswith("branch refs/heads/"):
            out[ln.removeprefix("branch refs/heads/")] = path
    return out


def ledger_agents(items: Sequence[str], work_branch: str) -> dict[str, tuple[str, float]]:
    """Tip sha and commit time of ``wi/<work_branch>/<ID>`` for each in-flight item id
    (``#703`` -> ``wi/<work_branch>/703``; a T-id is the branch segment as is)."""
    trees = worktree_branches(_git_out("worktree", "list", "--porcelain"))
    ids = _ids()
    found: dict[str, tuple[str, float]] = {}
    for item in items:
        path = trees.get(ids.item_branch(work_branch, item))
        if not path:
            continue
        tip, _, committed = _git_out("-C", path, "log", "-1", "--format=%H %ct").partition(" ")
        if tip and committed:
            found[item] = (tip, float(committed))
    return found


def _ids() -> Any:
    spec = importlib.util.spec_from_file_location("orch_ids", Path(__file__).with_name("ids.py"))
    assert spec is not None and spec.loader is not None  # sibling file always exists
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ledger(run: str) -> Any:
    spec = importlib.util.spec_from_file_location(
        "orch_ledger", Path(__file__).with_name("ledger.py")
    )
    assert spec is not None and spec.loader is not None  # sibling file always exists
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("orch_ledger", mod)
    spec.loader.exec_module(mod)
    return mod.load(run)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("--run", required=True, help="ledger run name")
    ap.add_argument("--branch", help="work branch to list runs for (gh --branch)")
    ap.add_argument("--until", type=parse_until, help="ISO UTC time for a WATCH: timer exit")
    args = ap.parse_args(argv)
    ledger = _ledger(args.run)
    shas = [i.sha for i in ledger.items if i.sha and i.stage != "merged"]
    in_flight = [i.id for i in ledger.items if i.stage == "in-flight"]
    work = ledger.work_branch or args.branch or ""

    def agents() -> dict[str, tuple[str, float]]:
        return ledger_agents(in_flight, work) if work else {}

    rc, line = watch(args.run, shas=shas, branch=args.branch, agents=agents, until=args.until)
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
