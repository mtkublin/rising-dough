"""pr-green: the only definition of "green" for a sha (T-OR10, #210).

PASS (exit 0) only when every check run on the sha has concluded, every required
check succeeded, and every advisory check succeeded or is waived with a reason.
An advisory check that succeeded on the base sha and is red on the head fails
regardless of any waiver. Required checks come from GitHub (rulesets and branch
protection of the PR base); ``--required`` overrides them (tests).

Output (max 10 lines): ``PR-GREEN: PASS|FAIL|PENDING <sha8>`` then the failing or
pending check names, truncated with ``+N more``.

Usage: pr_green.py <sha> [--repo o/r] [--pr N] [--base <sha>] [--base-branch main]
                         [--required NAME ...] [--waivers waivers.toml]
Waiver file: ``[[waiver]]`` tables with ``check`` and ``reason``; no reason = invalid.
"""

from __future__ import annotations

import argparse
import json
import subprocess  # nosec B404
import sys
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

MAX_LINES = 10
_GOOD = frozenset({"success", "neutral", "skipped"})

Runner = Callable[[Sequence[str]], str]
CheckRun = Mapping[str, object]


class GhError(RuntimeError):
    """A gh call failed."""


@dataclass(frozen=True)
class Waivers:
    reasons: Mapping[str, str]
    invalid: tuple[str, ...]


@dataclass(frozen=True)
class Verdict:
    lines: list[str]
    exit_code: int


def gh_runner(args: Sequence[str]) -> str:
    """The only place that shells out to gh."""
    proc = subprocess.run(  # noqa: S603  # nosec B603  # fixed argv, no shell
        ["gh", *args],  # noqa: S607  # nosec B607  # gh from PATH, as in the other CI scripts
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise GhError(proc.stderr.strip() or f"gh {' '.join(args)} failed")
    return proc.stdout


def _json_documents(text: str) -> list[object]:
    """One or more concatenated JSON documents (gh --paginate)."""
    decoder = json.JSONDecoder()
    docs: list[object] = []
    pos = 0
    while pos < len(text):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text):
            break
        doc, pos = decoder.raw_decode(text, pos)
        docs.append(doc)
    return docs


def parse_check_runs(text: str) -> list[CheckRun]:
    runs: list[CheckRun] = []
    for doc in _json_documents(text):
        if isinstance(doc, dict):
            runs.extend(r for r in doc.get("check_runs", []) if isinstance(r, dict))
    return runs


def required_from_rules(text: str) -> list[str]:
    """Required status-check contexts from `rules/branches/{branch}` JSON."""
    names: list[str] = []
    for doc in _json_documents(text):
        for rule in doc if isinstance(doc, list) else []:
            if isinstance(rule, dict) and rule.get("type") == "required_status_checks":
                params = rule.get("parameters") or {}
                for entry in params.get("required_status_checks", []):
                    names.append(str(entry["context"]))
    return names


def required_from_protection(text: str) -> list[str]:
    """Contexts from `branches/{b}/protection/required_status_checks` JSON."""
    names: list[str] = []
    for doc in _json_documents(text):
        if isinstance(doc, dict):
            names.extend(str(c) for c in doc.get("contexts", []))
            names.extend(str(c["context"]) for c in doc.get("checks", []))
    return names


def load_waivers(path: Path) -> Waivers:
    data = tomllib.loads(path.read_text())
    reasons: dict[str, str] = {}
    invalid: list[str] = []
    for row in data.get("waiver", []):
        name = str(row.get("check", ""))
        reason = str(row.get("reason", "")).strip()
        if name and reason:
            reasons[name] = reason
        else:
            invalid.append(name or "<unnamed>")
    return Waivers(reasons, tuple(invalid))


def _latest(runs: Sequence[CheckRun]) -> dict[str, CheckRun]:
    """Latest run per check name (a rerun supersedes the earlier run)."""
    by_name: dict[str, CheckRun] = {}
    for run in runs:
        name = str(run["name"])
        previous = by_name.get(name)
        if previous is None or int(str(run.get("id", 0))) >= int(str(previous.get("id", 0))):
            by_name[name] = run
    return by_name


def _done(run: CheckRun) -> bool:
    return run.get("status") == "completed"


def _ok(run: CheckRun) -> bool:
    return _done(run) and run.get("conclusion") in _GOOD


