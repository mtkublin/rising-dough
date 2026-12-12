"""Feedback triage (T-MT73, ADR-0184): link user reports to work items, mirror their status.

A user report (`user-report`, ADR-0182) is never a work item. The Task, Feature or Bug that
does the work names it with one line ``Reports: #n`` (several numbers allowed). The report's
native status then follows that work (``mirror_target``), so the reporter's "Your reports"
row moves from received to planned, in progress and done (or won't do) on its own.

Pure core (``parse_reports``, ``add_reports``, ``mirror_target``, ``mirror_argvs``,
``inbox_row``) and a thin ``gh`` edge. Runbook: docs/reference/runbooks/feedback-triage.md.

Usage: feedback_triage.py inbox [--all]
       feedback_triage.py triage <report> <work>... [--note TEXT]
       feedback_triage.py spawn <report> --type Task|Feature|Bug --title TITLE --body-file F
                                [--label L]... [--parent N] [--note TEXT]
       feedback_triage.py note <report> <text>
       feedback_triage.py decline <report> <reason>
       feedback_triage.py sync [<report>...] [--work N]
       Every command takes --repo OWNER/NAME (default: the current checkout's repo).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any


def _load_check_issue() -> ModuleType:
    path = Path(__file__).resolve().parent / "check_issue.py"
    spec = importlib.util.spec_from_file_location("check_issue", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_issue", module)
    spec.loader.exec_module(module)
    return module


check_issue = _load_check_issue()
USER_REPORT: str = check_issue.USER_REPORT
NEEDS_TRIAGE: str = check_issue.NEEDS_TRIAGE
USER_NOTE = "user-note:"  # the prefix "Your reports" shows (domain/feedback_issue.py)
TRIAGE_MARK = "<!-- feedback-triage -->"
WORK_TYPES = ("Task", "Feature", "Bug")
_REPORTS_LINE = re.compile(r"^(\s*(?:[-*]\s+)?Reports:)(.*)$", re.MULTILINE)
_NUMBER = re.compile(r"#(\d+)\b")
_LINKS_HEADING = re.compile(r"^###[ \t]+Links[ \t]*$", re.MULTILINE)
_STARTED = ("in-progress", "in-review")


@dataclass(frozen=True)
class Work:
    """A linked work item's state: ``open`` or ``closed``, close reason, native status key."""

    number: int
    state: str
    reason: str  # "completed" | "not_planned" | ""
    status: str  # check_issue status key; "" when unknown


@dataclass(frozen=True)
class Target:
    """What the report should become: a native status key, or closed with a reason."""

    status: str = ""
    close: str = ""  # "completed" | "not_planned"


def parse_reports(body: str) -> tuple[int, ...]:
    """Report numbers named on ``Reports:`` lines, in order, without repeats."""
    found = [int(n) for m in _REPORTS_LINE.finditer(body) for n in _NUMBER.findall(m.group(2))]
    return tuple(dict.fromkeys(found))


def add_reports(body: str, report: int) -> str:
    """``body`` with ``report`` on its ``Reports:`` line; unchanged when it is already there.

    The first ``Reports:`` line grows; else the line opens the form's Links section
    (replacing an empty ``_No response_``); else it is appended.
    """
    if report in parse_reports(body):
        return body
    tag = f"#{report}"
    line = _REPORTS_LINE.search(body)
    if line:
        rest = line.group(2).rstrip()
        grown = (
            f"{line.group(1)}{rest}, {tag}" if _NUMBER.search(rest) else f"{line.group(1)} {tag}"
        )
        return body[: line.start()] + grown + body[line.end() :]
    heading = _LINKS_HEADING.search(body)
    if heading:
        head, tail = body[: heading.end()], body[heading.end() :]
        stripped = tail.lstrip("\n")
        if stripped.startswith(check_issue.NO_RESPONSE):
            stripped = stripped[len(check_issue.NO_RESPONSE) :].lstrip("\n")
        sep = "\n\n" if stripped else "\n"
        return f"{head}\n\nReports: {tag}{sep}{stripped}"
    return f"{body.rstrip()}\n\nReports: {tag}\n"


def mirror_target(works: Sequence[Work]) -> Target | None:
    """The report state its linked work implies; None when nothing links it yet.

    All closed: closed completed when any was completed, else not planned. Otherwise the
    open items decide: any In progress or In review gives In progress, else Todo.
    """
    if not works:
        return None
    open_items = [w for w in works if w.state == "open"]
    if not open_items:
        done = any(w.reason != "not_planned" for w in works)
        return Target(close="completed" if done else "not_planned")
    if any(w.status in _STARTED for w in open_items):
        return Target(status="in-progress")
    return Target(status="todo")


