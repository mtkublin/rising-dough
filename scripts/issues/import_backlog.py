"""Backlog-to-issues import, dry-run only (T-DD05, docs-diet D1, D4).

Reads open ``### T-xx`` rows of the plan ``tasks.md`` files and plans one parent Feature
issue per plan (label ``plan:<name>``) plus one Task issue per open row (``T-xx <title>``),
bodies rendered in the issue-form layout (``### <Label>``) so ``check_issue.dor_problems``
accepts them when the source row is detailed enough. ``→ T-xx`` becomes "blocked by".
Status label: ``status:ready`` when the body passes the DoR and no dependency is open,
else ``status:triage``.

Pure core (``parse_tasks``, ``issue_plan``, ``render_preview``) and a thin edge (``main``):
only ``--dry-run`` exists. It reads ``docs/plans`` and, read-only, the draft PR plan files
through ``gh api`` GET; it never creates, edits or labels anything on GitHub.
``--apply`` is the operator-gated live import and is not implemented here.

Usage: import_backlog.py [--dry-run] [--preview PATH] [--no-prs]
       import_backlog.py --apply   (exit 2: operator-gated)
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import re
import subprocess  # nosec B404
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]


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
REPO = "mtkublin/rising-dough"
PREVIEW = "docs/plans/docs-diet/issue-import-preview.md"
_ID = r"T-[A-Z]+\d+[a-z]?"
_SUB_RANGE = re.compile(r"(T-[A-Z]+\d+)[a-z]\.\.[a-z]\b")
_HEADING = re.compile(rf"^###\s+(?P<mark>[✅◻]\s+)?(?P<id>{_ID}(?:\.\.[a-z])?)\s+(?P<rest>.+?)\s*$")
_TAG = re.compile(r"^\[[A-Za-z-]+\]\s*")
_RANGE = re.compile(r"(T-[A-Z]+)(\d+)\.\.(?:T-[A-Z]+)?(\d+)")
_SECTION = re.compile(r"^- \*\*(?P<name>[^*]+?)\*\*:?\s*(?P<text>.*)$")
_PATH = re.compile(r"`([^`\s]+)`")
_FIELD_ORDER = {
    "Feature": (
        "why",
        "acceptance_criteria",
        "scope_out",
        "docs_impact",
        "links",
        "status_section",
    ),
    "Task": ("why", "acceptance_criteria", "owned_files", "docs_impact", "links"),
}
_LABEL_OF = {field: label for label, field in check_issue.LABELS.items()}


@dataclass(frozen=True)
class TaskSpec:
    """One ``### T-xx`` row of a tasks.md, mapped to form fields."""

    id: str
    title: str
    plan: str
    done: bool
    deps: tuple[str, ...]
    fields: dict[str, str]
    external: str = ""


@dataclass(frozen=True)
class IssueSpec:
    """One issue to create: a Feature (plan) or a Task (sub-issue of its plan's Feature)."""

    kind: str
    title: str
    plan: str
    task_id: str
    labels: tuple[str, ...]
    body: str
    blocked_by: tuple[str, ...]
    problems: tuple[str, ...]

    @property
    def dor_ok(self) -> bool:
        return not self.problems


def expand_deps(text: str) -> tuple[str, ...]:
    """Task ids named in ``text``, ranges ``T-GS06..T-GS08`` expanded, order kept, no dupes."""
    ids: list[str] = []
    text = _SUB_RANGE.sub(r"\1", text)
    for match in _RANGE.finditer(text):
        prefix, lo, hi = match.group(1), int(match.group(2)), int(match.group(3))
        width = len(match.group(2))
        ids += [f"{prefix}{n:0{width}d}" for n in range(lo, hi + 1)]
    ids += re.findall(_ID, text)
    return tuple(dict.fromkeys(ids))


def _clean_title(rest: str) -> tuple[str, tuple[str, ...], str]:
    """Title, task-id dependencies and the non-task remainder of the ``→`` tail."""
    head, sep, tail = rest.rpartition(" → ")
    if not sep:
        return _TAG.sub("", rest).strip(), (), ""
    deps = expand_deps(tail)
    leftover = re.sub(rf"{_ID}(?:\.\.[a-z])?|ADR-\d{{4}}|\.\.|[,;\s]|\band\b", "", tail)
    return _TAG.sub("", head).strip(), deps, tail.strip() if leftover else ""


