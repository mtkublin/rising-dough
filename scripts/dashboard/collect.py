"""Dashboard collector (T-PD02, ADR-0185 section 4): issue sections as one JSON file.

Sections: ``milestones``, ``counts``, ``waiting`` (T-PD02); ``release``, ``prs``, ``stuck``,
``health``, ``guard_debt`` (T-PD03). Each is an object that may instead be
``{"unavailable": true, "error": "..."}``.
The builders are pure (``today`` is an argument); ``gh``, the clock and the file
write live in ``main``.
The wait line and its due logic are the code ``due_dates.py`` uses (``check_issue.parse_wait``).

Usage: collect.py --out PATH [--repo mtkublin/rising-dough]
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import re
import subprocess  # nosec B404
import sys
import tomllib
import urllib.request
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import quote

from budget_planner import clock

DEFAULT_REPO = "mtkublin/rising-dough"
QUERIES_PATH = Path(__file__).resolve().parent / "queries.toml"
STATUS_URL = "https://budget.rising-dough.eu/.well-known/bp-deploy-status.json"
STALE_DAYS = 3  # In progress with no update for this many days (or more) is stuck
STATUS_IN_PROGRESS, STATUS_TODO = 4, 3  # native issue status ids (check_issue.STATUSES)
ALLOWLIST_GLOB = "tests/architecture/allowlists/*.toml"
FAILED = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}
OK = {"SUCCESS", "NEUTRAL", "SKIPPED"}
SLIP_DAYS = 7  # slip when due within this many days (overdue included)
# and strictly more than a quarter of the milestone is still open (open * 4 > total)


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


due_dates = _load("due_dates", Path(__file__).resolve().parents[1] / "issues" / "due_dates.py")


def search_url(repo: str, query: str) -> str:
    return f"https://github.com/{repo}/issues?q={quote(query, safe='')}"


def slip(due: dt.date, open_n: int, closed_n: int, today: dt.date) -> bool:
    """Due within 7 days (overdue included) and over 25 % of the milestone still open."""
    total = open_n + closed_n
    if total == 0:
        return False
    return (due - today).days <= SLIP_DAYS and open_n * 4 > total


def milestones(
    raw: Sequence[Mapping[str, Any]], features: Sequence[Mapping[str, Any]], today: dt.date
) -> dict[str, Any]:
    """Open milestones, soonest due first; milestones without a due date come last."""
    by_title: dict[str, list[dict[str, Any]]] = {}
    for f in sorted(features, key=lambda x: int(x["number"])):
        ms = f.get("milestone") or {}
        if ms.get("title"):
            by_title.setdefault(ms["title"], []).append(
                {"number": int(f["number"]), "title": f["title"], "url": f.get("url", "")}
            )
    items: list[dict[str, Any]] = []
    for m in raw:
        due_on = m.get("due_on")
        due = dt.date.fromisoformat(str(due_on)[:10]) if due_on else None
        open_n, closed_n = int(m["open_issues"]), int(m["closed_issues"])
        items.append(
            {
                "title": m["title"],
                "due": due.isoformat() if due else None,
                "open": open_n,
                "closed": closed_n,
                "features": by_title.get(m["title"], []),
                "slip": slip(due, open_n, closed_n, today) if due else False,
            }
        )
    items.sort(key=lambda i: (i["due"] is None, i["due"] or "", i["title"]))
    return {"items": items}


def counts(
    totals: Mapping[str, int], queries: Mapping[str, Mapping[str, str]], repo: str
) -> dict[str, Any]:
    return {
        "items": {
            key: {
                "label": q["label"],
                "count": int(totals[key]),
                "query": q["query"],
                "url": search_url(repo, q["query"]),
            }
            for key, q in queries.items()
        }
    }


def waiting(
    issues: Sequence[Mapping[str, Any]], today: dt.date, releases: Sequence[str]
) -> dict[str, Any]:
    result = due_dates.plan([dict(i) for i in issues], today, releases)
    items = sorted([*result.due, *result.waiting], key=lambda i: i.number)
    return {
        "items": [
            {"number": i.number, "title": i.title, "url": i.url, "line": i.line, "due": i.due}
            for i in items
        ]
    }


def release(
    status: Mapping[str, Any] | None,
    tag: str,
    since: dt.date,
    commits: Collection[str],
    merged: Sequence[Mapping[str, Any]],
    *,
    repo: str,
) -> dict[str, Any]:
    """Prod version (the ``vX.Y.Z`` in ``desired_ref``), latest tag, PRs merged after it.

    ``status`` is None when the deploy-status endpoint was unreachable (prod_state "unavailable").
    ``commits`` are the shas on main after the tag; a merged PR counts when its
    ``mergeCommit.oid`` is among them. ``since`` (the tag date) only shapes ``merged_url``.
    """
    found = re.search(r"v\d+\.\d+\.\d+", str((status or {}).get("desired_ref", "")))
    after = [
        {"number": int(p["number"]), "title": p["title"], "url": p["url"]}
        for p in sorted(merged, key=lambda p: int(p["number"]))
        if (p.get("mergeCommit") or {}).get("oid") in commits
    ]
    query = f"is:pr is:merged base:main merged:>={since.isoformat()}"
    return {
        "items": {
            "prod_version": found.group(0) if found else None,
            "prod_state": str(status["state"]) if status else "unavailable",
            "status_url": STATUS_URL,
            "latest_tag": tag,
            "tag_url": f"https://github.com/{repo}/releases/tag/{tag}",
            "merged_since_tag": after,
            "merged_url": f"https://github.com/{repo}/pulls?q={quote(query, safe='')}",
        }
    }


def rollup_state(rollup: Sequence[Mapping[str, Any]]) -> str:
    """SUCCESS | FAILURE | PENDING | NONE over a ``statusCheckRollup`` (check runs and statuses)."""
    if not rollup:
        return "NONE"
    states = []
    for c in rollup:
        done = c.get("status", "COMPLETED") == "COMPLETED"  # StatusContext has no status
        value = str(c.get("conclusion") or c.get("state") or "") if done else "PENDING"
        states.append(value or "PENDING")
    if any(v in FAILED for v in states):
        return "FAILURE"
    return "SUCCESS" if all(v in OK for v in states) else "PENDING"


def prs(raw: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    items = []
    for p in sorted(raw, key=lambda p: int(p["number"])):
        checks = rollup_state(p.get("statusCheckRollup") or [])
        draft = bool(p["isDraft"])
        items.append(
            {
                "number": int(p["number"]),
                "title": p["title"],
                "url": p["url"],
                "draft": draft,
                "checks": checks,
                "ready": checks == "SUCCESS" and not draft,
            }
        )
    return {"items": items}


def stuck(
    issues: Sequence[Mapping[str, Any]], dor: Mapping[int, Sequence[str]], today: dt.date
) -> dict[str, Any]:
    """In progress untouched for ``STALE_DAYS`` days; Todo issues with DoR problems.

    ``issues`` are REST issue objects (``status.id``, ``updated_at``); ``dor`` maps a Todo
    issue number to its ``check_issue`` problems (empty = passes).
    """
    stale, failing = [], []
    for i in sorted(issues, key=lambda i: int(i["number"])):
        sid = (i.get("status") or {}).get("id")
        base = {"number": int(i["number"]), "title": i["title"], "url": i["html_url"]}
        if sid == STATUS_IN_PROGRESS:
            updated = dt.date.fromisoformat(str(i["updated_at"])[:10])
            if (today - updated).days >= STALE_DAYS:
                stale.append({**base, "updated": updated.isoformat()})
        elif sid == STATUS_TODO and dor.get(int(i["number"])):
            failing.append({**base, "problems": list(dor[int(i["number"])])})
    return {"items": {"stale_in_progress": stale, "todo_failing_dor": failing}}


HEALTH_LABELS = {"ci": "CI on main", "e2e": "e2e (weekly)", "drill": "Release drill"}


def health(runs: Mapping[str, Mapping[str, Any] | None]) -> dict[str, Any]:
    """Last run per signal; ``runs[name]`` is ``{conclusion, createdAt, url}`` or None."""
    items = []
    for name, label in HEALTH_LABELS.items():
        run = runs.get(name)
        items.append(
            {
                "name": name,
                "label": label,
                "conclusion": (run.get("conclusion") or None) if run else None,
                "date": str(run["createdAt"])[:10] if run else None,
                "url": run.get("url") if run else None,
            }
        )
    return {"items": items}


def drill_run(run: Mapping[str, Any], jobs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The release run narrowed to its drill job: failure beats success beats skipped."""
    drill = [j for j in jobs if str(j["name"]).startswith("upgrade drill")]
    seen = {str(j.get("conclusion") or "") for j in drill}
    conclusion = next((c for c in ("failure", "cancelled", "success", "skipped") if c in seen), "")
    return {**run, "conclusion": conclusion}


