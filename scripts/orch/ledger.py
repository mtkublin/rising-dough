"""Orchestrator run ledger (T-OR14, plan orchestrator-remediation).

Run state (items, deferred questions, decisions) lives outside the repo in
``$HOME/.cache/budget-orch/<run>/state.json``; every write is atomic. Stdlib only.
The clock, the ``gh`` runner and the worktree lister are injected for tests.

CLI: ``orch session-start`` (SessionStart hook, stdin payload), ``orch precompact``
(PreCompact hook, stdin payload; summarizer instructions) and
``just orch [--run NAME] item add|move ... | question add | decision add |
charter set <class>... | goal set <text> | phase set items|release|done | status [--line]``.

Item ids (issue-number work-ids ADR): ``item add 703`` (or ``#703``) keys the item ``#703`` and
takes its issue from the id; a legacy ``item add T-MT91 --issue 703`` keys it ``T-MT91``. A run
may hold both forms. ``item move`` takes the key, ``703`` or ``#703``; a number that is no key
finds the one item with that issue (so a T-keyed item moves by its issue number too).

Public helpers for other scripts (agent_guard loads this module): ``run_active(state) -> bool``
(True unless ``phase == done``, so the release phase stays guarded after every item merged) and
``active_run(env_run)``. ``run set --finished`` is an alias of ``phase set done``; the run has no
separate finished flag, and a legacy state file with ``finished: true`` loads as ``phase=done``.

Session scope (T-OA07): a run records the Claude session id that owns it (``run set --session``,
or the first ledger write with ``CLAUDE_CODE_SESSION_ID`` in the environment). ``run_for_session``
returns the live run owned by a session; agent_guard uses it so one orchestrator session is never
judged by another session's run. A legacy run without an owner belongs to nobody: the guard
ignores it (``ORCH_RUN`` still selects it explicitly).
"""

# Interpreter floor: the SessionStart hook runs under bare ``python3`` (3.9 on macOS), so this
# module must import on 3.9: no ``datetime.UTC``, no top-level ``tomllib``, no runtime ``X | Y``.
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

STAGES = ("queued", "in-flight", "review", "merged", "blocked")
PHASES = ("items", "release", "done")
PRECEDENCE_SHORT = (
    "No-stop run: decide, record, file a follow-up; only the prod approval click waits"
)

# ``datetime.UTC`` is 3.11+; the hook's python3 may be 3.9 (see the interpreter floor above).
UTC_TZ = timezone(timedelta(0))
MAX_BLOCK_ITEMS = 20
MAX_BLOCK_LINES = 40
STALE_AFTER = timedelta(hours=12)
RISK_CLASSES = Path(__file__).resolve().parents[1] / "ci" / "risk_classes.toml"
IDS = Path(__file__).with_name("ids.py")
GhRunner = Callable[[str], list[dict[str, Any]]]
WorktreeLister = Callable[[], list[str]]


@dataclass(frozen=True)
class Item:
    id: str
    issue: int
    branch: str | None = None
    sha: str | None = None
    stage: str = "queued"
    agent_id: str | None = None
    verdict: str | None = None
    tier: str | None = None
    merged_at: str | None = None


@dataclass(frozen=True)
class Question:
    text: str
    added_at: str


@dataclass(frozen=True)
class Run:
    items: tuple[Item, ...] = ()
    questions: tuple[Question, ...] = ()
    decisions: tuple[str, ...] = ()
    charter: tuple[str, ...] = field(default=())
    work_branch: str = ""
    goal: str = ""
    phase: str = "items"
    session: str = ""


def state_path(run: str) -> Path:
    return Path.home() / ".cache" / "budget-orch" / run / "state.json"


def load(run: str) -> Run:
    path = state_path(run)
    if not path.exists():
        return Run()
    raw = json.loads(path.read_text())
    return Run(
        items=tuple(Item(**i) for i in raw.get("items", [])),
        questions=tuple(Question(**q) for q in raw.get("questions", [])),
        decisions=tuple(raw.get("decisions", [])),
        charter=tuple(raw.get("charter", [])),
        work_branch=raw.get("work_branch", ""),
        goal=str(raw.get("goal", "")),
        # legacy files carry ``finished``; it maps onto phase=done (one source of truth)
        phase="done" if raw.get("finished") else str(raw.get("phase", "items")),
        session=str(raw.get("session", "")),
    )


