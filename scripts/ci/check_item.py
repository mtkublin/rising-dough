"""Executable Definition of Done for one orchestrated work item (ADR-0150 §4, T-Q326).

Checks the item branch ``wi/<work>/<ID>`` against the work branch, mechanically:
the branch is ahead, every changed file is owned, scribe hotspots are untouched,
commit subjects carry the item id, allowlist totals did not rise, a template or
CSS change adds an audit record. It also lists, as WARN lines for the reviewer,
added suppressions and new top-level definitions (canonical-concept names flagged).

Output: one ``PASS|FAIL|WARN <check>: <detail>`` line per finding. Exit 1 on any FAIL.

<ID> is the issue number (``703`` or ``#703``: branch ``wi/<work>/703``, subjects
``<type>(#703): ...``) or a legacy T-id (``T-MT91``: branch and subjects carry it as is); the
forms live in ``scripts/orch/ids.py`` (issue-number work-ids ADR).

Usage: check_item.py --item <ID> [--run <name>] [--work <branch>] [--owned <glob> ...]
                     [--hotspots <glob> ...] [--allow-framework-rows] [--issue <n>]
       --work defaults to the current branch; when that is already ``wi/<work>/<ID>``
       the work branch is taken from it (never ``wi/wi/...``).
       --run (or env ORCH_RUN): the ledger run whose charter must declare every risk class
       (``risk_classes.toml``) a changed path falls in; none given -> WARN, not checked.
       --hotspots: scribe-owned files this item may touch (merged into the allowed set,
       reported separately). --allow-framework-rows: growth of ``[[framework]]``
       allowlist rows (permanent, ADR-0130 list) is WARN instead of FAIL.
       --issue: also check the GitHub issue (T-DD10, docs-diet): a commit says
       ``Closes #n``, every acceptance criterion is ticked, the declared docs impact is present.
       With a T-id item, ``<type>(#n): ...`` subjects are accepted next to ``<type>(<T-id>): ...``.
"""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import os
import re
import subprocess  # nosec B404
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

HOTSPOTS = ("docs/CHANGELOG.md", "docs/adr/README.md", "docs/plans/*/tasks.md")
ALLOWLISTS = "tests/architecture/allowlists/"
FRONTEND = ("src/budget_planner/web/templates/*", "src/budget_planner/web/static/*.css")
AUDITS = "docs/audits/*.md"
_SUPPRESSION = re.compile(r"#\s*(noqa|type:\s*ignore|nosec|pragma:\s*no cover)")
_TOP_DEF = re.compile(r"^(?:async\s+)?(?:def|class)\s+(\w+)")
# Canonical modules concepts (CLAUDE.md table); a match only flags, the reviewer decides.
_CANONICAL = re.compile(
    r"convert|month|period|today|now|sign|parse|total|fx|rate|money|format|round|minor|major|balance|fortune|occurrence|tier",
    re.IGNORECASE,
)
FROZEN_ADRS = "tests/architecture/data/frozen_adrs.toml"
_STATUS_LINE = re.compile(r"^\s*-\s*\*\*Status\*\*:")
_IMPACT_GLOBS = (
    "pyproject.toml",
    "uv.lock",
    ".github/workflows/*",
    "terraform/*",
    "src/*/ports.py",
)
_ADAPTERS = "src/budget_planner/adapters/*"
_CANONICAL_TAG = " (canonical concept: check the Canonical modules table)"


@dataclass(frozen=True)
class Finding:
    level: str  # PASS, FAIL or WARN
    check: str
    detail: str = ""

    def line(self) -> str:
        return f"{self.level} {self.check}" + (f": {self.detail}" if self.detail else "")


def _matches(path: str, globs: Sequence[str]) -> bool:
    return any(fnmatch.fnmatch(path, g) for g in globs)


def check_ahead(ahead: int) -> Finding:
    if ahead > 0:
        return Finding("PASS", "ahead", f"{ahead} commit(s)")
    return Finding("FAIL", "ahead", "the item branch has no commits beyond the work branch")


def check_owned(changed: Sequence[str], owned: Sequence[str]) -> Finding:
    if not owned:
        return Finding("WARN", "owned", "no --owned globs given; ownership not checked")
    stray = [p for p in changed if not _matches(p, owned)]
    if stray:
        return Finding("FAIL", "owned", "not owned: " + ", ".join(stray))
    return Finding("PASS", "owned")


