"""Deterministic issue checker: definition of ready and lifecycle gates (T-DD10, docs-diet).

Checks the issue-side fields only; the brief-side DoR stays in
``.claude/skills/orchestrator-mode/brief-common.md`` and the DoD in ``just check-item``.
Pure core (``parse_form``, ``dor_problems``, ``transition_problems``) and a thin ``gh`` edge.

Usage: check_issue.py <issue number> [--transition <state>] [--repo OWNER/NAME] [--reason TEXT]
                      [--move <state>] [--evidence TEXT] [--with-blockers]
       Prints one problem per line, exit 1 if any. Without --transition: the structural DoR
       check (form, taxonomy labels); open blockers count only on the move to Todo
       (--transition/--move ready, or --with-blockers for an issue already in Todo).
       An issue labelled `needs-triage` skips the DoR entirely (T-FB09); so does a `user-report`,
       which is never a work item: its status follows the work it links to (T-MT73,
       feedback_triage.py), so every --move on it is refused.
       Dispatch (--move in-progress) refuses `operator` issues and `ideation` Features.
       A `waiting` issue (T-MT61) needs one `Not before:` or `Waits for:` line and is refused
       on the move to Todo and to In progress until due-dates.yml removes the flag.
       --move <state>: run the transition gate, then set the native issue status and post
       one evidence comment (check output plus --evidence); on problems nothing is edited.
       States: ready (Todo), in-progress, in-review, closed (Done, closes), blocked (Backlog).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess  # nosec B404
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Form label (as GitHub renders the section heading) -> stable field id.
LABELS = {
    "Why": "why",
    "Acceptance criteria": "acceptance_criteria",
    "Scope out": "scope_out",
    "Owned files": "owned_files",
    "System model": "system_model",
    "Docs impact": "docs_impact",
    "Guide impact": "guide_impact",
    "Links": "links",
    "Status": "status_section",
    "Repro": "repro",
    "Expected vs actual": "expected_actual",
}
DOCS_IMPACT = ("none", "requirements", "adr-new", "adr-amend", "reference")
GUIDE_IMPACT = ("none", "tour-update", "new-tour", "new-step")
# `area:` labels of user-facing screens (docs/reference/issue-taxonomy.md, "Guide impact").
UI_AREAS = ("today", "ledger", "plan", "accounts", "settings", "auth", "goals", "feedback")
UI_TEMPLATES = "src/budget_planner/web/templates/"
_GUIDE_BLOCKER = re.compile(r"Blocked by[^\n]*(?:#\d+|T-UG\d+)", re.IGNORECASE)
REQUIRED = {
    "Feature": ("why", "acceptance_criteria", "scope_out", "docs_impact", "status_section"),
    "Task": ("why", "acceptance_criteria", "owned_files", "docs_impact"),
    "Bug": ("repro", "expected_actual", "acceptance_criteria", "docs_impact"),
}
RISK_CLASSES = Path(__file__).resolve().parents[1] / "ci" / "risk_classes.toml"
INFRA_CLASS = "infra-drill-workflows"
TRACKS = ("product", "platform", "devex", "ops")
NEEDS_TRIAGE = "needs-triage"
USER_REPORT = "user-report"
WAITING = "waiting"
# The issue number is the work id (issue-number work-ids ADR): a task title is an imperative with
# no id. A legacy ``T-<plan><n> `` prefix stays valid; a bare or broken ``T-`` prefix does not.
TASK_TITLE = re.compile(r"^(?:T-[A-Z]+\d+[a-z]? \S|(?!T-)\S)")
NO_RESPONSE = "_No response_"
_HEADING = re.compile(r"^###\s+(.+?)\s*$")
_AC_LINE = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+\S", re.MULTILINE)
_WAIT_LINE = re.compile(r"^\s*(?:[-*]\s+)?(Not before|Waits for):\s*(\S.*?)\s*$", re.MULTILINE)
_WAIT_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})$")
_WAIT_RELEASE = re.compile(r"^next release after (v\d+\.\d+\.\d+)$")


@dataclass(frozen=True)
class Wait:
    """What a `waiting` issue waits for (T-MT61): a date, the release after a tag, or an event."""

    kind: str  # "date" | "release" | "event"
    value: str  # ISO date, release tag, or the free event text
    line: str


@dataclass(frozen=True)
class Status:
    """A native issue status. Match by ``id`` (or a unique ``category``), never by name."""

    key: str
    id: int
    name: str  # the value the REST ``status`` parameter takes on write
    category: str


STATUSES = (
    Status("backlog", 2, "Backlog", "backlog"),
    Status("todo", 3, "Todo", "planned"),
    Status("in-progress", 4, "In progress", "started"),
    Status("in-review", 8, "In review", "started"),
    Status("done", 5, "Done", "completed"),
)
# Move state (CLI) -> status key; ``blocked`` has no native status: back to Backlog + reason.
MOVE_TO = {
    "ready": "todo",
    "in-progress": "in-progress",
    "in-review": "in-review",
    "closed": "done",
    "blocked": "backlog",
}
# Legacy ``status:<suffix>`` label (backfill only) -> status key.
LEGACY_PREFIX = "status:"
LEGACY_SUFFIXES = {
    "triage": "backlog",
    "ready": "todo",
    "in-progress": "in-progress",
    "in-review": "in-review",
    "blocked": "backlog",
}


def status_by_key(key: str) -> Status:
    return next(st for st in STATUSES if st.key == key)


def status_key(status: dict[str, Any] | None) -> str:
    """Key of a native ``status`` object ({id, name, category}); id first, then category."""
    if not status:
        return ""
    for st in STATUSES:
        if st.id == status.get("id"):
            return st.key
    same = [st for st in STATUSES if st.category == status.get("category")]
    return same[0].key if len(same) == 1 else ""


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


def infra_globs() -> list[str]:
    """Globs of the infra risk class (``scripts/ci/risk_classes.toml``)."""
    raw = tomllib.loads(RISK_CLASSES.read_text())
    return [str(g) for g in raw[INFRA_CLASS]["globs"]]


def _literal_prefix(pattern: str) -> str:
    """Text before the first wildcard."""
    match = re.search(r"[*?\[]", pattern)
    return pattern[: match.start()] if match else pattern


def owns_infra(owned_files: str) -> bool:
    """True when an owned-files entry overlaps the infra risk class (entry may be a glob)."""
    globs = infra_globs()
    for line in owned_files.splitlines():
        path = re.sub(r"^[-*]\s+", "", line.strip()).strip("`")
        if not path:
            continue
        entry = _literal_prefix(path)
        for glob in globs:
            prefix = _literal_prefix(glob)
            if fnmatch.fnmatch(path, glob) or entry.startswith(prefix) or prefix.startswith(entry):
                return True
    return False


def criteria(text: str) -> list[bool]:
    """One entry per checklist line: True when ticked."""
    return [m.group(1) in "xX" for m in _AC_LINE.finditer(text)]


def parse_wait(body: str) -> Wait | None:
    """The first `Not before:` / `Waits for:` line. A `Not before:` value that is neither a date
    nor `next release after vX.Y.Z` parses as kind ``invalid``."""
    match = _WAIT_LINE.search(body)
    if match is None:
        return None
    key, value = match.groups()
    line = f"{key}: {value}"
    if key == "Waits for":
        return Wait("event", value, line)
    date = _WAIT_DATE.match(value)
    if date:
        return Wait("date", date.group(1), line)
    release = _WAIT_RELEASE.match(value)
    if release:
        return Wait("release", release.group(1), line)
    return Wait("invalid", value, line)


def waiting_dor_problems(fields: dict[str, str]) -> list[str]:
    wait = parse_wait("\n".join(fields.values()))
    if wait is None:
        return ["waiting issue has no `Not before:` or `Waits for:` line"]
    if wait.kind == "invalid":
        return [f"`Not before:` takes YYYY-MM-DD or `next release after vX.Y.Z`: got {wait.value}"]
    return []


def dor_problems(
    kind: str,
    title: str,
    fields: dict[str, str],
    parent: int | None,
    labels: Sequence[str] | None = None,
) -> list[str]:
    """Structural DoR: form completeness and taxonomy. Open blockers are a Todo-gate concern.

    ``labels=None`` skips the taxonomy check (callers that build an issue before it has labels).
    """
    if labels is not None and (NEEDS_TRIAGE in labels or USER_REPORT in labels):
        return []
    problems = [
        f"missing field: {name}" for name in REQUIRED.get(kind, ()) if not _filled(fields.get(name))
    ]
    if kind not in REQUIRED:
        problems.append(f"unknown issue type: {kind or '(none)'}")
    infra = kind == "Task" and owns_infra(fields.get("owned_files") or "")
    if infra and not _filled(fields.get("system_model")):
        problems.append("missing field: system_model")
    ac = fields.get("acceptance_criteria")
    if kind in ("Task", "Feature") and _filled(ac) and not criteria(ac or ""):
        problems.append("acceptance criteria has no checklist line (- [ ] ...)")
    docs = fields.get("docs_impact")
    if _filled(docs) and docs not in DOCS_IMPACT:
        problems.append(f"docs impact must be one of {', '.join(DOCS_IMPACT)}: got {docs}")
    if kind in ("Task", "Feature") and labels is not None:
        problems += guide_impact_problems(fields, labels)
    if kind == "Task":
        if not TASK_TITLE.match(title):
            problems.append(f"task title must be an imperative, no T- prefix needed: {title!r}")
        if parent is None:
            problems.append("task has no parent issue")
    if labels is not None:
        problems += taxonomy_problems(kind, labels)
        if WAITING in labels:
            problems += waiting_dor_problems(fields)
    return problems


def touches_ui(fields: dict[str, str], labels: Sequence[str]) -> bool:
    """A UI `area:` label, or an owned file under the templates directory."""
    if any(lb.removeprefix("area:") in UI_AREAS for lb in labels if lb.startswith("area:")):
        return True
    return UI_TEMPLATES in (fields.get("owned_files") or "")


def guide_impact_problems(fields: dict[str, str], labels: Sequence[str]) -> list[str]:
    """`Guide impact` (ADR-0192 rule 3): required for UI work, one of four values; a new tour or
    step also names its guide task (Blocked by) or the tour in an acceptance criterion."""
    value = fields.get("guide_impact")
    if not _filled(value):
        if touches_ui(fields, labels):
            return ["missing field: guide_impact"]
        return []
    if value not in GUIDE_IMPACT:
        return [f"guide impact must be one of {', '.join(GUIDE_IMPACT)}: got {value}"]
    if value in ("new-tour", "new-step"):
        names_tour = "tour" in (fields.get("acceptance_criteria") or "").lower()
        if not (_GUIDE_BLOCKER.search(fields.get("links") or "") or names_tour):
            return [
                f"guide impact {value} needs a `Blocked by` guide task or an AC naming the tour"
            ]
    return []


def taxonomy_problems(kind: str, labels: Sequence[str]) -> list[str]:
    """Label taxonomy (T-MT03): track on Features, ideation/planned on Features, area on Tasks."""
    problems: list[str] = []
    if kind == "Feature":
        tracks = [x for x in labels if x.startswith("track:")]
        if len(tracks) != 1 or tracks[0].removeprefix("track:") not in TRACKS:
            problems.append(
                f"feature needs exactly one track label ({', '.join(TRACKS)}): got "
                f"{', '.join(tracks) or '(none)'}"
            )
        stage = [x for x in ("ideation", "planned") if x in labels]
        if len(stage) != 1:
            problems.append("feature needs exactly one of the labels ideation or planned")
        if "parked" in labels and "ideation" not in labels:
            problems.append("parked is only valid together with ideation")
    if kind == "Task" and not any(x.startswith("area:") for x in labels):
        problems.append("task needs at least one area label (area:*)")
    return problems


def blocker_problems(open_blockers: Sequence[int]) -> list[str]:
    return [f"blocked by open issue #{n}" for n in open_blockers]


def _to_ready(current: str, fields: dict[str, str], _pr: str) -> list[str]:
    problems = []
    if current != "backlog":
        problems.append("ready needs the Backlog status as the current state")
    problems += _ideation_problems(fields)
    problems += _waiting_problems(fields)
    return problems


def _waiting_problems(fields: dict[str, str]) -> list[str]:
    if WAITING in fields.get("labels", "").split(","):
        return ["waiting issue: not due yet; due-dates.yml removes the flag when it is"]
    return []


def _ideation_problems(fields: dict[str, str]) -> list[str]:
    labels = fields.get("labels", "").split(",")
    if fields.get("issue_type") == "Feature" and "ideation" in labels:
        return ["ideation feature: break it into tasks and switch to planned first"]
    return []


def _to_in_progress(current: str, fields: dict[str, str], _pr: str) -> list[str]:
    problems = []
    if current != "todo":
        problems.append("in-progress needs the Todo status as the current state")
    if not _filled(fields.get("assignees")):
        problems.append("no owner assigned")
    if "operator" in fields.get("labels", "").split(","):
        problems.append("operator issue: the operator does it, never dispatch")
    problems += _ideation_problems(fields)
    problems += _waiting_problems(fields)
    return problems


def _to_in_review(current: str, _f: dict[str, str], pr_state: str) -> list[str]:
    problems = []
    if current != "in-progress":
        problems.append("in-review needs the In progress status as the current state")
    if pr_state not in ("open", "merged"):
        problems.append("no linked pull request (Closes #n)")
    return problems


def _to_closed(_c: str, fields: dict[str, str], pr_state: str) -> list[str]:
    """``pr_state`` merged: a merged PR; trunk: a ``merge(#n)`` commit on the trunk (#807)."""
    problems = []
    if pr_state not in ("merged", "trunk"):
        problems.append("no merged pull request or trunk merge commit")
    if pr_state == "trunk":
        labels = fields.get("labels", "").split(",")
        if fields.get("issue_type") == "Feature" or "operator" in labels:
            problems.append(
                "feature or operator issue: closes with its pull request, not a trunk merge"
            )
    ticks = criteria(fields.get("acceptance_criteria", ""))
    if not ticks:
        problems.append("no acceptance criteria to verify")
    elif not all(ticks):
        problems.append(f"{ticks.count(False)} acceptance criteria not ticked")
    return problems


def _to_blocked(_c: str, fields: dict[str, str], _pr: str) -> list[str]:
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
    current: str,
    target: str,
    fields: dict[str, str],
    pr_state: str,
    dor: Sequence[str] = (),
    *,
    blockers: Sequence[int] = (),
) -> list[str]:
    """Lifecycle gates. ``current``: status key; ``pr_state``: none, open or merged."""
    gate = _GATES.get(target)
    if gate is None:
        return [f"unknown target state: {target}"]
    if USER_REPORT in fields.get("labels", "").split(","):
        return ["user report: its status follows its linked work (just feedback-sync)"]
    problems = gate(current, fields, pr_state)
    if target == "ready":
        problems += [f"DoR: {p}" for p in dor]
        problems += blocker_problems(blockers)
    return problems


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603 (fixed argv from the callers, no shell)