def _sections(lines: Sequence[str]) -> tuple[list[str], dict[str, list[str]]]:
    """Prose lines and ``{section name: lines}`` of a row body (top-level ``- **Name**:``)."""
    prose: list[str] = []
    named: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in lines:
        match = _SECTION.match(line)
        if match:
            current = named.setdefault(match.group("name").strip().lower(), [])
            if match.group("text"):
                current.append(f"- {match.group('text')}")
        elif current is not None and line.strip() and line.startswith((" ", "\t")):
            current.append(line)
        elif line.strip():
            current = None
            prose.append(line.strip())
    return prose, named


def _bullets(lines: Sequence[str]) -> list[str]:
    out = []
    for line in lines:
        text = re.sub(r"^\s*[-*]\s+", "", line).strip()
        if text:
            out.append(text)
    return out


def _owned(lines: Sequence[str]) -> str:
    text = "\n".join(lines)
    paths = [p for p in _PATH.findall(text) if "/" in p or re.search(r"\.\w{1,6}$", p)]
    unique = list(dict.fromkeys(paths))
    if unique:
        return "\n".join(f"- `{p}`" for p in unique)
    return "\n".join(f"- {b}" for b in _bullets(lines))


def guess_docs_impact(text: str) -> str:
    """``none`` unless the row cites an ADR or requirements change."""
    if re.search(
        r"(?i)\badr amendment\b|\bamend(?:s|ed|ment)?\b[^.\n]{0,40}\bADR|\bADR[^.\n]{0,40}\bamend",
        text,
    ):
        return "adr-amend"
    if re.search(r"(?i)\bnew ADR\b|\bwrite (?:a )?(?:short )?(?:retrospective )?ADR\b|^ADR:", text):
        return "adr-new"
    if re.search(
        r"(?i)requirements(?:\.md)?\s*(?:§|section|\bupdate)|update\w*\s+`?docs/requirements", text
    ):
        return "requirements"
    return "none"


def _row_fields(
    title: str, body: list[str], deps: Sequence[str], external: str = "", heading: str = ""
) -> dict[str, str]:
    prose, named = _sections(body)
    ac: list[str] = []
    owned: list[str] = []
    why: list[str] = list(prose)
    links: list[str] = []
    for name, lines in named.items():
        if name.startswith("acceptance"):
            ac += _bullets(lines)
        elif name in ("deliverables", "deliverable", "files", "file"):
            owned += lines
        elif name in ("references", "reference"):
            links += _bullets(lines)
        else:
            why.append(f"{name.capitalize()}: " + "; ".join(_bullets(lines)))
    everything = "\n".join([title, heading, *body])
    adrs = list(dict.fromkeys(re.findall(r"ADR-\d{4}", everything)))
    links += [f"Blocked by {d}" for d in deps]
    if external:
        links.append(f"Depends on: {external}")
    links += [a for a in adrs if not any(a in link for link in links)]
    return {
        "why": "\n".join(why),
        "acceptance_criteria": "\n".join(f"- [ ] {a}" for a in ac),
        "owned_files": _owned(owned) if owned else "",
        "docs_impact": guess_docs_impact(everything),
        "links": "\n".join(dict.fromkeys(links)),
    }


def parse_tasks(md: str, plan: str) -> list[TaskSpec]:
    """Every ``### T-xx`` row of one tasks.md; ``done`` is True for the ``✅`` mark."""
    specs: list[TaskSpec] = []
    current: tuple[re.Match[str], list[str]] | None = None
    blocks: list[tuple[re.Match[str], list[str]]] = []
    for line in md.splitlines():
        match = _HEADING.match(line)
        if match:
            current = (match, [])
            blocks.append(current)
        elif current is not None and (line.startswith("#") or line.strip() == "---"):
            current = None
        elif current is not None:
            current[1].append(line)
    for match, body in blocks:
        title, deps, external = _clean_title(match.group("rest"))
        row_id = _SUB_RANGE.sub(r"\1", match.group("id"))
        if row_id != match.group("id"):
            title = f"{title} ({match.group('id')[len(row_id) :]})"
        mark = (match.group("mark") or "").strip()
        specs.append(
            TaskSpec(
                id=row_id,
                title=title,
                plan=plan,
                done=mark == "✅",
                deps=deps,
                fields=_row_fields(title, body, deps, external, match.group("rest")),
                external=external,
            )
        )
    return specs


def unmapped_headings(md: str) -> list[str]:
    """Open-looking ``### ◻`` headings the row pattern does not match."""
    return [
        line.strip()
        for line in md.splitlines()
        if line.startswith("### ◻") and not _HEADING.match(line)
    ]