def mirror_argvs(report: Work, target: Target | None, repo: str = "") -> list[list[str]]:
    """The ``gh`` argvs that bring ``report`` to ``target``; empty when it is already there."""
    if target is None:
        return []
    flag = ["--repo", repo] if repo else []
    num = str(report.number)
    if target.close:
        if report.state == "closed" and report.reason == target.close:
            return []
        reason = "completed" if target.close == "completed" else "not planned"
        if report.state == "closed":
            return [
                ["issue", "reopen", num, *flag],
                ["issue", "close", num, *flag, "--reason", reason],
            ]
        return [["issue", "close", num, *flag, "--reason", reason]]
    argvs: list[list[str]] = []
    if report.state == "closed":
        argvs.append(["issue", "reopen", num, *flag])
    if report.state == "closed" or report.status != target.status:
        argvs.append(check_issue.status_args(report.number, target.status, repo))
    return argvs


def inbox_row(issue: dict[str, Any], links: Sequence[int]) -> str:
    """One inbox line: number, type, triage state, locations, links, title."""
    labels = [lb["name"] for lb in issue.get("labels") or []]
    kind = (issue.get("type") or {}).get("name") or "-"
    state = "TRIAGE" if NEEDS_TRIAGE in labels else check_issue.status_key(issue.get("status"))
    if issue.get("state") == "closed":
        state = "closed"
    where = ",".join(x.removeprefix("area:") for x in labels if x.startswith("area:")) or "-"
    linked = ",".join(f"#{n}" for n in links) or "-"
    number = f"#{issue['number']}"
    return f"{number:<6} {kind:<8} {state or '-':<12} {where:<22} {linked:<12} {issue['title']}"


def derived_area(report_labels: Sequence[str]) -> str:
    """``area:<view>`` of a report location (``area:ledger.actual`` -> ``area:ledger``)."""
    for name in report_labels:
        if name.startswith("area:"):
            return name.split(".", 1)[0]
    return ""


def to_announce(added: Sequence[int], works: Sequence[int], untriaged: bool) -> list[int]:
    """Work to name in the triage comment: what this run linked, or all of it on first triage.

    ``spawn`` writes the ``Reports:`` line at creation, so nothing is newly added then.
    """
    if added:
        return list(added)
    return list(works) if untriaged else []


def triage_comment(works: Sequence[int]) -> str:
    links = ", ".join(f"#{n}" for n in works)
    return (
        f"{TRIAGE_MARK}\nTriaged: tracked in {links}. The status of this report follows that work."
    )


# --- gh edge -----------------------------------------------------------------------------


def _slug(repo: str) -> str:
    return repo or "{owner}/{repo}"


def _issue(number: int, repo: str) -> dict[str, Any]:
    issue: dict[str, Any] = json.loads(
        check_issue.gh("api", f"repos/{_slug(repo)}/issues/{number}")
    )
    return issue


def _labels(issue: dict[str, Any]) -> list[str]:
    return [lb["name"] for lb in issue.get("labels") or []]


def _work(issue: dict[str, Any]) -> Work:
    return Work(
        number=int(issue["number"]),
        state=str(issue["state"]),
        reason=str(issue.get("state_reason") or ""),
        status=check_issue.status_key(issue.get("status")),
    )


def _linking_issues(repo: str) -> list[dict[str, Any]]:
    """Every issue (any state) whose body has a ``Reports:`` line, reports excluded."""
    flag = ["--repo", repo] if repo else []
    out = check_issue.gh(
        "issue", "list", *flag, "--state", "all", "--limit", "1000",
        "--search", "Reports in:body", "--json", "number,body,labels",
    )  # fmt: skip
    rows: list[dict[str, Any]] = json.loads(out)
    return [r for r in rows if USER_REPORT not in _labels(r) and parse_reports(r.get("body") or "")]


def links_by_report(repo: str) -> dict[int, list[int]]:
    """Report number -> numbers of the work items naming it."""
    links: dict[int, list[int]] = {}
    for row in _linking_issues(repo):
        for report in parse_reports(row.get("body") or ""):
            links.setdefault(report, []).append(int(row["number"]))
    return {k: sorted(v) for k, v in links.items()}


