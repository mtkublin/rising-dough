"""Dashboard collector (T-PD02, ADR-0185 section 4): issue sections as one JSON file.

Sections: ``milestones``, ``counts``, ``waiting``. Each is an object that may instead be
``{"unavailable": true, "error": "..."}``; T-PD03 adds more sections to the same file.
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
import subprocess  # nosec B404
import sys
import tomllib
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import quote

from budget_planner import clock

DEFAULT_REPO = "mtkublin/rising-dough"
QUERIES_PATH = Path(__file__).resolve().parent / "queries.toml"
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

    data = {
        "generated_at": now.isoformat(),
        "milestones": section(build_milestones),
        "counts": section(build_counts),
        "waiting": section(build_waiting),
    }
    args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
