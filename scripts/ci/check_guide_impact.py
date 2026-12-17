"""PR check: a page-template change carries its guide impact (guide ADR rule 4, T-UG32).

A diff against the base that touches ``src/budget_planner/web/templates/pages/`` must also
touch the tour catalogue (``domain/guide.py`` or ``web/guide_copy.py``), or the PR body or a
commit message carries ``Guide-Impact: none - <reason>`` (an em dash or ``-``). Else
exit 1, naming the templates. Read-only: git diff and git log only, stdlib only.

  check_guide_impact.py --base SHA --head SHA [--body-env PR_BODY]
"""

# ruff: noqa: S603, S607  # fixed git argv, no shell
from __future__ import annotations

import argparse
import os
import re
import subprocess  # nosec B404 - fixed argv, no shell
import sys
from collections.abc import Iterable, Sequence

PAGE_PREFIX = "src/budget_planner/web/templates/pages/"
CATALOGUE = (
    "src/budget_planner/domain/guide.py",
    "src/budget_planner/web/guide_copy.py",
)
TRAILER = re.compile(r"^\s*Guide-Impact:\s*none\s*[-—]\s*\S", re.IGNORECASE | re.MULTILINE)


def page_templates(paths: Iterable[str]) -> list[str]:
    return sorted(p for p in paths if p.startswith(PAGE_PREFIX))


def touches_catalogue(paths: Iterable[str]) -> bool:
    return any(p in CATALOGUE for p in paths)


def has_trailer(*texts: str) -> bool:
    return any(TRAILER.search(t) for t in texts)


def verdict(paths: Sequence[str], texts: Sequence[str]) -> tuple[bool, str]:
    pages = page_templates(paths)
    if not pages:
        return True, "no page template changed"
    if touches_catalogue(paths):
        return True, f"{len(pages)} page template(s) changed with the tour catalogue"
    if has_trailer(*texts):
        return True, f"{len(pages)} page template(s) changed, Guide-Impact: none given"
    listed = "\n".join(f"  {p}" for p in pages)
    return False, (
        "page templates changed without the tour catalogue "
        "(domain/guide.py or web/guide_copy.py) and without a "
        "'Guide-Impact: none - <reason>' trailer in the PR body or a commit:\n" + listed
    )


def _git(*args: str) -> str:
    return subprocess.run(  # nosec B603 - fixed argv
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--body-env", default="PR_BODY")
    args = ap.parse_args(argv)
    try:
        paths = _git("diff", "--name-only", f"{args.base}...{args.head}").splitlines()
        log = _git("log", "--format=%B", f"{args.base}..{args.head}")
    except subprocess.CalledProcessError as exc:
        print(f"FAIL guide-impact: git error: {exc}")
        return 1
    ok, msg = verdict(paths, [os.environ.get(args.body_env, ""), log])
    print(f"{'PASS' if ok else 'FAIL'} guide-impact: {msg}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