def sync(report_number: int, repo: str, links: Sequence[int] | None = None) -> list[str]:
    """Bring one report to the state its linked work implies. Returns the lines printed."""
    report = _issue(report_number, repo)
    if USER_REPORT not in _labels(report):
        return [f"skip #{report_number}: not a user report"]
    numbers = links if links is not None else links_by_report(repo).get(report_number, [])
    works = [_work(_issue(n, repo)) for n in numbers]
    target = mirror_target(works)
    argvs = mirror_argvs(_work(report), target, repo)
    for argv in argvs:
        check_issue.gh(*argv)
    if target is None:
        return [f"#{report_number}: no linked work, left as is"]
    what = f"closed {target.close}" if target.close else target.status
    verb = "->" if argvs else "already"
    return [f"#{report_number} {verb} {what} (work: {', '.join(f'#{n}' for n in numbers)})"]


def _comment(number: int, repo: str, body: str) -> None:
    flag = ["--repo", repo] if repo else []
    check_issue.gh("issue", "comment", str(number), *flag, "--body", body)


def _remove_triage_label(report: dict[str, Any], repo: str) -> None:
    if NEEDS_TRIAGE in _labels(report):
        flag = ["--repo", repo] if repo else []
        check_issue.gh(
            "issue", "edit", str(report["number"]), *flag, "--remove-label", NEEDS_TRIAGE
        )


def _open_report(number: int, repo: str) -> tuple[dict[str, Any] | None, list[str]]:
    report = _issue(number, repo)
    if USER_REPORT not in _labels(report):
        return None, [f"#{number} is not a user report (label {USER_REPORT})"]
    if report["state"] != "open":
        return None, [f"#{number} is closed; reopen it first"]
    return report, []


def triage(report_number: int, works: Sequence[int], repo: str, note: str) -> list[str]:
    """Link ``works`` to the report, clear ``needs-triage``, note, then sync. All checks first."""
    report, problems = _open_report(report_number, repo)
    items = {n: _issue(n, repo) for n in works}
    for n, item in items.items():
        kind = (item.get("type") or {}).get("name") or ""
        if USER_REPORT in _labels(item):
            problems.append(f"#{n} is a user report, not a work item")
        elif kind not in WORK_TYPES:
            problems.append(
                f"#{n} has type {kind or '(none)'}; work items are {', '.join(WORK_TYPES)}"
            )
        else:
            problems += [f"#{n} DoR: {p}" for p in check_issue.run(n, repo, "", "")]
    if problems or report is None:
        return [f"FAIL {p}" for p in problems]
    added: list[int] = []
    for n, item in items.items():
        body = item.get("body") or ""
        new = add_reports(body, report_number)
        if new != body:
            check_issue.gh(
                "api", "--method", "PATCH", f"repos/{_slug(repo)}/issues/{n}", "-f", f"body={new}"
            )
            added.append(n)
    _remove_triage_label(report, repo)
    announce = to_announce(added, works, NEEDS_TRIAGE in _labels(report))
    if announce:
        _comment(report_number, repo, triage_comment(announce))
    if note.strip():
        _comment(report_number, repo, f"{USER_NOTE} {note.strip()}")
    lines = [f"linked #{n} -> report #{report_number}" for n in added]
    linked = sorted({*links_by_report(repo).get(report_number, []), *works})
    return lines + sync(report_number, repo, linked)


def spawn(
    report_number: int,
    *,
    kind: str,
    title: str,
    body_file: str,
    labels: Sequence[str],
    parent: int | None,
    repo: str,
    note: str,
) -> list[str]:
    """Create a typed work item (labels, parent) from a body file, then triage the report to it."""
    report, problems = _open_report(report_number, repo)
    if kind not in WORK_TYPES:
        problems.append(f"--type must be one of {', '.join(WORK_TYPES)}")
    if problems or report is None:
        return [f"FAIL {p}" for p in problems]
    wanted = list(dict.fromkeys(labels))
    area = derived_area(_labels(report))
    if kind == "Task" and area and not any(x.startswith("area:") for x in wanted):
        wanted.append(area)
    body = add_reports(Path(body_file).read_text(), report_number)
    flag = ["--repo", repo] if repo else []
    label_args = [a for name in wanted for a in ("--label", name)]
    url = check_issue.gh(
        "issue", "create", *flag, "--title", title, "--body", body, *label_args
    ).strip()
    number = int(url.rsplit("/", 1)[-1])
    check_issue.gh("issue", "edit", str(number), *flag, "--type", kind)
    if parent is not None:
        db_id = str(_issue(number, repo)["id"])
        check_issue.gh(
            "api", "--method", "POST", f"repos/{_slug(repo)}/issues/{parent}/sub_issues",
            "-F", f"sub_issue_id={db_id}",
        )  # fmt: skip
    lines = [f"created #{number} {kind} {url}"]
    result = triage(report_number, [number], repo, note)
    if any(x.startswith("FAIL") for x in result):
        result.append(f"fix #{number}, then rerun: just feedback-triage {report_number} {number}")
    return lines + result


