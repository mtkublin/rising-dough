"""PR classifier and aggregate gate verdict for `pr.yml` (ADR-0177 section 3).

Subcommands (stdlib only: the workflow runs it on a bare runner):
  classify --base SHA --head SHA   print `docs-only=` `frontend=` `image=` `python=` `terraform=`
                                   (append them to $GITHUB_OUTPUT). Fails closed: an empty
                                   diff or a git error sets every output except `docs-only`
                                   to true; an unknown path is never docs-only.
                                   Also `e2e-files=`: the changed, still existing
                                   tests/e2e/test_*.py files, space separated, for the
                                   WebKit burn-in job (#826); empty when none.
  gate JSON                        verdict over `toJSON(needs)`: success and skipped pass,
                                   failure and cancelled fail (exit 1).

Outputs:
  docs-only  every changed path is documentation (docs/ except docs/design/, root *.md).
  frontend   templates, static assets, visual or e2e suites, the design handoff, npm files.
  image      Dockerfile, pyproject.toml, uv.lock, src/, migrations/, the entrypoint.
  python     any change that is not docs-only (code, tests, config, workflows).
  terraform  terraform/, the terraform workflows or the terraform-env action (T-CS16);
             true for "everything" (the workflow dir is an everything prefix).
  e2e-files  not a flag: the changed, still existing tests/e2e/test_*.py files, space
             separated, for the WebKit burn-in job (#826); empty when none.
The `ci` job always runs: architecture guards read the docs. Workflow, justfile and this
script count as "everything".
"""

# ruff: noqa: S603, S607  # fixed git argv, no shell
from __future__ import annotations

import argparse
import json
import subprocess  # nosec B404
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

DOCS_PREFIXES = ("docs/",)
DOCS_EXCLUDED_PREFIXES = ("docs/design/",)
ROOT_DOC_SUFFIXES = (".md",)
EVERYTHING_PREFIXES = (
    ".github/",
    "scripts/ci/pr_changes.py",
    "justfile",
    ".pre-commit-config.yaml",
)
FRONTEND_PREFIXES = (
    "src/budget_planner/web/templates/",
    "src/budget_planner/web/static/",
    "tests/visual/",
    "tests/e2e/",
    "docs/design/",
    "scripts/ci/visual_in_container.sh",
    "package.json",
    "package-lock.json",
)
IMAGE_PREFIXES = (
    "Dockerfile",
    "pyproject.toml",
    "uv.lock",
    "src/",
    "migrations/",
    "deploy/docker-entrypoint.sh",
)
TERRAFORM_PREFIXES = (
    "terraform/",
    ".github/workflows/terraform",
    ".github/actions/terraform-env/",
)
FAILING = frozenset({"failure", "cancelled"})


def _is_doc(path: str) -> bool:
    if path.startswith(DOCS_EXCLUDED_PREFIXES):
        return False
    if path.startswith(DOCS_PREFIXES):
        return True
    return "/" not in path and path.endswith(ROOT_DOC_SUFFIXES)


def classify(files: Iterable[str]) -> dict[str, bool]:
    """Output flags for the changed paths; no paths means run everything."""
    paths = [f for f in (p.strip() for p in files) if f]
    if not paths or any(p.startswith(EVERYTHING_PREFIXES) for p in paths):
        return {
            "docs-only": False,
            "frontend": True,
            "image": True,
            "python": True,
            "terraform": True,
        }
    docs_only = all(_is_doc(p) for p in paths)
    return {
        "docs-only": docs_only,
        "frontend": any(p.startswith(FRONTEND_PREFIXES) for p in paths),
        "image": any(p.startswith(IMAGE_PREFIXES) for p in paths),
        "python": not docs_only,
        "terraform": any(p.startswith(TERRAFORM_PREFIXES) for p in paths),
    }


def e2e_test_files(files: Iterable[str]) -> list[str]:
    """Changed e2e test modules that still exist (the burn-in job reruns these, #826)."""
    paths = (p.strip() for p in files)
    return sorted(
        p
        for p in paths
        if p.startswith("tests/e2e/test_") and p.endswith(".py") and Path(p).is_file()
    )


def render(flags: Mapping[str, bool]) -> str:
    return "".join(f"{k}={str(v).lower()}\n" for k, v in flags.items())


def gate_failures(needs: Mapping[str, Mapping[str, object]]) -> list[str]:
    """Jobs whose result fails the gate; skipped (classifier) and success pass."""
    return sorted(name for name, job in needs.items() if job.get("result") in FAILING)


def _changed_files(base: str, head: str) -> list[str]:
    out = subprocess.run(  # nosec B603 - fixed argv
        ["git", "diff", "--name-only", f"{base}...{head}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return out.stdout.splitlines()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("classify")
    c.add_argument("--base", required=True)
    c.add_argument("--head", required=True)
    g = sub.add_parser("gate")
    g.add_argument("needs_json")
    args = parser.parse_args(argv)
    if args.cmd == "classify":
        try:
            files = _changed_files(args.base, args.head)
        except (subprocess.CalledProcessError, OSError):
            files = []  # fail closed
        sys.stdout.write(render(classify(files)))
        sys.stdout.write(f"e2e-files={' '.join(e2e_test_files(files))}\n")
        return 0
    failed = gate_failures(json.loads(args.needs_json))
    if failed:
        sys.stderr.write(f"pr-gate: failed or cancelled: {', '.join(failed)}\n")
        return 1
    sys.stdout.write("pr-gate: every needed job succeeded or was skipped\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
