"""Milestone pre-work sweep: find what would stop an unattended feature run (T-MT64).

Mechanical half of the `feature-prework` skill. Per open issue of a milestone it reports
repo paths that neither exist nor are owned by a milestone task, doubled path segments,
phrases that mean an operator step, stop labels, and blocker edges to issues closed as
not planned. Pure core (``sweep``) and a thin ``gh`` edge.

Usage: prework_sweep.py <milestone title> [--repo OWNER/NAME]
       Prints one finding per line (``#<n> <kind>: <detail>``), exit 1 if any.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess  # nosec B404
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STOP_LABELS = ("operator", "needs-design", "waiting")
# Roots issue text cites paths from besides the repo root.
SEARCH_PREFIXES = (
    "",
    "src/budget_planner/",
    "src/budget_planner/web/",
    "src/budget_planner/web/templates/",
    "docs/",
    ".github/workflows/",
)
# Only file paths count; branch and tag names or ``module.attr`` references are not files.
FILE_SUFFIXES = (".py", ".html", ".css", ".js", ".md", ".toml", ".json", ".sql", ".yml", ".sh")
# Phrases in an issue body that hand a step to the operator or to a tool the run lacks.
OPERATOR_PHRASES = (
    r"agreed in the PR",
    r"exported by the operator",
    r"operator (?:runs|approves|accepts|decides|exports|checks)",
    r"operator approval",
    r"operator sign-off",
    r"\bvnu\b",
    r"\bdocker\b",
    r"\bby hand\b",
)
_PATH = re.compile(r"`([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.*{}<>-]+)+)`")
_DOUBLED = re.compile(r"(?:^|/)([^/]+)/\1/")
_BLOCKED_BY = re.compile(r"Blocked by #(\d+)")
_OWNED = re.compile(r"### Owned files\s*\n(.*?)(?:\n### |\Z)", re.DOTALL)
_OWNED_LINE = re.compile(r"^\s*[-*]\s+`([^`]+)`", re.MULTILINE)
_WILDCARD = re.compile(r"[*{}<>]")


@dataclass(frozen=True)
class Issue:
    number: int
    body: str
    labels: tuple[str, ...]


@dataclass(frozen=True)
class Finding:
    number: int
    kind: str
    detail: str

    def line(self) -> str:
        return f"#{self.number} {self.kind}: {self.detail}"


def owned_globs(body: str) -> tuple[str, ...]:
    """The ``Owned files`` entries of one issue body."""
    m = _OWNED.search(body)
    return tuple(_OWNED_LINE.findall(m.group(1))) if m else ()


def _owned_by_any(path: str, globs: Sequence[str]) -> bool:
    """True when an owned glob, or its trailing segments, matches ``path``.

    Issues cite paths relative to a package or to ``src/budget_planner/``
    (``pages/goals/list.html``, ``domain/goals.py``), so the tail of the glob counts.
    """
    for g in globs:
        parts = g.split("/")
        tails = ["/".join(parts[-k:]) for k in range(min(2, len(parts)), len(parts) + 1)]
        if any(fnmatch.fnmatch("/" + path, "*/" + tail) for tail in tails):
            return True
    return False


def _exists_anywhere(path: str, exists: Callable[[str], bool]) -> bool:
    return any(exists(prefix + path) for prefix in SEARCH_PREFIXES)


def issue_findings(
    issue: Issue,
    all_owned: Sequence[str],
    exists: Callable[[str], bool],
    not_planned: frozenset[int],
) -> list[Finding]:
    """Findings for one issue; ``exists`` answers whether a repo-relative path exists."""
    out: list[Finding] = []
    n = issue.number
    out += [Finding(n, "label", label) for label in issue.labels if label in STOP_LABELS]
    for path in dict.fromkeys(_PATH.findall(issue.body)):
        if _DOUBLED.search(path):
            out.append(Finding(n, "doubled-segment", path))
        elif (
            not _WILDCARD.search(path)
            and path.endswith(FILE_SUFFIXES)
            and not _exists_anywhere(path, exists)
            and not _owned_by_any(path, all_owned)
        ):
            out.append(Finding(n, "missing-path", path))
    for phrase in OPERATOR_PHRASES:
        for m in re.finditer(phrase, issue.body, re.IGNORECASE):
            out.append(Finding(n, "operator-step", m.group(0)))
    for ref in dict.fromkeys(_BLOCKED_BY.findall(issue.body)):
        if int(ref) in not_planned:
            out.append(Finding(n, "stale-blocker", f"#{ref} closed as not planned"))
    return out


def sweep(
    issues: Sequence[Issue], exists: Callable[[str], bool], not_planned: frozenset[int]
) -> list[Finding]:
    """Findings for every issue; a path any milestone task owns is a planned new file."""
    all_owned = [g for i in issues for g in owned_globs(i.body)]
    return [f for i in issues for f in issue_findings(i, all_owned, exists, not_planned)]


def gh(*args: str) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607  # nosec B603 B607 (fixed gh argv, no shell)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def _load(milestone: str, repo: str | None) -> tuple[list[Issue], frozenset[int]]:
    extra = ["--repo", repo] if repo else []
    raw = json.loads(
        gh(
            "issue",
            "list",
            "--milestone",
            milestone,
            "--state",
            "open",
            "--limit",
            "300",
            "--json",
            "number,body,labels",
            *extra,
        )
    )
    issues = [
        Issue(int(r["number"]), str(r["body"] or ""), tuple(lb["name"] for lb in r["labels"]))
        for r in raw
    ]
    closed = json.loads(
        gh(
            "issue",
            "list",
            "--state",
            "closed",
            "--limit",
            "1000",
            "--json",
            "number,stateReason",
            *extra,
        )
    )
    not_planned = frozenset(
        int(r["number"]) for r in closed if r.get("stateReason") == "NOT_PLANNED"
    )
    return issues, not_planned


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("milestone")
    parser.add_argument("--repo")
    args = parser.parse_args(argv)
    issues, not_planned = _load(args.milestone, args.repo)
    findings = sweep(issues, lambda p: (ROOT / p).exists(), not_planned)
    for f in sorted(findings, key=lambda f: (f.number, f.kind, f.detail)):
        print(f.line())
    print(f"{len(issues)} open issues, {len(findings)} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
