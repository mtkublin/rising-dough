"""drill-gate: refuse unsafe drill dispatches (T-OR11, #211, ADR-0099).

Checks, in order, each refusal one output line and exit 1:
  1. no run of any workflow in the `drill` concurrency group is queued or running;
  2. the PR head sha equals the tip of origin/<head branch>;
  3. pr-green (scripts/ci/pr_green.py) is PASS on that head.
All clear: print the exact `gh workflow run` command for the operator. The workflow
is dispatched only with --yes; dispatch needs the operator's go (ADR-0099).
Dispatchable modes: explore and upgrade (the upgrade-drill-dispatch amendment to ADR-0177);
`--force-replace` (upgrade only) forces the VM-replacement path. The retired `gate` mode is refused.

Usage: drill_gate.py <pr> [--repo o/r] [--mode explore|upgrade] [--force-replace]
       [--waivers PATH] [--yes]
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import re
import shlex
import subprocess  # nosec B404
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType


def _load_sibling(name: str) -> ModuleType:
    """scripts/ci is not a package: load a sibling script by path (works from any cwd)."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


try:
    pr_green: ModuleType | None = _load_sibling("pr_green")
except ImportError:  # the agent hook runs this under bare python3 (3.9: no tomllib)
    pr_green = None
WORKFLOWS_DIR = Path(__file__).resolve().parents[2] / ".github" / "workflows"
DISPATCH_WORKFLOW = "drill.yml"
ACTIVE = frozenset({"queued", "in_progress", "waiting", "pending", "requested"})

# Full argv, program included (gh or git): the one injectable runner.
Runner = Callable[[Sequence[str]], str]


class _GhFailedError(RuntimeError):
    """A gh or git call failed (stand-in when pr_green cannot load on bare python3)."""


# one error type: pr_green's discovery tolerates it per source
CommandError: type[Exception] = pr_green.GhError if pr_green is not None else _GhFailedError


