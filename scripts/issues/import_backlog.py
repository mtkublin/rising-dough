"""Backlog-to-issues import, dry-run and live apply (T-DD05, docs-diet D1, D4).

Reads open ``### T-xx`` rows of the plan ``tasks.md`` files and plans one parent Feature
issue per plan (label ``plan:<name>``) plus one Task issue per open row (``T-xx <title>``),
bodies rendered in the issue-form layout (``### <Label>``) so ``check_issue.dor_problems``
accepts them when the source row is detailed enough. ``→ T-xx`` becomes "blocked by".
Native status: Todo when the body passes the DoR and no dependency is open, else Backlog.

Pure core (``parse_tasks``, ``issue_plan``, ``render_preview``, ``plan_steps``) and a thin
edge (``main``, ``execute``). ``--dry-run`` (default) writes the preview, creates nothing.
``--apply`` runs the ordered ``plan_steps`` through one injected ``Runner``: missing labels,
a parent Feature per plan, Task issues attached as sub-issues, then "blocked by" links.
Issues whose title exists are skipped, so a rerun is safe. The type is GitHub's native
issue type (Feature for the parent, Task for rows): set on create, and repaired on a rerun
for existing issues whose type is null. ``--backfill-labels`` moves legacy ``type:*`` and
``status:*`` labels to the native fields and removes them.

Usage: import_backlog.py [--dry-run] [--preview PATH] [--no-prs]
       import_backlog.py --apply [--plan NAME] [--limit N] [--map FILE] [--dry-plan]
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import re
import subprocess  # nosec B404
import sys
import tempfile
import time
from collections.abc import Callable, Collection, Sequence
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
    status: str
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
    return IssueSpec(
        "Feature",
        title,
        plan,
        "",
        (f"plan:{plan}",),
        "backlog",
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
            labels = (f"plan:{plan}",)
            issues.append(
                IssueSpec(
                    "Task",
                    title,
                    plan,
                    task.id,
                    labels,
                    "todo" if ready else "backlog",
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
        "`check_issue.dor_problems` and no dependency is an open row (then Todo).",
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
            tags = ", ".join((*issue.labels, check_issue.status_by_key(issue.status).name))
            out.append(
                f"| {issue.task_id} | {title} | {issue.kind} | {tags} | {blocked} | {flag} |"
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


# ---------------------------------------------------------------- apply

Runner = Callable[[Sequence[str]], str]
LABEL_COLORS = {
    "needs-info": "d876e3",
}
TYPE_PREFIX = "type:"
THROTTLE_SECONDS = 0.5
PLAN_COLOR = "ededed"
ARG_WIDTH = 60
DEFAULT_MAP = str(Path(tempfile.gettempdir()) / "backlog-import-map.tsv")


@dataclass(frozen=True)
class Step:
    """A planned gh call. ``op``: label, create, type, status, attach, block."""

    op: str
    title: str
    argv: tuple[str, ...]
    other: str = ""


def select(issues: Sequence[IssueSpec], plan: str = "", limit: int = 0) -> list[IssueSpec]:
    """Filter by plan, keep the first ``limit`` tasks (0 = all) and the Features they need."""
    chosen = [i for i in issues if not plan or i.plan == plan]
    tasks = [i for i in chosen if i.kind == "Task"]
    if limit > 0:
        tasks = tasks[:limit]
    keep = {id(t) for t in tasks}
    plans = {t.plan for t in tasks}
    return [i for i in chosen if id(i) in keep or (i.kind == "Feature" and i.plan in plans)]


def required_labels(issues: Sequence[IssueSpec]) -> list[tuple[str, str]]:
    """(name, colour) of every label the selected issues use or the lifecycle needs."""
    wanted = dict(LABEL_COLORS)
    for issue in issues:
        wanted.setdefault(f"plan:{issue.plan}", PLAN_COLOR)
    return list(wanted.items())


def plan_steps(
    issues: Sequence[IssueSpec],
    existing_titles: Sequence[str],
    existing_labels: Sequence[str],
    *,
    typed: Collection[str] = (),
    repo: str = REPO,
    attached: Collection[str] = (),
    blocked: Collection[tuple[str, str]] = (),
) -> list[Step]:
    """Ordered calls: missing labels, create (+ attach) per issue not yet there, then blocks.

    Creating an issue prints its URL (the number); ``attach`` and ``block`` are resolved by
    title at execution, once the numbers are known. Repair: an existing task not in
    ``attached`` (titles already sub-issues) is attached, an existing issue not in ``typed``
    (titles with a native type) gets its type, and an edge (title, blocker title)
    not in ``blocked`` is added, so a half-finished run completes.
    """
    steps = [
        Step("label", name, ("label", "create", name, "--color", color, "--repo", repo))
        for name, color in required_labels(issues)
        if name not in existing_labels
    ]
    present = set(existing_titles)
    parents = {i.plan: i.title for i in issues if i.kind == "Feature"}
    for issue in issues:
        if issue.title in present:
            if issue.title not in typed:
                steps.append(Step("type", issue.title, (), issue.kind))
            if issue.kind == "Task" and issue.title not in attached:
                steps.append(Step("attach", issue.title, (), parents.get(issue.plan, "")))
            continue
        argv = ["issue", "create", "--repo", repo, "--title", issue.title, "--body", issue.body]
        argv += ["--type", issue.kind]
        for label in issue.labels:
            argv += ["--label", label]
        steps.append(Step("create", issue.title, tuple(argv)))
        steps.append(Step("status", issue.title, (), issue.status))
        if issue.kind == "Task":
            steps.append(Step("attach", issue.title, (), parents.get(issue.plan, "")))
    titles = {i.task_id: i.title for i in issues if i.kind == "Task"}
    for issue in issues:
        steps += [
            Step("block", issue.title, (), titles[b])
            for b in issue.blocked_by
            if b in titles and (issue.title, titles[b]) not in blocked
        ]
    return steps


def existing_edges(
    issues: Sequence[IssueSpec], numbers: dict[str, int], run: Runner, repo: str = REPO
) -> tuple[set[str], set[tuple[str, str]]]:
    """Read-only: titles already sub-issues of their parent, and (title, blocker) edges.

    One GET of ``sub_issues`` per existing parent, one GET of ``blocked_by`` per existing
    selected task with blockers.
    """
    attached: set[str] = set()
    blocked: set[tuple[str, str]] = set()
    for issue in issues:
        if issue.kind == "Feature" and issue.title in numbers:
            path = f"repos/{repo}/issues/{numbers[issue.title]}/sub_issues?per_page=100"
            attached |= {row["title"] for row in json.loads(run(["api", path]))}
        elif issue.kind == "Task" and issue.blocked_by and issue.title in numbers:
            path = (
                f"repos/{repo}/issues/{numbers[issue.title]}/dependencies/blocked_by?per_page=100"
            )
            blocked |= {(issue.title, row["title"]) for row in json.loads(run(["api", path]))}
    return attached, blocked


def _number(url: str) -> int:
    match = re.search(r"/issues/(\d+)\s*$", url.strip())
    if not match:
        raise RuntimeError(f"no issue number in gh output: {url!r}")
    return int(match.group(1))


def execute(
    steps: Sequence[Step], run: Runner, numbers: dict[str, int], repo: str = REPO
) -> dict[str, int]:
    """Run ``steps``; ``numbers`` (title -> number, existing issues) is extended in place.

    Returns the titles created now. A RuntimeError from ``run`` propagates, with what was
    created so far already recorded in ``numbers``.
    """
    ids: dict[int, int] = {}
    created: dict[str, int] = {}

    def db_id(number: int) -> int:
        if number not in ids:
            ids[number] = int(run(["api", f"repos/{repo}/issues/{number}", "--jq", ".id"]).strip())
        return ids[number]

    for step in steps:
        if step.op == "label":
            run(step.argv)
        elif step.op == "create":
            numbers[step.title] = created[step.title] = _number(run(step.argv))
        elif step.op == "type" and step.title in numbers:
            run(["issue", "edit", str(numbers[step.title]), "--repo", repo, "--type", step.other])
        elif step.op == "status" and step.title in numbers:
            run(check_issue.status_args(numbers[step.title], step.other, repo))
        elif step.op == "attach" and step.other in numbers:
            run(
                [
                    "api",
                    "--method",
                    "POST",
                    f"repos/{repo}/issues/{numbers[step.other]}/sub_issues",
                    "-F",
                    f"sub_issue_id={db_id(numbers[step.title])}",
                ]
            )
        elif step.op == "block" and step.other in numbers:
            run(
                [
                    "api",
                    "--method",
                    "POST",
                    f"repos/{repo}/issues/{numbers[step.title]}/dependencies/blocked_by",
                    "-F",
                    f"issue_id={db_id(numbers[step.other])}",
                ]
            )
    return created


def describe(step: Step, repo: str = REPO) -> str:
    """A printable line for a planned step (``--dry-plan``)."""
    if step.op == "status":
        return f"gh api PATCH repos/{repo}/issues/<{step.title}> status={step.other}"
    if step.op == "type":
        return f"gh issue edit <{step.title}> --type {step.other}"
    if step.op == "attach":
        return f"gh api POST repos/{repo}/issues/<{step.other}>/sub_issues <{step.title}>"
    if step.op == "block":
        return (
            f"gh api POST repos/{repo}/issues/<{step.title}>/dependencies/blocked_by <{step.other}>"
        )
    flat = [" ".join(a.split()) for a in step.argv]
    shown = [a if len(a) < ARG_WIDTH else a[: ARG_WIDTH - 3] + "..." for a in flat]
    return "gh " + " ".join(shown)


def mapping_table(issues: Sequence[IssueSpec], numbers: dict[str, int]) -> list[str]:
    """``T-id<TAB>number`` lines for every selected task whose issue exists."""
    return [
        f"{i.task_id}\t{numbers[i.title]}"
        for i in issues
        if i.kind == "Task" and i.title in numbers
    ]


def gh_runner(argv: Sequence[str]) -> str:
    proc = subprocess.run(  # noqa: S603  # nosec B603 B607 (gh argv built here)
        ["gh", *argv],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(argv[:3])}: {proc.stderr.strip()}")
    return proc.stdout


def apply_import(
    issues: Sequence[IssueSpec],
    run: Runner,
    map_path: Path,
    dry_plan: bool = False,
    out: Callable[[str], None] = print,
) -> int:
    """Read existing issues and labels, plan, then print (dry) or execute. 0 ok, 1 failed."""
    list_args = ["issue", "list", "--repo", REPO, "--state", "all", "--limit", "1000"]
    listing = json.loads(run([*list_args, "--json", "number,title,issueType"]))
    numbers: dict[str, int] = {row["title"]: row["number"] for row in listing}
    typed = {row["title"] for row in listing if row.get("issueType")}
    before = set(numbers)
    rows = json.loads(run(["label", "list", "--repo", REPO, "--limit", "500", "--json", "name"]))
    attached, blocked = existing_edges(issues, numbers, run)
    steps = plan_steps(
        issues,
        list(numbers),
        [row["name"] for row in rows],
        typed=typed,
        attached=attached,
        blocked=blocked,
    )
    if dry_plan:
        for step in steps:
            out(describe(step))
        out(f"{len(steps)} planned calls ({sum(s.op == 'create' for s in steps)} issues)")
        return 0
    failure = ""
    try:
        execute(steps, run, numbers)
    except RuntimeError as exc:
        failure = str(exc)
    lines = mapping_table(issues, numbers)
    map_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out("T-id\tissue")
    for line in lines:
        out(line)
    out(f"created {len(set(numbers) - before)} issues; map written to {map_path}")
    if failure:
        out(f"FAILED: {failure}; rerun is safe (existing titles are skipped)")
        return 1
    return 0


def backfill_labels(
    run: Runner,
    out: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
    repo: str = REPO,
) -> int:
    """Legacy ``type:*`` / ``status:*`` labels to the native fields, then drop the label.

    Per issue: set the type when it is null and a type label exists, set the status of an
    open issue from its status label, then remove the legacy labels (only after the fields
    are in place, so a rerun is safe). One write per call, throttled. 0 ok, 1 on a failure.
    """
    listing = json.loads(
        run(
            [
                *["issue", "list", "--repo", repo, "--state", "all", "--limit", "1000"],
                *["--json", "number,state,issueType,labels"],
            ]
        )
    )
    done = 0
    for row in sorted(listing, key=lambda r: r["number"]):
        names = [x["name"] for x in row["labels"]]
        kinds = [n for n in names if n.startswith(TYPE_PREFIX)]
        legacy = check_issue.LEGACY_PREFIX
        states = [
            n
            for n in names
            if n.startswith(legacy) and n[len(legacy) :] in check_issue.LEGACY_SUFFIXES
        ]
        if not kinds and not states:
            continue
        number = row["number"]
        fields: list[str] = []
        if kinds and not row.get("issueType"):
            kind = kinds[0].removeprefix(TYPE_PREFIX).capitalize()
            fields += ["-f", f"type={kind}"]
        if states and row["state"] == "OPEN":
            key = check_issue.LEGACY_SUFFIXES[states[0][len(legacy) :]]
            fields += ["-f", f"status={check_issue.status_by_key(key).name}"]
        path = f"repos/{repo}/issues/{number}"
        writes: list[list[str]] = [["api", "--method", "PATCH", path, *fields]] if fields else []
        for name in (*kinds, *states):
            writes.append(["api", "--method", "DELETE", f"{path}/labels/{name}"])
        try:
            for argv in writes:
                run(argv)
                sleep(THROTTLE_SECONDS)
        except RuntimeError as exc:
            out(f"FAILED #{number}: {exc}; rerun is safe")
            return 1
        done += 1
        out(f"#{number} {', '.join((*kinds, *states))}")
    out(f"backfilled {done} issues")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="default: write the preview")
    parser.add_argument("--apply", action="store_true", help="create the issues on GitHub")
    parser.add_argument("--dry-plan", action="store_true", help="with --apply: print the calls")
    parser.add_argument(
        "--backfill-labels", action="store_true", help="legacy labels to native type and status"
    )
    parser.add_argument("--plan", default="", help="with --apply: only this plan")
    parser.add_argument("--limit", type=int, default=0, help="with --apply: first N tasks")
    parser.add_argument("--map", default=DEFAULT_MAP, help="with --apply: T-id -> number file")
    parser.add_argument("--preview", default=PREVIEW)
    parser.add_argument("--no-prs", action="store_true", help="skip the draft PR plan files")
    args = parser.parse_args(argv)
    if args.backfill_labels:
        return backfill_labels(gh_runner)
    specs, unmapped, labels, titles = collect(not args.no_prs)
    issues = issue_plan(specs, titles)
    if args.apply:
        chosen = select(issues, args.plan, args.limit)
        if not chosen:
            print(f"nothing selected (plan={args.plan!r})", file=sys.stderr)
            return 2
        return apply_import(chosen, gh_runner, Path(args.map), args.dry_plan)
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