def decline(report_number: int, reason: str, repo: str) -> list[str]:
    """Close a report as not planned with a note the reporter sees."""
    report, problems = _open_report(report_number, repo)
    if not reason.strip():
        problems.append("decline needs a reason (shown to the reporter)")
    if problems or report is None:
        return [f"FAIL {p}" for p in problems]
    _comment(report_number, repo, f"{USER_NOTE} {reason.strip()}")
    _remove_triage_label(report, repo)
    flag = ["--repo", repo] if repo else []
    check_issue.gh("issue", "close", str(report_number), *flag, "--reason", "not planned")
    return [f"#{report_number} -> closed not_planned"]


def inbox(repo: str, show_all: bool) -> list[str]:
    state = "all" if show_all else "open"
    path = f"repos/{_slug(repo)}/issues?labels={USER_REPORT}&state={state}&per_page=100"
    issues: list[dict[str, Any]] = json.loads(check_issue.gh("api", "--paginate", path))
    links = links_by_report(repo)
    rows = sorted(issues, key=lambda i: (NEEDS_TRIAGE not in _labels(i), i["number"]))
    head = f"{'report':<6} {'type':<8} {'state':<12} {'where':<22} {'work':<12} title"
    return [head] + [inbox_row(i, links.get(int(i["number"]), [])) for i in rows]


def _sync_all(repo: str, reports: Sequence[int], work: int | None) -> list[str]:
    links = links_by_report(repo)
    if work is not None:
        reports = parse_reports(_issue(work, repo).get("body") or "")
    elif not reports:
        path = f"repos/{_slug(repo)}/issues?labels={USER_REPORT}&state=open&per_page=100"
        open_reports = json.loads(check_issue.gh("api", "--paginate", path))
        reports = [int(i["number"]) for i in open_reports]
    lines: list[str] = []
    for n in reports:
        # The search index lags a fresh edit: the work item that fired the sync always counts.
        linked = sorted({*links.get(n, []), *([work] if work is not None else [])})
        lines += sync(n, repo, linked)
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default="")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_inbox = sub.add_parser("inbox")
    p_inbox.add_argument("--all", action="store_true")
    p_triage = sub.add_parser("triage")
    p_triage.add_argument("report", type=int)
    p_triage.add_argument("work", type=int, nargs="+")
    p_triage.add_argument("--note", default="")
    p_spawn = sub.add_parser("spawn")
    p_spawn.add_argument("report", type=int)
    p_spawn.add_argument("--type", required=True, dest="kind")
    p_spawn.add_argument("--title", required=True)
    p_spawn.add_argument("--body-file", required=True)
    p_spawn.add_argument("--label", action="append", default=[])
    p_spawn.add_argument("--parent", type=int)
    p_spawn.add_argument("--note", default="")
    p_note = sub.add_parser("note")
    p_note.add_argument("report", type=int)
    p_note.add_argument("text")
    p_decline = sub.add_parser("decline")
    p_decline.add_argument("report", type=int)
    p_decline.add_argument("reason")
    p_sync = sub.add_parser("sync")
    p_sync.add_argument("report", type=int, nargs="*")
    p_sync.add_argument("--work", type=int)
    args = parser.parse_args(argv)
    repo: str = args.repo
    try:
        if args.cmd == "inbox":
            lines = inbox(repo, args.all)
        elif args.cmd == "triage":
            lines = triage(args.report, args.work, repo, args.note)
        elif args.cmd == "spawn":
            lines = spawn(
                args.report,
                kind=args.kind,
                title=args.title,
                body_file=args.body_file,
                labels=args.label,
                parent=args.parent,
                repo=repo,
                note=args.note,
            )
        elif args.cmd == "note":
            _comment(args.report, repo, f"{USER_NOTE} {args.text.strip()}")
            lines = [f"#{args.report}: note posted"]
        elif args.cmd == "decline":
            lines = decline(args.report, args.reason, repo)
        else:
            lines = _sync_all(repo, args.report, args.work)
    except RuntimeError as exc:
        print(f"FAIL gh: {exc}")
        return 1
    for line in lines:
        print(line)
    return 1 if any(x.startswith("FAIL") for x in lines) else 0


if __name__ == "__main__":
    sys.exit(main())
