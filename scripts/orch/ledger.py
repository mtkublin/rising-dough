"""Orchestrator run ledger (T-OR14, plan orchestrator-remediation).

Run state (items, deferred questions, decisions) lives outside the repo in
``$HOME/.cache/budget-orch/<run>/state.json``; every write is atomic. Stdlib only.
The clock, the ``gh`` runner and the worktree lister are injected for tests.

CLI: ``just orch [--run NAME] item add|move ... | question add | decision add |
charter set <class>... | status [--line]``.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

STAGES = ("queued", "in-flight", "review", "merged", "blocked")

RISK_CLASSES = Path(__file__).resolve().parents[1] / "ci" / "risk_classes.toml"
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


def git_worktrees() -> list[str]:
    cmd = ["git", "worktree", "list", "--porcelain"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603 (fixed argv, no shell)
    return [
        ln.removeprefix("worktree ")
        for ln in proc.stdout.splitlines()
        if ln.startswith("worktree ")
    ]


def counts_line(state: Run) -> str:
    def n(stage: str) -> int:
        return sum(1 for i in state.items if i.stage == stage)

    return (
        f"merged={n('merged')} in-flight={n('in-flight')} queued={n('queued')} "
        f"blocked={n('blocked')} questions={len(state.questions)}"
    )


def status_lines(state: Run, gh: GhRunner, worktrees: WorktreeLister) -> list[str]:
    lines = [counts_line(state)]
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
    add.add_argument("--issue", type=int, required=True)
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
    st = sub.add_parser("status", parents=[common])
    st.add_argument("--line", action="store_true")
    return p


def _item_add(state: Run, args: argparse.Namespace) -> Run:
    if any(i.id == args.id for i in state.items):
        raise ValueError(f"item {args.id} exists")
    item = Item(id=args.id, issue=args.issue, branch=args.branch)
    return replace(state, items=(*state.items, item))


def _item_move(state: Run, args: argparse.Namespace) -> Run:
    if all(i.id != args.id for i in state.items):
        raise ValueError(f"unknown item {args.id}")
    opts = {"sha": args.sha, "agent_id": args.agent, "verdict": args.verdict, "tier": args.tier}
    changes: dict[str, Any] = {"stage": args.stage}
    changes.update({k: v for k, v in opts.items() if v is not None})
    items = tuple(replace(i, **changes) if i.id == args.id else i for i in state.items)
    return replace(state, items=items)


def _apply(state: Run, args: argparse.Namespace, now: datetime) -> Run:
    if args.cmd == "item":
        return _item_add(state, args) if args.sub == "add" else _item_move(state, args)
    if args.cmd == "charter":
        known = tomllib.loads(RISK_CLASSES.read_text())
        bad = [c for c in args.classes if c not in known]
        if bad:
            raise ValueError(f"unknown risk class {', '.join(bad)} (known: {', '.join(known)})")
        return replace(state, charter=tuple(dict.fromkeys(args.classes)))
    if args.cmd == "question":
        q = Question(text=args.text, added_at=now.isoformat(timespec="seconds"))
        return replace(state, questions=(*state.questions, q))
    return replace(state, decisions=(*state.decisions, args.text))


def main(
    argv: list[str] | None = None,
    *,
    out: Callable[[str], None] = print,
    now: datetime | None = None,
    gh: GhRunner = gh_runs,
    worktrees: WorktreeLister = git_worktrees,
) -> int:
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
    stamp = now or datetime.now(UTC)
    try:
        save(run, _apply(state, args, stamp))
    except ValueError as exc:
        sys.stderr.write(f"orch: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