def gh(*args: str) -> str:
    proc = _run(["gh", *args])
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def _api_or_none(path: str) -> object | None:
    try:
        parsed: object = json.loads(gh("api", path))
        return parsed
    except (RuntimeError, ValueError):
        return None  # 404 or no such relation: treat as absent


def _linked_pr_state(number: int, repo: str) -> str:
    # ``gh pr list`` does not expand ``{owner}/{repo}`` (only ``gh api`` does): no --repo
    # means the current checkout's repo (#416).
    flag = ["--repo", repo] if repo else []
    out = gh(
        "pr",
        "list",
        *flag,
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


_MERGE_SUBJECT = re.compile(r"^merge\(#(\d+)\)")
_REVERT_SUBJECT = re.compile(r'^Revert "merge\(#(\d+)\)')


def parse_trunk_merges(log: str) -> dict[int, tuple[str, str]]:
    """Tab-separated ``sha``, ``subject`` lines (newest first) to ``{issue: (sha, subject)}``."""
    found: dict[int, tuple[str, str]] = {}
    reverted: set[int] = set()
    for line in log.splitlines():
        sha, _, subject = line.partition("\t")
        undone = _REVERT_SUBJECT.match(subject)
        if undone:
            reverted.add(int(undone.group(1)))
        match = _MERGE_SUBJECT.match(subject)
        if match and int(match.group(1)) not in reverted:
            found.setdefault(int(match.group(1)), (sha, subject))
    return found


def trunk_merges(trunk: str) -> dict[int, tuple[str, str]]:
    """The item merges on ``trunk`` (git edge)."""
    proc = _run(["git", "log", trunk, "--format=%H%x09%s"])
    if proc.returncode != 0:
        raise RuntimeError(f"git log {trunk}: {proc.stderr.strip()}")
    return parse_trunk_merges(proc.stdout)


def _view(number: int, repo: str) -> dict[str, Any]:
    flag = ["--repo", repo] if repo else []
    out = gh("issue", "view", str(number), *flag, "--json", "title,body,assignees,issueType,labels")
    issue: dict[str, Any] = json.loads(out)
    return issue


def _status_of(number: int, repo: str) -> str:
    """Status key from the REST ``status`` object (``gh issue view`` has no such field)."""
    slug = repo or "{owner}/{repo}"
    status: dict[str, Any] | None = json.loads(gh("api", f"repos/{slug}/issues/{number}"))["status"]
    return status_key(status)


def issue_fields(number: int, repo: str) -> dict[str, str]:
    """Parsed form fields of a live issue (``gh`` edge), for the Definition of Done."""
    return parse_form(_view(number, repo)["body"] or "")


def evidence_comment(state: str, check_output: str, evidence: str) -> str:
    """The one comment a lifecycle move leaves on the issue."""
    name = status_by_key(MOVE_TO[state]).name
    parts = [
        f"Moved to `{name}` ({state}).",
        "",
        "Check output:",
        "```",
        check_output.strip(),
        "```",
    ]
    if evidence.strip():
        parts += ["", "Evidence:", evidence.strip()]
    return "\n".join(parts)


def edit_args(number: int, state: str, repo: str = "") -> list[str]:
    """The gh argv that applies a move: set the native status (Done closes the issue)."""
    return status_args(number, MOVE_TO[state], repo)


def status_args(number: int, key: str, repo: str = "") -> list[str]:
    """The gh argv that sets the native status ``key`` (REST takes the status name)."""
    slug = repo or "{owner}/{repo}"
    name = status_by_key(key).name
    return ["api", "--method", "PATCH", f"repos/{slug}/issues/{number}", "-f", f"status={name}"]


def move(
    number: int, repo: str, state: str, reason: str, evidence: str, *, trunk: str = "HEAD"
) -> list[str]:
    """Gate, then set the status and comment. Returns the problems; nothing is edited when any."""
    problems = run(number, repo, state, reason, trunk=trunk)
    if problems:
        return problems
    flag = ["--repo", repo] if repo else []
    body = evidence_comment(state, f"PASS issue #{number} -> {state}", evidence)
    gh(*edit_args(number, state, repo))
    gh("issue", "comment", str(number), *flag, "--body", body)
    return []


def run(
    number: int,
    repo: str,
    transition: str,
    reason: str,
    with_blockers: bool = False,
    *,
    trunk: str = "HEAD",
) -> list[str]:
    issue = _view(number, repo)
    fields = parse_form(issue["body"] or "")
    fields["assignees"] = ",".join(a["login"] for a in issue["assignees"])
    labels = [lb["name"] for lb in issue.get("labels") or []]
    fields["labels"] = ",".join(labels)
    kind = (issue.get("issueType") or {}).get("name", "")
    fields["issue_type"] = kind
    if reason:
        fields["blocked_reason"] = reason
    slug = repo or "{owner}/{repo}"
    parent_json = _api_or_none(f"repos/{slug}/issues/{number}/parent")
    parent = parent_json.get("number") if isinstance(parent_json, dict) else None
    open_blockers: list[int] = []
    if transition == "ready" or with_blockers:
        blockers = _api_or_none(f"repos/{slug}/issues/{number}/dependencies/blocked_by")
        open_blockers = [
            b["number"]
            for b in (blockers if isinstance(blockers, list) else [])
            if b.get("state") == "open"
        ]
    dor = dor_problems(kind, issue["title"], fields, parent, labels)
    if not transition:
        if NEEDS_TRIAGE in labels or USER_REPORT in labels or not with_blockers:
            return dor
        return dor + blocker_problems(open_blockers) + _ideation_problems(fields)
    pr_state = _linked_pr_state(number, repo) if transition in ("in-review", "closed") else "none"
    if transition == "closed" and pr_state != "merged" and number in trunk_merges(trunk):
        pr_state = "trunk"
    return transition_problems(
        _status_of(number, repo), transition, fields, pr_state, dor, blockers=open_blockers
    )


def _issue_is_open(number: int, repo: str) -> bool:
    flag = ["--repo", repo] if repo else []
    out = gh("issue", "view", str(number), *flag, "--json", "state")
    return str(json.loads(out)["state"]) == "OPEN"


def close_merged(trunk: str, repo: str, dry_run: bool) -> int:
    """Close every open item whose ``merge(#n)`` commit is on ``trunk`` and whose checks pass."""
    skipped = 0
    for number, (sha, subject) in sorted(trunk_merges(trunk).items()):
        if not _issue_is_open(number, repo):
            continue
        evidence = f"Merged into `{trunk}` by `{sha}`: {subject}"
        problems = run(number, repo, "closed", "", trunk=trunk)
        if problems:
            skipped += 1
            print(f"SKIP #{number} {sha[:10]}: {'; '.join(problems)}")
        elif dry_run:
            print(f"WOULD CLOSE #{number} {sha[:10]} {subject}")
        else:
            move(number, repo, "closed", "", evidence, trunk=trunk)
            print(f"CLOSED #{number} {sha[:10]} {subject}")
    return 1 if skipped else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("number", type=int, nargs="?")
    parser.add_argument("--trunk", default="HEAD")
    parser.add_argument("--close-merged", default="", metavar="BRANCH")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--transition", default="")
    parser.add_argument("--repo", default="")
    parser.add_argument("--reason", default="")
    parser.add_argument("--move", default="")
    parser.add_argument("--evidence", default="")
    parser.add_argument("--with-blockers", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.close_merged:
            return close_merged(args.close_merged, args.repo, args.dry_run)
        if args.number is None:
            parser.error("issue number required")
        if args.move:
            problems = move(
                args.number, args.repo, args.move, args.reason, args.evidence, trunk=args.trunk
            )
            args.transition = args.move
        else:
            problems = run(
                args.number,
                args.repo,
                args.transition,
                args.reason,
                args.with_blockers,
                trunk=args.trunk,
            )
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
