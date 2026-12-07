"""Decide how a failed main or nightly CI run is reported (T-CS10, ADR-0177 section 3).

One open issue labelled `area:ci` carries every failure of the shifted-clock matrix and the
main push run. A failure comments on it when it exists, else opens it. The operator triages.

`plan` is pure; `main` is the thin `gh` edge used by `.github/workflows/main-ci.yml`.
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass

TITLE = "Shifted-clock or main CI failing"
LABEL = "area:ci"


@dataclass(frozen=True)
class Action:
    kind: str  # "create" | "comment"
    number: int | None
    body: str


def render_body(*, event: str, ref: str, sha: str, run_url: str) -> str:
    trigger = "nightly schedule" if event == "schedule" else f"{event} on {ref}"
    return (
        f"CI failed ({trigger}) at `{sha[:10]}`.\n\n"
        f"Run: {run_url}\n\n"
        "Look at the `pytest (shifted clock)` jobs first: a date-dependent test fails when "
        "the clock moves. Operator triages (ADR-0177); a release is blocked by the same "
        "failure. Auto-opened by `main-ci.yml`."
    )


def plan(open_issues: list[dict[str, object]], *, body: str, title: str = TITLE) -> Action:
    """Comment on the open issue with the exact title (lowest number first), else create."""
    numbers = sorted(int(str(i["number"])) for i in open_issues if i.get("title") == title)
    if numbers:
        return Action("comment", numbers[0], body)
    return Action("create", None, body)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default=TITLE)
    ap.add_argument("--body", help="verbatim body; replaces the event/ref/sha/run-url body")
    ap.add_argument("--event")
    ap.add_argument("--ref")
    ap.add_argument("--sha")
    ap.add_argument("--run-url")
    args = ap.parse_args(argv)
    if args.body is None and not (args.event and args.ref and args.sha and args.run_url):
        ap.error("--body, or all of --event --ref --sha --run-url, is required")
    body = args.body or render_body(
        event=args.event, ref=args.ref, sha=args.sha, run_url=args.run_url
    )
    listed = subprocess.run(  # noqa: S603 - fixed argv, no shell
        [  # noqa: S607 - gh from PATH on the runner
            "gh",
            "issue",
            "list",
            "--label",
            LABEL,
            "--state",
            "open",
            "--search",
            f'"{args.title}" in:title',
            "--json",
            "number,title",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    action = plan(json.loads(listed), body=body, title=args.title)
    if action.kind == "comment":
        cmd = ["gh", "issue", "comment", str(action.number), "--body", action.body]
    else:
        cmd = [
            "gh",
            "issue",
            "create",
            "--title",
            args.title,
            "--label",
            LABEL,
            "--body",
            action.body,
        ]
    subprocess.run(cmd, check=True)  # noqa: S603 - fixed argv, gh from PATH
    return 0


if __name__ == "__main__":
    sys.exit(main())