def render_body(kind: str, fields: dict[str, str]) -> str:
    """The issue-form body: ``### <Label>`` then the value, ``_No response_`` when empty."""
    parts = []
    for name in _FIELD_ORDER[kind]:
        value = fields.get(name, "").strip() or check_issue.NO_RESPONSE
        parts.append(f"### {_LABEL_OF[name]}\n\n{value}\n")
    return "\n".join(parts)


def _feature(plan: str, title: str, tasks: Sequence[TaskSpec]) -> IssueSpec:
    fields = {
        "why": f"Plan `{plan}`, imported from its tasks.md ({len(tasks)} open tasks).",
        "acceptance_criteria": "- [ ] every task sub-issue is closed",
        "scope_out": "Anything not listed as a task sub-issue.",
        "docs_impact": "none",
        "links": "",
        "status_section": f"Imported {len(tasks)} open tasks; none started.",
    }
    problems = tuple(str(p) for p in check_issue.dor_problems("Feature", title, fields, None, ()))
    problems += ("generated stub: the operator writes the outcome-level criteria",)
    status = "status:triage"
    return IssueSpec(
        "Feature",
        title,
        plan,
        "",
        (f"plan:{plan}", status),
        render_body("Feature", fields),
        (),
        problems,
    )


def issue_plan(specs: Sequence[TaskSpec], titles: dict[str, str] | None = None) -> list[IssueSpec]:
    """Feature per plan (first-seen order) then its open Task issues; done rows are skipped.

    ``blocked_by`` keeps only dependencies that are open rows of the import set; the
    parent relation is a placeholder for the DoR check (the live import sets it).
    """
    titles = titles or {}
    open_specs = [s for s in specs if not s.done]
    open_ids = {s.id for s in open_specs}
    plans = list(dict.fromkeys(s.plan for s in open_specs))
    issues: list[IssueSpec] = []
    for plan in plans:
        tasks = [s for s in open_specs if s.plan == plan]
        issues.append(_feature(plan, titles.get(plan, f"Plan {plan}"), tasks))
        for task in tasks:
            title = f"{task.id} {task.title}"
            blockers = tuple(d for d in task.deps if d in open_ids and d != task.id)
            problems = [str(p) for p in check_issue.dor_problems("Task", title, task.fields, 1, ())]
            problems += [f"blocked by open {d}" for d in blockers]
            if task.external:
                problems.append(f"external dependency: {task.external}")
            ready = not problems
            labels = (f"plan:{plan}", "status:ready" if ready else "status:triage")
            issues.append(
                IssueSpec(
                    "Task",
                    title,
                    plan,
                    task.id,
                    labels,
                    render_body("Task", task.fields),
                    blockers,
                    tuple(problems),
                )
            )
    return issues


def render_preview(
    issues: Sequence[IssueSpec], unmapped: Sequence[str], sources: dict[str, str]
) -> str:
    """The operator preview: per plan a table, counts, and rows the parser could not map."""
    out = [
        "# Issue import preview (T-DD05)",
        "",
        "Generated by `scripts/issues/import_backlog.py --dry-run`; nothing exists on GitHub yet.",
        "The live import (`--apply`) is operator-gated. DoR ok = the rendered body passes",
        "`check_issue.dor_problems` and no dependency is an open row (then `status:ready`).",
        "",
        "## Counts",
        "",
        "Check for repo sources: `rg -c '^### ◻' <source>` equals open tasks (v2: the three rows",
        "`T-R71..T-R73`; PR sources have no `◻` mark, open = not `✅`).",
        "",
        "| plan | source | open tasks | DoR ok | triage |",
        "|---|---|---|---|---|",
    ]
    plans = list(dict.fromkeys(i.plan for i in issues))
    for plan in plans:
        tasks = [i for i in issues if i.plan == plan and i.kind == "Task"]
        ok = sum(1 for t in tasks if t.dor_ok)
        out.append(
            f"| {plan} | {sources.get(plan, '')} | {len(tasks)} | {ok} | {len(tasks) - ok} |"
        )
    total = [i for i in issues if i.kind == "Task"]
    out.append(f"| **total** | | {len(total)} | {sum(1 for t in total if t.dor_ok)} | |")
    for plan in plans:
        feature = next(i for i in issues if i.plan == plan and i.kind == "Feature")
        out += [
            "",
            f"## {plan}",
            "",
            f"Feature: `{feature.title}` ({', '.join(feature.labels)})",
            "",
        ]
        out += [
            "| T-id | title | type | labels | blocked by | DoR ok |",
            "|---|---|---|---|---|---|",
        ]
        for issue in (i for i in issues if i.plan == plan and i.kind == "Task"):
            title = issue.title.removeprefix(issue.task_id + " ").replace("|", "\\|")
            blocked = ", ".join(issue.blocked_by) or "-"
            flag = "yes" if issue.dor_ok else "no"
            out.append(
                f"| {issue.task_id} | {title} | {issue.kind} | {', '.join(issue.labels)} "
                f"| {blocked} | {flag} |"
            )
    out += ["", "## Rows the parser could not map", ""]
    out += [f"- {u}" for u in unmapped] or ["None."]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- edge