def check_hotspots(
    changed: Sequence[str], owned: Sequence[str], hotspots: Sequence[str] = ()
) -> Finding:
    """Scribe hotspots change only when listed literally in owned or matched by --hotspots."""
    touched = [
        p for p in changed if _matches(p, HOTSPOTS) and p not in owned and not _matches(p, hotspots)
    ]
    if touched:
        detail = "scribe-owned, not listed literally in --owned: " + ", ".join(touched)
        return Finding("FAIL", "hotspots", detail)
    allowed = [p for p in changed if _matches(p, HOTSPOTS) and _matches(p, hotspots)]
    return Finding(
        "PASS", "hotspots", ("allowed via --hotspots: " + ", ".join(allowed)) if allowed else ""
    )


def check_subjects(subjects: Sequence[str], item: str, also: Sequence[str] = ()) -> Finding:
    """Every subject is ``<type>(<id>...): ...`` for the item id or one of ``also`` (``#n``)."""
    ids = _ids()
    keys = (item, *also)
    bad = [s for s in subjects if not ids.subject_ok(s, keys)]
    if bad:
        forms = " or ".join(ids.subject_form(k) for k in keys)
        return Finding("FAIL", "subjects", f"not {forms}: " + " | ".join(bad))
    return Finding("PASS", "subjects")


def allowlist_total(text: str, skip: str = "") -> int:
    """Sum of ``count`` (1 when absent) over every table array, except the ``skip`` one."""
    if not text.strip():
        return 0
    total = 0
    for key, value in tomllib.loads(text).items():
        if key != skip and isinstance(value, list):
            total += sum(int(row.get("count", 1)) for row in value if isinstance(row, dict))
    return total


def check_allowlists(
    totals: dict[str, tuple[int, int]],
    framework: dict[str, tuple[int, int]] | None = None,
    allow_framework: bool = False,
) -> Finding:
    """``totals`` maps an allowlist path to (work branch total, item branch total).

    ``framework`` holds the same for the ``[[framework]]`` rows alone; with
    ``allow_framework`` their growth is excluded from ``totals`` and reported as WARN.
    """
    if allow_framework and framework:
        grown = [f"{p} {b}->{h}" for p, (b, h) in sorted(framework.items()) if h > b]
        totals = {
            p: (b - framework.get(p, (0, 0))[0], h - framework.get(p, (0, 0))[1])
            for p, (b, h) in totals.items()
        }
        if grown and not any(h > b for b, h in totals.values()):
            return Finding("WARN", "allowlists", "framework rows added: " + ", ".join(grown))
    risen = [f"{p} {base}->{head}" for p, (base, head) in sorted(totals.items()) if head > base]
    if risen:
        return Finding("FAIL", "allowlists", "rose: " + ", ".join(risen))
    fallen = [f"{p} {base}->{head}" for p, (base, head) in sorted(totals.items()) if head < base]
    return Finding("PASS", "allowlists", ("shrank: " + ", ".join(fallen)) if fallen else "")


def check_audit(changed: Sequence[str], added: Sequence[str]) -> Finding:
    frontend = [p for p in changed if _matches(p, FRONTEND)]
    if not frontend:
        return Finding("PASS", "audit", "no template or CSS change")
    if any(_matches(p, (AUDITS,)) for p in added):
        return Finding("PASS", "audit")
    detail = "template/CSS changed but no docs/audits/*.md added: " + ", ".join(frontend)
    return Finding("FAIL", "audit", detail)


_ADR_NEW = re.compile(r"^docs/adr/(?:\d{4}|NNNN)-.+\.md$")