def run_command(argv: Sequence[str]) -> str:
    """The only place that shells out."""
    proc = subprocess.run(  # noqa: S603  # nosec B603  # fixed argv, no shell
        list(argv), capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        raise CommandError(proc.stderr.strip() or f"{' '.join(argv)} failed")
    return proc.stdout


def _concurrency_is_drill(value: object) -> bool:
    """Fail closed: any group naming `drill`, or a value we cannot read, counts."""
    group = value.get("group") if isinstance(value, dict) else value
    return not isinstance(group, str) or "drill" in group.lower()


def _need_pr_green() -> ModuleType:
    if pr_green is None:
        raise ImportError("pr_green needs Python 3.11 (tomllib)")
    return pr_green


_GROUP_LINE = re.compile(r"^\s*group:.*drill", re.I | re.M)


def _uses_drill_group(text: str) -> bool:
    try:
        yaml = importlib.import_module("yaml")
    except ImportError:  # bare python3 (the agent hook) has no PyYAML: a group line naming drill
        return bool(_GROUP_LINE.search(text))
    try:
        doc = yaml.safe_load(text)
        values: list[object] = []
        if isinstance(doc, dict):
            values += [doc["concurrency"]] if "concurrency" in doc else []
            jobs = doc.get("jobs")
            if isinstance(jobs, dict):
                values += [
                    j["concurrency"]
                    for j in jobs.values()
                    if isinstance(j, dict) and "concurrency" in j
                ]
    except yaml.YAMLError:
        return True  # unparseable workflow: assume it is in the group
    return any(_concurrency_is_drill(v) for v in values)


def drill_workflows(directory: Path = WORKFLOWS_DIR) -> list[str]:
    """Workflow files whose workflow- or job-level concurrency group names `drill`."""
    return sorted(p.name for p in directory.glob("*.yml") if _uses_drill_group(p.read_text()))


def active_runs(runner: Runner, workflows: Sequence[str]) -> list[str]:
    lines: list[str] = []
    for wf in workflows:
        out = runner(
            ["gh", "run", "list", "--workflow", wf, "--json", "databaseId,status", "--limit", "20"]
        )
        lines += [
            f"REFUSED: drill group busy: {wf} run {run['databaseId']} is {run['status']}"
            for run in json.loads(out)
            if run.get("status") in ACTIVE
        ]
    return lines


def green_verdict(
    runner: Runner, pr: int, sha: str, repo: str | None, waivers: Path | None = None
) -> tuple[int, list[str]]:
    """(exit code, pr_green lines); without --waivers only the verdict line is kept."""
    argv = [
        sha,
        "--pr",
        str(pr),
        *(["--repo", repo] if repo else []),
        *(["--waivers", str(waivers)] if waivers else []),
    ]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = _need_pr_green().main(argv, runner=lambda a: runner(["gh", *a]))
    lines = buf.getvalue().splitlines()
    if not lines:
        return code, ["PR-GREEN: FAIL"]
    return code, lines if waivers else lines[:1]


def dispatch_command(branch: str, mode: str, force_replace: bool = False) -> list[str]:
    cmd = ["gh", "workflow", "run", DISPATCH_WORKFLOW, "--ref", branch, "-f", f"mode={mode}"]
    return [*cmd, "-f", "force_replace=true"] if force_replace else cmd


def preflight(
    runner: Runner,
    pr: int,
    repo: str | None,
    workflows: Sequence[str],
    waivers: Path | None = None,
) -> tuple[str, str | None, list[str]]:
    """(branch, refusal text or None, pr_green detail lines to show on PASS)."""
    busy = active_runs(runner, workflows)
    view = json.loads(runner(["gh", "pr", "view", str(pr), "--json", "headRefOid,headRefName"]))
    head, branch = view["headRefOid"], view["headRefName"]
    if busy:
        return branch, "\n".join(busy), []
    tip = runner(["git", "rev-parse", f"origin/{branch}"]).strip()
    if head != tip:
        return branch, f"REFUSED: PR head {head[:8]} != origin/{branch} tip {tip[:8]}", []
    code, lines = green_verdict(runner, pr, head, repo, waivers)
    if code != 0:
        return branch, "\n".join([f"REFUSED: {lines[0]}", *lines[1:]]), []
    return branch, None, lines[1:]


def main(
    argv: Sequence[str] | None = None,
    runner: Runner = run_command,
    workflows: Sequence[str] | None = None,
) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    ap.add_argument("pr", type=int)
    ap.add_argument("--repo")
    ap.add_argument("--mode", choices=["explore", "gate", "upgrade"], default="explore")
    ap.add_argument("--force-replace", action="store_true", help="upgrade only: force replace")
    ap.add_argument("--waivers", type=Path, help="pr-green waivers TOML (check + reason)")
    ap.add_argument("--yes", action="store_true", help="dispatch (operator go given)")
    args = ap.parse_args(argv)

    refusal_early = (
        f"REFUSED: mode={args.mode} is not dispatchable: the PR drill gate is retired "
        "(ADR-0177); only mode=explore or mode=upgrade"
        if args.mode not in ("explore", "upgrade")
        else "REFUSED: --force-replace is upgrade only"
        if args.force_replace and args.mode != "upgrade"
        else None
    )
    if refusal_early:
        print(refusal_early)
        return 1
    try:
        wfs = workflows if workflows is not None else drill_workflows()
        branch, refusal, notes = preflight(runner, args.pr, args.repo, wfs, args.waivers)
    except (CommandError, OSError, ValueError, KeyError, ImportError) as exc:
        print(f"REFUSED: cannot decide: {exc}")
        return 1
    if refusal:
        print(refusal)
        return 1

    cmd = dispatch_command(branch, args.mode, args.force_replace)
    for note in notes:
        print(note)
    if not args.yes:
        print(shlex.join(cmd))
        return 0
    try:
        runner(cmd)
    except CommandError as exc:
        print(f"REFUSED: dispatch failed: {exc}")
        return 1
    print(f"DISPATCHED: {shlex.join(cmd)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
