"""run-cancel: cancel a workflow run unless it is applying or tearing down (T-OR12, #212).

Cancelling a run in the middle of `terraform apply` or a teardown leaves state locks and
orphaned cloud resources (ADR-0099). Refuses (one `REFUSED: ...` line, exit 1) while any
in-progress step name contains apply, apply-upgrade, apply-rollback, teardown or destroy
(case-insensitive); fails closed when gh errors. Otherwise runs `gh run cancel` and prints
`CANCELLED: <id>`.

Usage: run_cancel.py <run id> [--repo o/r]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess  # nosec B404
import sys
from collections.abc import Callable, Sequence

Runner = Callable[[Sequence[str]], str]
PROTECTED = re.compile(
    r"\b(apply|teardown|destroy)\b", re.IGNORECASE
)  # covers apply-upgrade/-rollback


class CommandError(Exception):
    pass


def run_command(argv: Sequence[str]) -> str:
    """The only place that shells out."""
    proc = subprocess.run(  # noqa: S603  # nosec B603  # fixed argv, no shell
        list(argv), capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        raise CommandError(proc.stderr.strip() or f"{' '.join(argv)} failed")
    return proc.stdout


def protected_step(jobs_json: str, run_id: str) -> str | None:
    """Refusal line for the first in-progress apply/teardown step, else None."""
    for job in json.loads(jobs_json)["jobs"]:
        if job.get("status") == "in_progress" and not job.get("steps"):
            return f"REFUSED: run {run_id} job '{job['name']}' is in progress with no step data"
        for step in job.get("steps", []):
            if step.get("status") == "in_progress" and PROTECTED.search(step["name"]):
                return (
                    f"REFUSED: run {run_id} job '{job['name']}' step '{step['name']}' "
                    "is in progress"
                )
    return None


def main(argv: Sequence[str] | None = None, runner: Runner = run_command) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    ap.add_argument("run_id")
    ap.add_argument("--repo")
    args = ap.parse_args(argv)
    repo = ["--repo", args.repo] if args.repo else []
    try:
        refusal = protected_step(
            runner(["gh", "run", "view", args.run_id, "--json", "jobs", *repo]), args.run_id
        )
    except (CommandError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"REFUSED: cannot decide: {exc}")
        return 1
    if refusal:
        print(refusal)
        return 1
    try:
        runner(["gh", "run", "cancel", args.run_id, *repo])
    except (CommandError, OSError) as exc:
        print(f"REFUSED: cancel failed: {exc}")
        return 1
    print(f"CANCELLED: {args.run_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