def check_docs_impact(docs_impact: str, changed: Sequence[str], added: Sequence[str]) -> Finding:
    """The issue's declared docs impact is present in the diff."""
    rules = {
        "adr-new": ("a new docs/adr/NNNN-*.md", any(_ADR_NEW.match(p) for p in added)),
        "adr-amend": (
            "a changed docs/adr/*.md",
            any(fnmatch.fnmatch(p, "docs/adr/*.md") for p in changed),
        ),
        "requirements": ("a changed docs/requirements.md", "docs/requirements.md" in changed),
        "reference": (
            "a changed docs/reference/**",
            any(p.startswith("docs/reference/") for p in changed),
        ),
    }
    value = docs_impact.strip()
    if value == "none":
        return Finding("PASS", "docs-impact", "none declared")
    if value not in rules:
        return Finding("FAIL", "docs-impact", f"unknown docs impact: {value or '(empty)'}")
    need, present = rules[value]
    if present:
        return Finding("PASS", "docs-impact", value)
    return Finding("FAIL", "docs-impact", f"{value} declared but the diff has no {need}")


_LINK_TARGET = re.compile(r"\]\([^)]*\)")


def _strip_targets(line: str) -> str:
    return _LINK_TARGET.sub("]()", line)


def _hunk_is_status_or_links(hunk: Sequence[str]) -> bool:
    """A hunk of signed lines changes only status lines or markdown link targets."""
    removed = [line[1:] for line in hunk if line.startswith("-")]
    added = [line[1:] for line in hunk if line.startswith("+")]
    if all(_STATUS_LINE.match(line) for line in (*removed, *added)):
        return True
    if len(removed) != len(added):
        return False
    return all(_strip_targets(o) == _strip_targets(n) for o, n in zip(removed, added, strict=True))


def frozen_adr_problems(frozen: set[str], changed: Mapping[str, list[list[str]]]) -> list[str]:
    """Frozen ADRs (docs-diet ADR section 7) change only the status line or link targets.

    ``changed`` maps a path to its hunks; a hunk is its ``+``/``-`` prefixed lines.
    """
    problems: list[str] = []
    for path, hunks in changed.items():
        if not (path.startswith("docs/adr/") and path.endswith(".md")):
            continue
        if path[len("docs/adr/") : -len(".md")] not in frozen:
            continue
        if not all(_hunk_is_status_or_links(h) for h in hunks):
            problems.append(
                f"{path}: frozen ADR changed outside its status line and link targets "
                "(edit docs/reference/ instead; ADR-0156 §7)"
            )
    return problems


def check_frozen_adrs(frozen: set[str], changed: Mapping[str, list[list[str]]]) -> Finding:
    problems = frozen_adr_problems(frozen, changed)
    if problems:
        return Finding("FAIL", "frozen-adrs", "; ".join(problems))
    return Finding("PASS", "frozen-adrs", f"{len(frozen)} frozen")


def _impact_hits(paths: Sequence[str]) -> list[str]:
    return [p for p in paths if _matches(p, (*_IMPACT_GLOBS, _ADAPTERS))]


def docs_impact_problems(paths: Sequence[str], impact: str | None) -> list[str]:
    """Threshold heuristic (docs-diet ADR section 6): a structural change with impact none.

    ``paths`` are the changed paths, with adapters listed only when the file is new.
    ``impact`` is the issue's declared docs impact, or None when no issue was given.
    """
    hits = _impact_hits(paths)
    if impact != "none" or not hits:
        return []
    return [
        f"docs impact none but {', '.join(hits)} changed: "
        "declare ADR new/amend or requirements, or add 'Docs impact justification: <text>' "
        "to the issue"
    ]


def impact_paths(changed: Sequence[str], added: Sequence[str]) -> list[str]:
    """Changed paths for the threshold heuristic: adapters count only as new files."""
    return [p for p in changed if not fnmatch.fnmatch(p, _ADAPTERS) or p in added]


_JUSTIFICATION = re.compile(r"(?im)^\s*docs impact justification:[ \t]*(.*?)\s*$")


def justification(texts: Sequence[str]) -> str:
    """First non-empty ``Docs impact justification: <text>`` line of the issue body or comments."""
    for text in texts:
        for match in _JUSTIFICATION.finditer(text):
            if match.group(1):
                return match.group(1)
    return ""


def impact_findings(paths: Sequence[str], impact: str | None, justified: str = "") -> list[Finding]:
    """FAIL with a declared impact of none, WARN when no issue gave an impact.

    A ``Docs impact justification`` line in the issue turns the FAIL into a PASS.
    """
    hits = _impact_hits(paths)
    if not hits:
        return []
    if impact == "none" and justified:
        return [Finding("PASS", "docs-threshold", f"justified: {justified}")]
    if impact is None:
        return [
            Finding(
                "WARN",
                "docs-threshold",
                f"{', '.join(hits)} changed: check the docs impact (run with --issue)",
            )
        ]
    problems = docs_impact_problems(paths, impact)
    if problems:
        return [Finding("FAIL", "docs-threshold", "; ".join(problems))]
    return [Finding("PASS", "docs-threshold", impact)]