def _classify(
    name: str, run: CheckRun, is_required: bool, regressed: bool, waivers: Waivers
) -> tuple[str, str]:
    """(kind, line) for a concluded, unsuccessful check."""
    conclusion = run.get("conclusion")
    if is_required:
        return "failed", f"required failed: {name} ({conclusion})"
    if regressed:
        return "failed", f"regressed since base: {name}"
    if name in waivers.reasons:
        return "waived", f"waived: {name}: {waivers.reasons[name]}"
    return "failed", f"advisory failed: {name} ({conclusion})"


def decide(
    sha: str,
    runs: Sequence[CheckRun],
    required: Sequence[str],
    waivers: Waivers,
    base_runs: Sequence[CheckRun] | None,
) -> Verdict:
    head = _latest(runs)
    base = _latest(base_runs) if base_runs is not None else {}
    failed: list[str] = []
    pending: list[str] = []
    notes: list[str] = []
    waived: list[str] = []

    pending.extend(f"pending: {n} (no run yet)" for n in required if n not in head)
    for name, run in head.items():
        if not _done(run):
            pending.append(f"pending: {name}")
        elif not _ok(run):
            regressed = name in base and _ok(base[name])
            kind, text = _classify(name, run, name in required, regressed, waivers)
            (waived if kind == "waived" else failed).append(text)
    failed.sort(key=lambda s: (not s.startswith("required"), s))
    notes.extend(f"invalid waiver (no reason): {n}" for n in waivers.invalid if failed)

    if failed:
        word, detail = "FAIL", failed + pending + notes
    elif pending:
        word, detail = "PENDING", pending
    else:
        word, detail = "PASS", waived
    if len(detail) > MAX_LINES - 1:
        shown = MAX_LINES - 2
        detail = [*detail[:shown], f"+{len(detail) - shown} more"]
    return Verdict([f"PR-GREEN: {word} {sha[:8]}", *detail], 0 if word == "PASS" else 1)


def _fetch_runs(runner: Runner, repo: str, sha: str) -> list[CheckRun]:
    return parse_check_runs(
        runner(["api", "--paginate", f"repos/{repo}/commits/{sha}/check-runs?per_page=100"])
    )


def _discover_required(runner: Runner, repo: str, branch: str) -> list[str]:
    sources = (
        (f"repos/{repo}/rules/branches/{branch}", required_from_rules),
        (
            f"repos/{repo}/branches/{branch}/protection/required_status_checks",
            required_from_protection,
        ),
    )
    names: list[str] = []
    errors: list[str] = []
    for path, parse in sources:
        try:
            names += parse(runner(["api", path]))
        except GhError as exc:  # unprotected branch or no admin rights: the other source decides
            errors.append(str(exc))
    if len(errors) == len(sources):
        raise GhError(f"required checks unreadable: {errors[0]}")
    return sorted(set(names))


def main(argv: Sequence[str] | None = None, runner: Runner = gh_runner) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    ap.add_argument("sha")
    ap.add_argument("--repo", help="owner/name (default: the current gh repo)")
    ap.add_argument("--pr", type=int)
    ap.add_argument("--base", help="base sha for the regression rule")
    ap.add_argument("--base-branch", default="main")
    ap.add_argument("--required", action="append", help="required check name (repeatable)")
    ap.add_argument("--waivers", type=Path)
    args = ap.parse_args(argv)

    try:
        repo = (
            args.repo
            or runner(["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"]).strip()
        )
        branch, base_sha = args.base_branch, args.base
        if args.pr is not None:
            pull = json.loads(runner(["api", f"repos/{repo}/pulls/{args.pr}"]))
            branch = pull["base"]["ref"]
            if base_sha is None:
                cmp = json.loads(
                    runner(["api", f"repos/{repo}/compare/{pull['base']['sha']}...{args.sha}"])
                )
                base_sha = cmp["merge_base_commit"]["sha"]
        required = (
            list(args.required)
            if args.required is not None
            else _discover_required(runner, repo, branch)
        )
        runs = _fetch_runs(runner, repo, args.sha)
        base_runs = _fetch_runs(runner, repo, base_sha) if base_sha else None
        waivers = load_waivers(args.waivers) if args.waivers else Waivers({}, ())
    except (GhError, OSError, ValueError, KeyError) as exc:
        print(f"PR-GREEN: FAIL {args.sha[:8]}\ncannot decide: {exc}")
        return 1

    verdict = decide(args.sha, runs, required, waivers, base_runs)
    print("\n".join(verdict.lines))
    return verdict.exit_code


if __name__ == "__main__":
    sys.exit(main())
