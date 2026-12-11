"""Create the feedback labels (T-FB08, ADR-0182; the branch step was removed by T-FB33).

Operator-run, idempotent: a re-run creates only what is missing. ``--dry-run`` is the default and
only prints the plan; ``--apply`` talks to GitHub through ``gh`` (laptop auth). Page snapshots are
issue comments, so there is no branch to create.

The area labels come from the registered feedback locations: ``budget_planner.domain.feedback``
owns the keys (``LOCATION_KEYS``), imported at run time so this script has no import-time
dependency on it.

Usage: bootstrap.py [--dry-run | --apply]
"""

from __future__ import annotations

import argparse
import importlib
import json
import subprocess  # nosec B404 - gh CLI, fixed argument lists, no shell
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass

STATIC_LABELS: tuple[tuple[str, str, str], ...] = (
    ("user-report", "5319e7", "Filed from the in-app feedback dialog"),
    ("needs-triage", "fbca04", "User report waiting for the operator to triage"),
)
AREA_COLOR = "c5def5"


@dataclass(frozen=True)
class Label:
    name: str
    color: str
    description: str


def location_keys() -> tuple[str, ...]:
    """The registered feedback location keys (owner: ``budget_planner.domain.feedback``)."""
    module = importlib.import_module("budget_planner.domain.feedback")
    return tuple(module.LOCATION_KEYS)


def plan_labels(keys: Sequence[str]) -> list[Label]:
    labels = [Label(n, c, d) for n, c, d in STATIC_LABELS]
    labels += [Label(f"area:{k}", AREA_COLOR, f"Feedback location {k}") for k in keys]
    return labels


def plan_lines(keys: Sequence[str]) -> list[str]:
    return [f"label {x.name}: create if missing (#{x.color})" for x in plan_labels(keys)]


Gh = Callable[[Sequence[str], str | None], str]


def run_gh(args: Sequence[str], stdin: str | None = None) -> str:
    done = subprocess.run(  # noqa: S603  # nosec B603 B607 (fixed gh argv, no shell)
        ["gh", *args],  # noqa: S607  # gh from PATH, operator laptop
        check=True,
        capture_output=True,
        text=True,
        input=stdin,
    )
    return done.stdout


def apply_plan(keys: Sequence[str], gh: Gh = run_gh) -> list[str]:
    """Create the missing labels; return what was created."""
    created: list[str] = []
    listed = json.loads(gh(["label", "list", "--limit", "500", "--json", "name"], None))
    existing = {x["name"] for x in listed}
    for label in plan_labels(keys):
        if label.name not in existing:
            gh(
                [
                    "label",
                    "create",
                    label.name,
                    "--color",
                    label.color,
                    "--description",
                    label.description,
                ],
                None,
            )
            created.append(f"label {label.name}")
    return created


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print the plan (default)")
    mode.add_argument("--apply", action="store_true", help="create the missing objects")
    args = parser.parse_args(argv)
    keys = location_keys()
    print("\n".join(plan_lines(keys)))
    if not args.apply:
        print("dry run: nothing created (use --apply, operator only)")
        return 0
    created = apply_plan(keys)
    for item in created:
        print(f"created {item}")
    if not created:
        print("nothing to create: already in place")
    return 0


if __name__ == "__main__":
    sys.exit(main())