def check_issue_acceptance(ticks: Sequence[bool]) -> Finding:
    """Every acceptance criterion line of the issue is ticked (``ticks``: check_issue.criteria)."""
    if not ticks:
        return Finding("FAIL", "issue-ac", "the issue has no acceptance criteria checklist")
    open_n = list(ticks).count(False)
    if open_n:
        return Finding("FAIL", "issue-ac", f"{open_n} of {len(ticks)} criteria not ticked")
    return Finding("PASS", "issue-ac", f"{len(ticks)} criteria ticked")


def check_closes(messages: str, number: int) -> Finding:
    """A commit message of the branch says ``Closes #n`` (also Fixes, Resolves)."""
    pattern = re.compile(rf"(?i)\b(?:closes|fixes|resolves)\s+#{number}\b")
    if pattern.search(messages):
        return Finding("PASS", "closes", f"#{number}")
    return Finding("FAIL", "closes", f"no commit says 'Closes #{number}'")


def _ids() -> ModuleType:
    """scripts/orch/ids.py, the owner of the work-id forms (not a package): load it by path."""
    path = Path(__file__).resolve().parents[1] / "orch" / "ids.py"
    spec = importlib.util.spec_from_file_location("orch_ids", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("orch_ids", module)
    spec.loader.exec_module(module)
    return module


def _issue_module() -> ModuleType:
    """scripts/issues/check_issue.py (not a package): load it by path."""
    path = Path(__file__).resolve().parents[1] / "issues" / "check_issue.py"
    spec = importlib.util.spec_from_file_location("check_issue", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_issue", module)
    spec.loader.exec_module(module)
    return module


def _issue_texts(issue: ModuleType, number: int) -> list[str]:
    """The issue body and its comments (via the check_issue gh wrapper); empty when gh fails."""
    try:
        out: str = issue.gh("issue", "view", str(number), "--json", "body,comments")
    except RuntimeError:
        return []
    data = json.loads(out)
    return [data.get("body") or "", *(c.get("body") or "" for c in data.get("comments") or [])]


def issue_findings(number: int, work: str, item: str) -> list[Finding]:
    issue = _issue_module()
    fields: dict[str, str] = issue.issue_fields(number, "")
    justified = justification(_issue_texts(issue, number))
    branch = _ids().item_branch(work, item)
    base = _git("merge-base", work, branch).strip()
    changed = split_z(_git("diff", "--name-only", "-z", base, branch))
    added = split_z(_git("diff", "--name-only", "-z", "--diff-filter=A", base, branch))
    messages = _git("log", "--no-merges", "--format=%B", f"{base}..{branch}")
    return [
        check_closes(messages, number),
        check_issue_acceptance(issue.criteria(fields.get("acceptance_criteria", ""))),
        check_docs_impact(fields.get("docs_impact", ""), changed, added),
        *impact_findings(
            impact_paths(changed, added), fields.get("docs_impact", "").strip() or None, justified
        ),
    ]


def added_lines(diff: str) -> list[tuple[str, str]]:
    """(path, text) for each added line of a unified diff with ``-U0``."""
    out: list[tuple[str, str]] = []
    path = ""
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else ""
        elif raw.startswith("+") and path:
            out.append((path, raw[1:]))
    return out


def suppression_findings(lines: Sequence[tuple[str, str]]) -> list[Finding]:
    return [
        Finding("WARN", "suppression", f"{path}: {text.strip()}")
        for path, text in lines
        if path.endswith(".py") and _SUPPRESSION.search(text)
    ]


def definition_findings(lines: Sequence[tuple[str, str]]) -> list[Finding]:
    found: list[Finding] = []
    for path, text in lines:
        if not (path.startswith("src/") and path.endswith(".py")):
            continue
        match = _TOP_DEF.match(text)
        if match:
            name = match.group(1)
            tag = _CANONICAL_TAG if _CANONICAL.search(name) else ""
            found.append(Finding("WARN", "new-def", f"{path}: {name}{tag}"))
    return found


def changed_hunks(diff: str) -> dict[str, list[list[str]]]:
    """Path -> hunks (``+``/``-`` prefixed lines) of a unified diff with ``-U0``."""
    out: dict[str, list[list[str]]] = {}
    path = ""
    for raw in diff.splitlines():
        if raw.startswith("--- "):
            path = raw[6:] if raw.startswith("--- a/") else ""
        elif raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else path
        elif raw.startswith("@@") and path:
            out.setdefault(path, []).append([])
        elif raw[:1] in "+-" and path and out.get(path):
            out[path][-1].append(raw)
    return out


def load_frozen(text: str) -> set[str]:
    return set(tomllib.loads(text).get("frozen", [])) if text else set()


_TIER1_PREFIXES = (".claude/", ".github/", "scripts/", "tests/architecture/")
_TIER1_NAMES = ("CLAUDE.md", "justfile", ".pre-commit-config.yaml", "pyproject.toml", "uv.lock")
_TIER1_SUFFIXES = (".toml", ".yml", ".yaml", ".json")


def _tier1_only(path: str) -> bool:
    """Gate, harness and config paths: never tier 0, whatever else the diff holds."""
    parts = path.split("/")
    return (
        path.startswith(_TIER1_PREFIXES)
        or path in _TIER1_NAMES
        or path.endswith(_TIER1_SUFFIXES)
        or (path.startswith("tests/") and ("fixtures" in parts or parts[-1] == "conftest.py"))
    )


def _tier0_path(path: str) -> bool:
    """Docs and tests outside the deny-list (templates are UI: tier 1)."""
    return not _tier1_only(path) and path.startswith(("docs/", "tests/"))


def review_tier(rc: int, findings: Sequence[Finding], changed: Sequence[str]) -> int:
    """0 = merge on check-item alone; 1 = needs one reviewer (T-OR18)."""
    if rc != 0 or any(f.level != "PASS" for f in findings):
        return 1
    return 0 if changed and all(_tier0_path(p) for p in changed) else 1


RISK_CLASSES = Path(__file__).resolve().parent / "risk_classes.toml"


def load_risk_classes(path: Path = RISK_CLASSES) -> dict[str, list[str]]:
    """Class name -> globs, from ``risk_classes.toml``."""
    raw = tomllib.loads(path.read_text())
    return {name: list(body["globs"]) for name, body in raw.items()}


def read_charter(run: str, home: Path | None = None) -> list[str] | None:
    """Declared classes of ledger run ``run``; None when no run or no ledger state."""
    if not run:
        return None
    state = (home or Path.home()) / ".cache" / "budget-orch" / run / "state.json"
    if not state.exists():
        return None
    return list(json.loads(state.read_text()).get("charter", []))


def risk_findings(
    changed: Sequence[str], classes: Mapping[str, Sequence[str]], charter: Sequence[str] | None
) -> list[Finding]:
    """FAIL per touched risk class the charter does not declare; WARN without a charter."""
    hits = {n: [p for p in changed if _matches(p, g)] for n, g in classes.items()}
    hits = {n: paths for n, paths in hits.items() if paths}
    if not hits:
        return [Finding("PASS", "risk-class", "no risk-class path changed")]
    if charter is None:
        names = ", ".join(hits)
        return [
            Finding("WARN", "risk-class", f"no run charter; risk classes not checked ({names})")
        ]
    return [
        Finding("PASS", "risk-class", f"{name} declared in the run charter")
        if name in charter
        else Finding(
            "FAIL",
            "risk-class",
            f"{name} not declared in the run charter ({', '.join(paths)})",
        )
        for name, paths in hits.items()
    ]


def split_z(output: str) -> list[str]:
    """Split NUL-separated output of a `-z` command; paths may contain spaces."""
    return [p for p in output.split("\0") if p]


def _git(*args: str) -> str:
    proc = subprocess.run(["git", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607  # nosec B603 B607 (fixed git argv, no shell)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def _show(ref: str, path: str) -> str:
    try:
        return _git("show", f"{ref}:{path}")
    except RuntimeError:
        return ""  # the file does not exist on that side


def resolve_work(current: str, item: str, work: str = "") -> str:
    """Work branch: ``--work`` if given, else the current branch minus ``wi/`` and ``/<ID>``
    (``/703`` for item ``#703``)."""
    name = work or current
    tail = f"/{_ids().branch_segment(item)}"
    if name.startswith("wi/") and name.endswith(tail):
        return name[len("wi/") : -len(tail)]
    return name


def run(
    item: str,
    work: str,
    owned: Sequence[str],
    hotspots: Sequence[str] = (),
    allow_framework: bool = False,
    *,
    also: Sequence[str] = (),
) -> list[Finding]:
    branch = _ids().item_branch(work, item)
    base = _git("merge-base", work, branch).strip()
    rng = f"{base}..{branch}"
    changed = split_z(_git("diff", "--name-only", "-z", base, branch))
    added = split_z(_git("diff", "--name-only", "-z", "--diff-filter=A", base, branch))
    subjects = _git("log", "--no-merges", "--format=%s", rng).splitlines()
    ahead = int(_git("rev-list", "--count", f"{work}..{branch}").strip())
    lists = [p for p in changed if p.startswith(ALLOWLISTS) and p.endswith(".toml")]
    totals = {
        p: (allowlist_total(_show(work, p)), allowlist_total(_show(branch, p))) for p in lists
    }
    framework = {
        p: (
            allowlist_total(_show(work, p)) - allowlist_total(_show(work, p), skip="framework"),
            allowlist_total(_show(branch, p)) - allowlist_total(_show(branch, p), skip="framework"),
        )
        for p in lists
    }
    lines = added_lines(_git("diff", "-U0", base, branch, "--", "*.py"))
    frozen = load_frozen(_show(work, FROZEN_ADRS) or _show(branch, FROZEN_ADRS))
    adr_diff = changed_hunks(_git("diff", "-U0", base, branch, "--", "docs/adr/*.md"))
    return [
        check_ahead(ahead),
        check_frozen_adrs(frozen, adr_diff),
        check_owned(changed, [*owned, *hotspots]),
        check_hotspots(changed, owned, hotspots),
        check_subjects(subjects, item, also),
        check_allowlists(totals, framework, allow_framework),
        check_audit(changed, added),
        *suppression_findings(lines),
        *definition_findings(lines),
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--item", required=True)
    parser.add_argument("--work", default="")
    parser.add_argument("--owned", nargs="*", default=[])
    parser.add_argument("--hotspots", nargs="*", default=[])
    parser.add_argument("--allow-framework-rows", action="store_true")
    parser.add_argument("--issue", type=int, default=0)
    parser.add_argument("--run", default="", help="orchestrator run name (or env ORCH_RUN)")
    args = parser.parse_args(argv)
    ids = _ids()
    try:
        item = ids.item_key(args.item)
    except ValueError as exc:
        print(f"FAIL item: {exc}")
        return 1
    also = (f"#{args.issue}",) if args.issue and ids.issue_number(item) != args.issue else ()
    try:
        current = args.work or _git("rev-parse", "--abbrev-ref", "HEAD").strip()
        work = resolve_work(current, item)
        findings = run(item, work, args.owned, args.hotspots, args.allow_framework_rows, also=also)
        if args.issue:
            findings += issue_findings(args.issue, work, item)
        else:
            branch = ids.item_branch(work, item)
            base = _git("merge-base", work, branch).strip()
            changed = split_z(_git("diff", "--name-only", "-z", base, branch))
            added = split_z(_git("diff", "--name-only", "-z", "--diff-filter=A", base, branch))
            findings += impact_findings(impact_paths(changed, added), None)
        branch = ids.item_branch(work, item)
        base = _git("merge-base", work, branch).strip()
        changed = split_z(_git("diff", "--name-only", "-z", base, branch))
        charter = read_charter(args.run or os.environ.get("ORCH_RUN", ""))
        findings += risk_findings(changed, load_risk_classes(), charter)
    except RuntimeError as exc:
        print(f"FAIL git: {exc}")
        return 1
    for finding in findings:
        print(finding.line())
    rc = 1 if any(f.level == "FAIL" for f in findings) else 0
    print(f"TIER: {review_tier(rc, findings, changed)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
