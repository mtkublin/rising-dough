"""Run header for an item brief (T-OR17): the DoR gate, then the header lines.

``just orch-brief <issue> [--main B | --run R] [--base SHA] [--model M] [--role ROLE]``. The work
id is the issue number (``#703``, branch ``wi/<main>/703``); a legacy title that starts with a
T-id (``T-MT91 ...``) keeps that id and its branch (issue-number work-ids ADR). Goal,
owned files and acceptance criteria stay in the issue; the agent reads them with
``gh issue view``. Exit 1 (stderr only) when the issue fails the Definition of Ready.
Reuses ``scripts/issues/check_issue.py`` in-process; gh, git and the ledger are injected.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType

SCRIPTS = Path(__file__).resolve().parents[1]
ROLES = (
    "implementer",
    "reviewer",
    "tester",
    "visual-auditor",
    "scribe",
    "explorer",
)  # = agent_guard.ROLES
T_ID = re.compile(r"^(T-[A-Za-z0-9]+)\s+(.*)$")


def plan_name(main: str) -> str:
    """Heavy-lock plan for a work branch: ``orch-<branch>`` (slashes become dashes)."""
    slug = main.replace("/", "-")
    return slug if slug.startswith("orch-") else f"orch-{slug}"


def work_id(issue: int, title: str) -> tuple[str, str]:
    """(id, title without the id): a leading legacy T-id, else ``#<issue>`` and the title."""
    match = T_ID.match(title)
    return (match.group(1), match.group(2)) if match else (f"#{issue}", title)


def branch_segment(task: str) -> str:
    """``703`` for ``#703``, a T-id as is (``scripts/orch/ids.py``)."""
    segment: str = _load("orch_ids", Path(__file__).with_name("ids.py")).branch_segment(task)
    return segment


def header(
    *, role: str, task: str, title: str, issue: int, main: str, base: str, model: str
) -> list[str]:
    plan = plan_name(main)
    return [
        f"Role: {role}. Your agent file has the standing rules; follow it.",
        f"Item {task}: {title}",
        f"Task: {task}. Issue: #{issue} (`gh issue view {issue}`: goal, owned files and "
        "acceptance criteria are the spec).",
        f"MAIN={main}  BASE={base}  LOCK=/tmp/{plan}-heavy.lock "
        f"(heavy: `uv run python scripts/ci/heavy.py run --plan {plan} -- <cmd>`)",
        f"Branch name: wi/{main}/{branch_segment(task)}. Worktree: your isolation worktree.",
        "Autonomous run: never stop for confirmation except the prod-DB rule.",
        f"Model: {model}",
    ]


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


def gh_dor(number: int) -> list[str]:
    """DoR problems of the live issue (``check_issue.run`` with no transition, blockers on)."""
    issue = _issue()
    problems: list[str] = issue.run(number, "", "", "", True)
    return problems


def _issue() -> ModuleType:
    return _load("check_issue", SCRIPTS / "issues" / "check_issue.py")


def gh_title(number: int) -> str:
    out: str = _issue().gh("issue", "view", str(number), "--json", "title")
    title: str = json.loads(out)["title"]
    return title


def gh_rev(ref: str) -> str:
    """Tip sha of the work branch on origin (the draft PR keeps it there)."""
    out: str = _issue().gh("api", f"repos/{{owner}}/{{repo}}/commits/{ref}", "--jq", ".sha")
    return out.strip()


def local_rev(ref: str) -> str:
    ledger = _load("orch_ledger_brief", Path(__file__).with_name("ledger.py"))
    out: str = ledger.git("rev-parse", ref)
    return out.strip()


def tip_sha(
    ref: str,
    remote: Callable[[str], str] = gh_rev,
    local: Callable[[str], str] = local_rev,
) -> str:
    """Remote tip, else the local branch (unpushed in wave 1); RuntimeError if both fail."""
    try:
        return remote(ref)
    except RuntimeError:
        return local(ref)


def ledger_work_branch(run: str) -> str:
    ledger = _load("orch_ledger_brief", Path(__file__).with_name("ledger.py"))
    branch: str = ledger.load(run).work_branch
    return branch


def _stderr(message: str) -> None:
    sys.stderr.write(message + "\n")


def main(
    argv: Sequence[str] | None = None,
    *,
    out: Callable[[str], None] = print,
    err: Callable[[str], None] = _stderr,
    dor: Callable[[int], list[str]] = gh_dor,
    title: Callable[[int], str] = gh_title,
    rev: Callable[[str], str] = tip_sha,
    work_branch: Callable[[str], str] = ledger_work_branch,
) -> int:
    parser = argparse.ArgumentParser(prog="orch brief", description=__doc__.splitlines()[0])
    parser.add_argument("issue", type=int)
    parser.add_argument("--main", default="")
    parser.add_argument("--run", default="")
    parser.add_argument("--base", default="")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--role", default="implementer", choices=ROLES)
    args = parser.parse_args(argv)
    try:
        problems = dor(args.issue)
        if problems:
            err(f"orch brief: issue #{args.issue} fails the DoR")
            for problem in problems:
                err(f"  - {problem}")
            return 1
        run = args.run or os.environ.get("ORCH_RUN", "")
        main_branch = args.main or (work_branch(run) if run else "")
        if not main_branch:
            err("orch brief: no work branch: pass --main or --run (ledger work_branch)")
            return 2
        task, item_title = work_id(args.issue, title(args.issue))
        base = args.base or rev(main_branch)
    except RuntimeError as exc:
        err(f"orch brief: {exc}")
        return 1
    for line in header(
        role=args.role,
        task=task,
        title=item_title,
        issue=args.issue,
        main=main_branch,
        base=base,
        model=args.model,
    ):
        out(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