def allowlist_entries(texts: Sequence[str]) -> int:
    """Burn-down debt over allowlist TOML texts, as ``_ratchet.burn_down_count``.

    Sum of each ``[[entry]]`` table's ``count``; permanent/framework rows are excluded.
    """
    return sum(int(e["count"]) for t in texts for e in tomllib.loads(t).get("entry", []))


def guard_debt(now: int, before: int | None, repo: str) -> dict[str, Any]:
    return {
        "items": {
            "entries": now,
            "delta_7d": None if before is None else now - before,
            "url": f"https://github.com/{repo}/tree/main/tests/architecture/allowlists",
        }
    }


def section(build: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return build()
    except Exception as exc:  # one failing source must not drop the whole dashboard
        return {"unavailable": True, "error": str(exc)}


def gh(*args: str) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607  # nosec B603 B607 (fixed gh argv, no shell)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def _count(repo: str, query: str) -> int:
    out = gh(
        "api", "-X", "GET", "search/issues", "-f", f"q={query} repo:{repo}", "-F", "per_page=1"
    )
    return int(json.loads(out)["total_count"])


def _api_list(path: str) -> list[dict[str, Any]]:
    pages = json.loads(gh("api", "--paginate", "--slurp", path))
    return [i for page in pages for i in page]


def _last_run(repo: str, workflow: str, branch: str | None) -> dict[str, Any] | None:
    flag = ["--branch", branch] if branch else []
    out = gh(
        *("run", "list", "--repo", repo, "--workflow", workflow, *flag, "--limit", "1"),
        *("--json", "databaseId,conclusion,createdAt,url"),
    )
    runs = json.loads(out)
    return runs[0] if runs else None


def _git(root: Path, *args: str) -> str:
    argv = ["git", "-C", str(root), *args]
    proc = subprocess.run(argv, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603 (fixed git argv, no shell)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def _allowlists_before(root: Path, now: dt.datetime) -> int | None:
    """Entry count on the main commit 7 days ago, None when the history does not reach it."""
    cutoff = (now - dt.timedelta(days=7)).isoformat()
    for ref in ("origin/main", "main"):
        try:
            sha = _git(root, "rev-list", "-1", f"--before={cutoff}", ref).strip()
        except RuntimeError:
            continue
        if not sha:
            return None
        names = _git(root, "ls-tree", "--name-only", sha, "tests/architecture/allowlists/").split()
        texts = [_git(root, "show", f"{sha}:{n}") for n in names if n.endswith(".toml")]
        return allowlist_entries(texts)
    return None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--repo", default=DEFAULT_REPO)
    args = parser.parse_args(argv)
    repo: str = args.repo
    now = clock.utc_now()
    today = now.date()
    queries = tomllib.loads(QUERIES_PATH.read_text(encoding="utf-8"))

    def build_milestones() -> dict[str, Any]:
        raw = json.loads(gh("api", f"repos/{repo}/milestones?state=open&per_page=100"))
        feats = json.loads(
            gh(
                *("issue", "list", "--repo", repo, "--state", "open", "--search", "type:Feature"),
                *("--limit", "300", "--json", "number,title,url,milestone"),
            )
        )
        return milestones(raw, feats, today)

    def build_counts() -> dict[str, Any]:
        totals = {k: _count(repo, q["query"]) for k, q in queries["counts"].items()}
        return counts(totals, queries["counts"], repo)

    def build_waiting() -> dict[str, Any]:
        issues = json.loads(
            gh(
                *("issue", "list", "--repo", repo, "--state", "open", "--label", "waiting"),
                *("--limit", "200", "--json", "number,title,url,body"),
            )
        )
        tags = gh(
            *("release", "list", "--repo", repo, "--limit", "20"),
            *("--json", "tagName", "--jq", ".[].tagName"),
        )
        return waiting(issues, today, tags.split())

    def build_release() -> dict[str, Any]:
        latest = json.loads(
            gh(*("release", "list", "--repo", repo, "--limit", "1", "--json", "tagName"))
        )[0]["tagName"]
        try:
            with urllib.request.urlopen(STATUS_URL, timeout=15) as resp:  # nosec B310 (fixed https URL)
                status: dict[str, Any] | None = json.load(resp)
        except (OSError, ValueError):
            status = None  # prod_state reads "unavailable"; the rest of the section still builds
        when = gh("api", f"repos/{repo}/commits/{latest}", "--jq", ".commit.committer.date")
        since = dt.date.fromisoformat(when.strip()[:10])
        compare = gh("api", f"repos/{repo}/compare/{latest}...main", "--jq", "[.commits[].sha]")
        merged = json.loads(
            gh(
                *("pr", "list", "--repo", repo, "--state", "merged", "--base", "main"),
                *("--search", f"merged:>={since.isoformat()}", "--limit", "200"),
                *("--json", "number,title,url,mergeCommit"),
            )
        )
        return release(status, latest, since, set(json.loads(compare)), merged, repo=repo)

    def build_prs() -> dict[str, Any]:
        raw = json.loads(
            gh(
                *("pr", "list", "--repo", repo, "--state", "open", "--limit", "100"),
                *("--json", "number,title,url,isDraft,statusCheckRollup"),
            )
        )
        return prs(raw)

    def build_stuck() -> dict[str, Any]:
        issues = [
            i
            for i in _api_list(f"repos/{repo}/issues?state=open&per_page=100")
            if "pull_request" not in i
        ]
        todo = [
            int(i["number"]) for i in issues if (i.get("status") or {}).get("id") == STATUS_TODO
        ]
        check = due_dates.check_issue
        return stuck(issues, {n: check.run(n, repo, "", "") for n in todo}, today)

    def build_health() -> dict[str, Any]:
        runs: dict[str, dict[str, Any] | None] = {}
        for name, workflow in (("ci", "main-ci.yml"), ("e2e", "weekly.yml")):
            runs[name] = _last_run(repo, workflow, "main")
        rel = _last_run(repo, "release.yml", None)
        if rel:
            jobs = json.loads(
                gh("run", "view", str(rel["databaseId"]), "--repo", repo, "--json", "jobs")
            )["jobs"]
            runs["drill"] = drill_run(rel, jobs)
        return health(runs)

    def build_guard_debt() -> dict[str, Any]:
        root = Path(__file__).resolve().parents[2]
        texts = [p.read_text(encoding="utf-8") for p in sorted(root.glob(ALLOWLIST_GLOB))]
        return guard_debt(allowlist_entries(texts), _allowlists_before(root, now), repo)

    data = {
        "generated_at": now.isoformat(),
        "milestones": section(build_milestones),
        "counts": section(build_counts),
        "waiting": section(build_waiting),
        "release": section(build_release),
        "prs": section(build_prs),
        "stuck": section(build_stuck),
        "health": section(build_health),
        "guard_debt": section(build_guard_debt),
    }
    args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