def save(run: str, state: Run) -> None:
    """Atomic write: temp file in the same directory, then os.replace."""
    path = state_path(run)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(asdict(state), indent=2, sort_keys=True) + "\n"
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".state-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(payload)
        Path(tmp).replace(path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def gh_runs(sha: str) -> list[dict[str, Any]]:
    cmd = ["gh", "run", "list", "--commit", sha, "--json", "name,status,conclusion"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603 (fixed argv, no shell)
    if proc.returncode != 0:
        return []
    runs: list[dict[str, Any]] = json.loads(proc.stdout or "[]")
    return runs


def git(*args: str) -> str:
    """Stdout of a git command; RuntimeError on a non-zero exit."""
    cmd = ["git", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603 (fixed argv, no shell)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def git_worktrees() -> list[str]:
    try:
        out = git("worktree", "list", "--porcelain")
    except RuntimeError:
        return []
    return [ln.removeprefix("worktree ") for ln in out.splitlines() if ln.startswith("worktree ")]


def run_active(state: Run) -> bool:
    """True while the run is live: every phase except ``done`` (release stays guarded)."""
    return state.phase != "done"


def counts_line(state: Run) -> str:
    def n(stage: str) -> int:
        return sum(1 for i in state.items if i.stage == stage)

    return (
        f"merged={n('merged')} in-flight={n('in-flight')} queued={n('queued')} "
        f"blocked={n('blocked')} questions={len(state.questions)}"
    )


def status_lines(state: Run, gh: GhRunner, worktrees: WorktreeLister) -> list[str]:
    lines = [counts_line(state), f"goal: {state.goal or '-'} phase={state.phase}"]
    for item in state.items:
        if item.sha:
            for r in gh(item.sha):
                lines.append(
                    f"{item.id} {item.sha}: {r.get('name')} {r.get('status')} {r.get('conclusion')}"
                )
    lines.append("worktrees:")
    lines.extend(f"  {w}" for w in worktrees())
    return lines


def _parser() -> argparse.ArgumentParser:
    # --run is accepted before or after the subcommand; SUPPRESS keeps the first value.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--run", default=argparse.SUPPRESS)
    p = argparse.ArgumentParser(prog="orch", parents=[common])
    sub = p.add_subparsers(dest="cmd", required=True)
    item = sub.add_parser("item", parents=[common]).add_subparsers(dest="sub", required=True)
    add = item.add_parser("add", parents=[common])
    add.add_argument("id")
    add.add_argument("--issue", type=int, help="required for a T-id; a #<n> id is issue n")
    add.add_argument("--branch")
    move = item.add_parser("move", parents=[common])
    move.add_argument("id")
    move.add_argument("stage", choices=STAGES)
    for opt in ("sha", "agent", "verdict", "tier"):
        move.add_argument(f"--{opt}")
    for name in ("question", "decision"):
        q = sub.add_parser(name, parents=[common]).add_subparsers(dest="sub", required=True)
        q.add_parser("add", parents=[common]).add_argument("text")
    ch = sub.add_parser("charter", parents=[common]).add_subparsers(dest="sub", required=True)
    ch.add_parser("set", parents=[common]).add_argument("classes", nargs="+")
    rn = sub.add_parser("run", parents=[common]).add_subparsers(dest="sub", required=True)
    rset = rn.add_parser("set", parents=[common])
    rset.add_argument("--work-branch")
    rset.add_argument("--session", help="owning Claude session id")
    rset.add_argument("--finished", action="store_true", help="alias of `phase set done`")
    gl = sub.add_parser("goal", parents=[common]).add_subparsers(dest="sub", required=True)
    gl.add_parser("set", parents=[common]).add_argument("text")
    ph = sub.add_parser("phase", parents=[common]).add_subparsers(dest="sub", required=True)
    ph.add_parser("set", parents=[common]).add_argument("phase", choices=PHASES)
    st = sub.add_parser("status", parents=[common])
    st.add_argument("--line", action="store_true")
    return p


def _ids() -> Any:
    """``ids.py`` (the work-id forms) by path: this module is itself loaded by path."""
    spec = importlib.util.spec_from_file_location("orch_ids", IDS)
    if spec is None or spec.loader is None:
        raise ImportError(str(IDS))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _item_add(state: Run, args: argparse.Namespace) -> Run:
    ids = _ids()
    key = ids.item_key(args.id)
    number = ids.issue_number(key)
    if number is None and args.issue is None:
        raise ValueError(f"item {key}: a T-id needs --issue <n>")
    if number is not None and args.issue is not None and args.issue != number:
        raise ValueError(f"item {key}: --issue {args.issue} differs from the id")
    if any(i.id == key for i in state.items):
        raise ValueError(f"item {key} exists")
    item = Item(id=key, issue=number if number is not None else args.issue, branch=args.branch)
    return replace(state, items=(*state.items, item))


def find_item(state: Run, raw: str) -> Item:
    """The item keyed ``raw`` (``703`` -> ``#703``); else the one item whose issue is ``raw``."""
    ids = _ids()
    key = ids.item_key(raw)
    for item in state.items:
        if item.id == key:
            return item
    number = ids.issue_number(key)
    hits = [i for i in state.items if number is not None and i.issue == number]
    if len(hits) == 1:
        return hits[0]
    raise ValueError(
        f"unknown item {raw}" + (f" (issue #{number}: {len(hits)} items)" if hits else "")
    )


def _item_move(state: Run, args: argparse.Namespace, now: datetime) -> Run:
    target = find_item(state, args.id).id
    opts = {"sha": args.sha, "agent_id": args.agent, "verdict": args.verdict, "tier": args.tier}
    changes: dict[str, Any] = {"stage": args.stage}
    if args.stage == "merged":
        changes["merged_at"] = now.isoformat(timespec="seconds")
    changes.update({k: v for k, v in opts.items() if v is not None})
    items = tuple(replace(i, **changes) if i.id == target else i for i in state.items)
    return replace(state, items=items)


def _run_set(state: Run, args: argparse.Namespace) -> Run:
    """``run set`` (``--finished`` = phase done), ``goal set`` and ``phase set``."""
    if args.cmd == "goal":
        return replace(state, goal=args.text)
    if args.cmd == "phase":
        return replace(state, phase=args.phase)
    branch = args.work_branch if args.work_branch is not None else state.work_branch
    session = args.session if args.session is not None else state.session
    phase = "done" if args.finished else state.phase
    return replace(state, work_branch=branch, phase=phase, session=session)


def _apply(state: Run, args: argparse.Namespace, now: datetime) -> Run:
    if args.cmd == "item":
        return _item_add(state, args) if args.sub == "add" else _item_move(state, args, now)
    if args.cmd == "charter":
        # lazy: the hook runs under bare python3 (3.9 floor), which has no tomllib
        tomllib = importlib.import_module("tomllib")
        known = tomllib.loads(RISK_CLASSES.read_text())
        bad = [c for c in args.classes if c not in known]
        if bad:
            raise ValueError(f"unknown risk class {', '.join(bad)} (known: {', '.join(known)})")
        return replace(state, charter=tuple(dict.fromkeys(args.classes)))
    if args.cmd in ("run", "goal", "phase"):
        return _run_set(state, args)
    if args.cmd == "question":
        q = Question(text=args.text, added_at=now.isoformat(timespec="seconds"))
        return replace(state, questions=(*state.questions, q))
    return replace(state, decisions=(*state.decisions, args.text))


def _root() -> Path:
    return Path.home() / ".cache" / "budget-orch"


def _live_mtime(path: Path) -> float | None:
    """mtime of an unfinished, readable run; None for finished or corrupt state."""
    try:
        return path.stat().st_mtime if run_active(load(path.parent.name)) else None
    except Exception:  # a corrupt run is skipped, not fatal
        return None


def active_run(env_run: str | None, now: datetime | None = None) -> str | None:
    """ORCH_RUN wins; else the most recently updated unfinished run touched in the last 12 h."""
    if env_run:
        return env_run if state_path(env_run).exists() else None
    cutoff = (now or datetime.now(UTC_TZ)).timestamp() - STALE_AFTER.total_seconds()
    best: tuple[float, str] | None = None
    for path in _root().glob("*/state.json"):
        mtime = _live_mtime(path)
        if mtime is not None and mtime >= cutoff and (best is None or mtime > best[0]):
            best = (mtime, path.parent.name)
    return best[1] if best else None


def _owned_mtime(path: Path, session_id: str) -> float | None:
    """mtime of a live run owned by the session; None otherwise or for corrupt state."""
    try:
        state = load(path.parent.name)
        owned = state.session == session_id and run_active(state)
        return path.stat().st_mtime if owned else None
    except Exception:  # a corrupt run is skipped, not fatal
        return None


def run_for_session(session_id: str, now: datetime | None = None) -> str | None:
    """The live run owned by ``session_id`` (most recently updated, last 12 h); None if none."""
    if not session_id:
        return None
    cutoff = (now or datetime.now(UTC_TZ)).timestamp() - STALE_AFTER.total_seconds()
    best: tuple[float, str] | None = None
    for path in _root().glob("*/state.json"):
        mtime = _owned_mtime(path, session_id)
        if mtime is not None and mtime >= cutoff and (best is None or mtime > best[0]):
            best = (mtime, path.parent.name)
    return best[1] if best else None


def _pending(state: Run) -> list[Item]:
    """Reports not yet acted on: in review, or carrying a verdict while not merged."""
    return [i for i in state.items if i.stage != "merged" and (i.stage == "review" or i.verdict)]


def session_block(run: str, state: Run) -> list[str]:
    """Compact re-injection block (at most 40 lines; the next-step line is always kept)."""
    lines = [
        f"ORCH RUN STATE (re-injected after compaction): run={run} "
        f"work_branch={state.work_branch or '-'} charter={','.join(state.charter) or '-'}",
        f"goal: {state.goal or '-'} phase={state.phase}",
        PRECEDENCE_SHORT,
        counts_line(state),
    ]
    pending = _pending(state)
    lines.append(f"reports pending: {len(pending)} ({', '.join(i.id for i in pending) or '-'})")
    open_items = [i for i in state.items if i.stage != "merged"]
    for i in open_items[:MAX_BLOCK_ITEMS]:
        lines.append(
            f"item {i.id} #{i.issue} {i.stage} verdict={i.verdict or '-'} "
            f"branch={i.branch or '-'} agent={i.agent_id or '-'} sha={(i.sha or '-')[:8]}"
        )
    if len(open_items) > MAX_BLOCK_ITEMS:
        lines.append(f"... {len(open_items) - MAX_BLOCK_ITEMS} more items")
    lines.extend(f"question: {q.text}" for q in state.questions[:6])
    lines.extend(f"decision: {d}" for d in state.decisions[-5:])
    nxt = (
        "next: act on pending reports (merge MERGE verdicts, return RETURN findings), then "
        f"dispatch queued items; read the ledger with `just orch status --run {run}`"
    )
    return [*lines[: MAX_BLOCK_LINES - 1], nxt]


def session_start(payload_text: str, out: Callable[[str], None]) -> None:
    """SessionStart hook body: block on compact/resume, silence otherwise or on any error."""
    try:
        payload = json.loads(payload_text or "{}")
        if payload.get("source") not in ("compact", "resume"):
            return
        run = active_run(os.environ.get("ORCH_RUN"))
        if run:
            for ln in session_block(run, load(run)):
                out(ln)
    except Exception:  # a hook must never break session start
        return


def precompact_lines(run: str, state: Run) -> list[str]:
    """Summarizer instructions for the PreCompact hook (kept well under 2,000 chars)."""
    open_items = [i for i in state.items if i.stage != "merged"][:MAX_BLOCK_ITEMS]
    items = "; ".join(
        f"{i.id} #{i.issue} {i.stage} branch={i.branch or '-'} agent={i.agent_id or '-'}"
        for i in open_items
    )
    shas = [f"{i.id}={i.sha[:8]}" for i in state.items if i.sha and i.stage != "merged"]
    decisions = " | ".join(d[:120] for d in state.decisions[-5:])
    return [
        f"Orchestrator run `{run}` is active. In the compaction summary keep VERBATIM:",
        f"- run goal: {state.goal or '-'} (phase {state.phase}, work branch "
        f"{state.work_branch or '-'})",
        f"- charter / pre-approvals: {','.join(state.charter) or '-'}",
        f"- precedence rule: {PRECEDENCE_SHORT}",
        f"- open items with branch and agent ids: {items or '-'}",
        f"- last 5 decisions: {decisions or '-'}",
        f"- CI run ids / shas the ledger knows: {', '.join(shas) or '-'}",
        f"Then re-read the ledger with `just orch status --run {run}`.",
    ]


def precompact(payload_text: str, out: Callable[[str], None]) -> None:
    """PreCompact hook body: instructions for a live run; silent otherwise or on error."""
    try:
        payload = json.loads(payload_text or "{}")
        if not isinstance(payload, dict):
            return
        run = active_run(os.environ.get("ORCH_RUN"))
        if run:
            state = load(run)
            if run_active(state):
                for ln in precompact_lines(run, state):
                    out(ln)
    except Exception:  # a hook must never break compaction
        return


def main(
    argv: list[str] | None = None,
    *,
    out: Callable[[str], None] = print,
    now: datetime | None = None,
    gh: GhRunner = gh_runs,
    worktrees: WorktreeLister = git_worktrees,
    stdin: Callable[[], str] = sys.stdin.read,
) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ["session-start"]:
        session_start(stdin(), out)
        return 0
    if argv[:1] == ["precompact"]:
        precompact(stdin(), out)
        return 0
    args = _parser().parse_args(argv)
    run = getattr(args, "run", None) or os.environ.get("ORCH_RUN")
    if not run:
        sys.stderr.write("orch: pass --run NAME or set ORCH_RUN\n")
        return 2
    state = load(run)
    if args.cmd == "status":
        lines = [counts_line(state)] if args.line else status_lines(state, gh, worktrees)
        for ln in lines:
            out(ln)
        return 0
    stamp = now or datetime.now(UTC_TZ)
    try:
        new = _apply(state, args, stamp)
        env_session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        if not new.session and env_session:
            new = replace(new, session=env_session)
        save(run, new)
    except ValueError as exc:
        sys.stderr.write(f"orch: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