# (plan, source, only ids or None, Feature title). Source: path under the repo, or
# "<branch>:<path>" read from the draft PR head with a GET.
SOURCES: tuple[tuple[str, str, tuple[str, ...] | None, str], ...] = (
    ("ui-redesign", "docs/plans/ui-redesign/tasks.md", None, "UI redesign: open tasks"),
    ("v4", "docs/plans/v4/tasks.md", None, "v4: data protection"),
    (
        "gamification",
        "docs/plans/gamification/tasks.md",
        None,
        "Savings goals and sourdough starter",
    ),
    (
        "v2",
        "docs/plans/v2/tasks.md",
        ("T-R71", "T-R72", "T-R73"),
        "v2: open decisions T-R71..T-R73",
    ),
    ("docs-diet", "docs/plans/docs-diet/tasks.md", None, "Docs diet"),
    (
        "scaling",
        "docs/perf-scaling:docs/plans/scaling/tasks.md",
        None,
        "Capacity and performance (PR #60)",
    ),
    (
        "landing-page",
        "docs/landing-page:docs/plans/landing-page/tasks.md",
        None,
        "Public landing page (PR #61)",
    ),
    (
        "invite-email",
        "docs/invite-email:docs/plans/invite-email/tasks.md",
        None,
        "Invite email via Scaleway TEM (PR #62)",
    ),
    ("pwa", "docs/pwa:docs/plans/pwa/tasks.md", None, "Installable web app (PR #64)"),
    (
        "ci-runner",
        "docs/self-hosted-runner:docs/plans/ci-speed/tasks.md",
        ("T-CS20", "T-CS21", "T-CS22", "T-CS23", "T-CS24"),
        "Private repository and self-hosted CI runner (PR #65)",
    ),
)


def _fetch_pr_file(branch: str, path: str) -> str:
    proc = subprocess.run(  # noqa: S603  # nosec B603 B607 (fixed gh argv, GET only)
        ["gh", "api", f"repos/{REPO}/contents/{path}?ref={branch}", "--jq", ".content"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"{branch}:{path}: {proc.stderr.strip()}")
    return base64.b64decode(proc.stdout).decode("utf-8")


def _load(source: str) -> str:
    if ":" in source:
        branch, path = source.split(":", 1)
        return _fetch_pr_file(branch, path)
    return (ROOT / source).read_text(encoding="utf-8")


def collect(include_prs: bool) -> tuple[list[TaskSpec], list[str], dict[str, str], dict[str, str]]:
    """Specs of every source, unmapped notes, plan -> source label, plan -> Feature title."""
    specs: list[TaskSpec] = []
    unmapped: list[str] = []
    labels: dict[str, str] = {}
    titles: dict[str, str] = {}
    for plan, source, only, title in SOURCES:
        if ":" in source and not include_prs:
            continue
        try:
            md = _load(source)
        except (RuntimeError, OSError) as exc:
            unmapped.append(f"{plan}: source unreadable ({exc})")
            continue
        rows = [s for s in parse_tasks(md, plan) if only is None or s.id in only]
        specs += rows
        unmapped += [f"{plan}: {h}" for h in unmapped_headings(md)]
        labels[plan] = source if ":" not in source else f"PR {source.split(':')[0]}"
        titles[plan] = title
    return specs, unmapped, labels, titles


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="default and only mode")
    parser.add_argument("--apply", action="store_true", help="operator-gated, not implemented")
    parser.add_argument("--preview", default=PREVIEW)
    parser.add_argument("--no-prs", action="store_true", help="skip the draft PR plan files")
    args = parser.parse_args(argv)
    if args.apply:
        print("operator-gated: not implemented in DD05A", file=sys.stderr)
        return 2
    specs, unmapped, labels, titles = collect(not args.no_prs)
    issues = issue_plan(specs, titles)
    payload = [
        {
            "kind": i.kind,
            "title": i.title,
            "labels": list(i.labels),
            "blocked_by": list(i.blocked_by),
            "dor_ok": i.dor_ok,
            "problems": list(i.problems),
            "body": i.body,
        }
        for i in issues
    ]
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    preview = ROOT / args.preview
    preview.write_text(render_preview(issues, unmapped, labels), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
