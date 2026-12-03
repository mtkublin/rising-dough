"""Deterministic issue checker: definition of ready and lifecycle gates (T-DD10, docs-diet).

Checks the issue-side fields only; the brief-side DoR stays in
``.claude/skills/orchestrator-mode/brief-common.md`` and the DoD in ``just check-item``.
Pure core (``parse_form``, ``dor_problems``, ``transition_problems``) and a thin ``gh`` edge.

Usage: check_issue.py <issue number> [--transition <state>] [--repo OWNER/NAME] [--reason TEXT]
                      [--move <state>] [--evidence TEXT]
       Prints one problem per line, exit 1 if any. Without --transition: the DoR check.
       --move <state>: run the transition gate, then relabel (closed: close) and post one
       evidence comment (check output plus --evidence); on problems nothing is edited.
       States: ready, in-progress, in-review, closed, blocked.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess  # nosec B404
import sys
from collections.abc import Sequence
from typing import Any

# Form label (as GitHub renders the section heading) -> stable field id.
LABELS = {
    "Why": "why",
    "Acceptance criteria": "acceptance_criteria",
    "Scope out": "scope_out",
    "Owned files": "owned_files",
    "Docs impact": "docs_impact",
    "Links": "links",
    "Status": "status_section",
    "Repro": "repro",
    "Expected vs actual": "expected_actual",
}
DOCS_IMPACT = ("none", "requirements", "adr-new", "adr-amend", "reference")
REQUIRED = {
    "Feature": ("why", "acceptance_criteria", "scope_out", "docs_impact", "status_section"),
    "Task": ("why", "acceptance_criteria", "owned_files", "docs_impact"),
    "Bug": ("repro", "expected_actual", "acceptance_criteria", "docs_impact"),
}
TASK_TITLE = re.compile(r"^T-[A-Z]+\d+[a-z]? \S")
NO_RESPONSE = "_No response_"
_HEADING = re.compile(r"^###\s+(.+?)\s*$")
_AC_LINE = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+\S", re.MULTILINE)
STATUS = "status:"
TYPE_LABEL = "type:"


def issue_kind(issue_type: str, labels: Sequence[str]) -> str:
    """Native issue type, else the ``type:<kind>`` label (user-owned repos have no types)."""
    if issue_type:
        return issue_type
    for label in labels:
        if label.startswith(TYPE_LABEL):
            return label.removeprefix(TYPE_LABEL).capitalize()
    return ""


def parse_form(body: str) -> dict[str, str]:
    """Split a rendered issue-form body into ``{field id: text}`` (unknown labels kept)."""
    fields: dict[str, list[str]] = {}
    current: str | None = None
    for line in body.splitlines():
        match = _HEADING.match(line)
        if match:
            current = LABELS.get(match.group(1), match.group(1))
            fields[current] = []
        elif current is not None:
            fields[current].append(line)
    return {key: "\n".join(lines).strip() for key, lines in fields.items()}


def _filled(value: str | None) -> bool:
    return bool(value) and value != NO_RESPONSE


def criteria(text: str) -> list[bool]:
    """One entry per checklist line: True when ticked."""
    return [m.group(1) in "xX" for m in _AC_LINE.finditer(text)]


def dor_problems(
    kind: str,
    title: str,
    fields: dict[str, str],
    parent: int | None,
    open_blockers: Sequence[int],
) -> list[str]:
    problems = [
        f"missing field: {name}" for name in REQUIRED.get(kind, ()) if not _filled(fields.get(name))
    ]
    if kind not in REQUIRED:
        problems.append(f"unknown issue type: {kind or '(none)'}")
    ac = fields.get("acceptance_criteria")
    if kind in ("Task", "Feature") and _filled(ac) and not criteria(ac or ""):
        problems.append("acceptance criteria has no checklist line (- [ ] ...)")
    docs = fields.get("docs_impact")
    if _filled(docs) and docs not in DOCS_IMPACT:
        problems.append(f"docs impact must be one of {', '.join(DOCS_IMPACT)}: got {docs}")
    if kind == "Task":
        if not TASK_TITLE.match(title):
            problems.append(f"task title must match T-<plan><n> <imperative>: {title}")
        if parent is None:
            problems.append("task has no parent issue")
    problems += [f"blocked by open issue #{n}" for n in open_blockers]
    return problems


def _to_ready(labels: Sequence[str], _f: dict[str, str], _pr: str) -> list[str]:
    if f"{STATUS}triage" in labels:
        return []
    return ["ready needs status:triage as the current state"]


def _to_in_progress(labels: Sequence[str], fields: dict[str, str], _pr: str) -> list[str]:
    problems = []
    if f"{STATUS}ready" not in labels:
        problems.append("in-progress needs status:ready as the current state")
    if f"{STATUS}blocked" in labels:
        problems.append("issue is blocked")
    if not _filled(fields.get("assignees")):
        problems.append("no owner assigned")
    return problems


def _to_in_review(labels: Sequence[str], _f: dict[str, str], pr_state: str) -> list[str]:
    problems = []
    if f"{STATUS}in-progress" not in labels:
        problems.append("in-review needs status:in-progress as the current state")
    if pr_state not in ("open", "merged"):
        problems.append("no linked pull request (Closes #n)")
    return problems


def _to_closed(_l: Sequence[str], fields: dict[str, str], pr_state: str) -> list[str]:
    problems = []
    if pr_state != "merged":
        problems.append("no merged pull request")
    ticks = criteria(fields.get("acceptance_criteria", ""))
    if not ticks:
        problems.append("no acceptance criteria to verify")
    elif not all(ticks):
        problems.append(f"{ticks.count(False)} acceptance criteria not ticked")
    return problems


def _to_blocked(_l: Sequence[str], fields: dict[str, str], _pr: str) -> list[str]:
    if _filled(fields.get("blocked_reason")):
        return []
    return ["blocked needs the blocker issue or question"]


_GATES = {
    "ready": _to_ready,
    "in-progress": _to_in_progress,
    "in-review": _to_in_review,
    "closed": _to_closed,
    "blocked": _to_blocked,
}


def transition_problems(
    current_labels: Sequence[str],
    target: str,
    fields: dict[str, str],
    pr_state: str,
    dor: Sequence[str] = (),
) -> list[str]:
    """Gates of the lifecycle table. ``pr_state``: none, open or merged. ``dor``: dor_problems."""
    gate = _GATES.get(target)
    if gate is None:
        return [f"unknown target state: {target}"]
    problems = gate(current_labels, fields, pr_state)
    if target == "ready":
        problems += [f"DoR: {p}" for p in dor]
    return problems


def _gh(*args: str) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607  # nosec B603 B607 (fixed gh argv, no shell)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def _api_or_none(path: str) -> object | None:
    try:
        parsed: object = json.loads(_gh("api", path))
        return parsed
    except (RuntimeError, ValueError):
        return None  # 404 or no such relation: treat as absent


def _linked_pr_state(number: int, repo: str) -> str:
    out = _gh(
        "pr",
        "list",
        "--repo",
        repo,
        "--state",
        "all",
        "--search",
        f"#{number} in:body",
        "--json",
        "state,body",
    )
    closes = re.compile(rf"(?i)\b(?:closes|fixes|resolves)\s+#{number}\b")
    states = {p["state"] for p in json.loads(out) if closes.search(p.get("body") or "")}
    if "MERGED" in states:
        return "merged"
    return "open" if "OPEN" in states else "none"


def _view(number: int, repo: str) -> dict[str, Any]:
    flag = ["--repo", repo] if repo else []
    out = _gh(
        "issue", "view", str(number), *flag, "--json", "title,body,labels,assignees,issueType"
    )
    issue: dict[str, Any] = json.loads(out)
    return issue


def issue_fields(number: int, repo: str) -> dict[str, str]:
    """Parsed form fields of a live issue (``gh`` edge), for the Definition of Done."""
    return parse_form(_view(number, repo)["body"] or "")


def evidence_comment(state: str, check_output: str, evidence: str) -> str:
    """The one comment a lifecycle move leaves on the issue."""
    parts = [
        f"Moved to `{STATUS}{state}`.",
        "",
        "Check output:",
        "```",
        check_output.strip(),
        "```",
    ]
    if evidence.strip():
        parts += ["", "Evidence:", evidence.strip()]
    return "\n".join(parts)


def edit_args(number: int, state: str, labels: Sequence[str]) -> list[list[str]]:
    """The gh argv lists that apply a move (pure; the edge runs them)."""
    if state == "closed":
        return [["issue", "close", str(number)]]
    old = [label for label in labels if label.startswith(STATUS) and label != f"{STATUS}{state}"]
    cmd = ["issue", "edit", str(number), "--add-label", f"{STATUS}{state}"]
    for label in old:
        cmd += ["--remove-label", label]
    return [cmd]


def move(number: int, repo: str, state: str, reason: str, evidence: str) -> list[str]:
    """Gate, then relabel and comment. Returns the problems; nothing is edited when any."""
    problems = run(number, repo, state, reason)
    if problems:
        return problems
    flag = ["--repo", repo] if repo else []
    labels = [label["name"] for label in _view(number, repo)["labels"]]
    body = evidence_comment(state, f"PASS issue #{number} -> {state}", evidence)
    for args in edit_args(number, state, labels):
        _gh(*args, *flag)
    _gh("issue", "comment", str(number), *flag, "--body", body)
    return []


def run(number: int, repo: str, transition: str, reason: str) -> list[str]:
    issue = _view(number, repo)
    labels = [label["name"] for label in issue["labels"]]
    fields = parse_form(issue["body"] or "")
    fields["assignees"] = ",".join(a["login"] for a in issue["assignees"])
    if reason:
        fields["blocked_reason"] = reason
    kind = issue_kind((issue.get("issueType") or {}).get("name", ""), labels)
    slug = repo or "{owner}/{repo}"
    parent_json = _api_or_none(f"repos/{slug}/issues/{number}/parent")
    parent = parent_json.get("number") if isinstance(parent_json, dict) else None
    blockers = _api_or_none(f"repos/{slug}/issues/{number}/dependencies/blocked_by")
    open_blockers = [
        b["number"]
        for b in (blockers if isinstance(blockers, list) else [])
        if b.get("state") == "open"
    ]
    dor = dor_problems(kind, issue["title"], fields, parent, open_blockers)
    if not transition:
        return dor
    pr_state = _linked_pr_state(number, slug) if transition in ("in-review", "closed") else "none"
    return transition_problems(labels, transition, fields, pr_state, dor)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("number", type=int)
    parser.add_argument("--transition", default="")
    parser.add_argument("--repo", default="")
    parser.add_argument("--reason", default="")
    parser.add_argument("--move", default="")
    parser.add_argument("--evidence", default="")
    args = parser.parse_args(argv)
    try:
        if args.move:
            problems = move(args.number, args.repo, args.move, args.reason, args.evidence)
            args.transition = args.move
        else:
            problems = run(args.number, args.repo, args.transition, args.reason)
    except RuntimeError as exc:
        print(f"FAIL gh: {exc}")
        return 1
    for problem in problems:
        print(f"FAIL {problem}")
    if not problems:
        print(f"PASS issue #{args.number}" + (f" -> {args.transition}" if args.transition else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
