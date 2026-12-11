"""Create the feedback-snapshots branch and the feedback labels (T-FB08, ADR-0182).

Operator-run, idempotent: a re-run creates only what is missing. ``--dry-run`` is the default and
only prints the plan; ``--apply`` talks to GitHub through ``gh`` (laptop auth). The repository is
PUBLIC, so everything pushed to the branch is world-readable at once.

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

BRANCH = "feedback-snapshots"
RUNBOOK = "docs/reference/runbooks/feedback-snapshot-purge.md"
STATIC_LABELS: tuple[tuple[str, str, str], ...] = (
    ("user-report", "5319e7", "Filed from the in-app feedback dialog"),
    ("needs-triage", "fbca04", "User report waiting for the operator to triage"),
)
AREA_COLOR = "c5def5"

README = f"""# feedback-snapshots

This branch holds page snapshots attached to user feedback reports.

**Everything on this branch is public.** The repository is public, so every file here is
readable by anyone the moment it is pushed. Deleting this branch is not a purge: objects already
fetched, forked or cached by GitHub stay reachable.

To remove a snapshot for real, follow the purge runbook:
[{RUNBOOK}](../../blob/main/{RUNBOOK}).

No workflow runs on this branch.
"""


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
    lines = [
        f"branch {BRANCH}: create orphan branch with README.md if missing",
        f"  README.md links {RUNBOOK} and states that everything on the branch is public",
    ]
    lines += [f"label {x.name}: create if missing (#{x.color})" for x in plan_labels(keys)]
    return lines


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


def _api(gh: Gh, path: str, payload: dict[str, object]) -> str:
    out = json.loads(
        gh(["api", f"repos/{{owner}}/{{repo}}/{path}", "--input", "-"], json.dumps(payload))
    )
    return str(out["sha"])


def apply_plan(keys: Sequence[str], gh: Gh = run_gh) -> list[str]:
    """Create the missing branch and labels; return what was created."""
    created: list[str] = []
    refs = json.loads(
        gh(["api", f"repos/{{owner}}/{{repo}}/git/matching-refs/heads/{BRANCH}"], None) or "[]"
    )
    if not any(r["ref"] == f"refs/heads/{BRANCH}" for r in refs):
        blob = _api(gh, "git/blobs", {"content": README, "encoding": "utf-8"})
        entry = {"path": "README.md", "mode": "100644", "type": "blob", "sha": blob}
        tree = _api(gh, "git/trees", {"tree": [entry]})
        commit = _api(
            gh,
            "git/commits",
            {"message": "chore: feedback-snapshots README", "tree": tree, "parents": []},
        )
        _api(gh, "git/refs", {"ref": f"refs/heads/{BRANCH}", "sha": commit})
        created.append(f"branch {BRANCH}")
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
