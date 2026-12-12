"""Dashboard collector (T-PD03): release, PRs, stuck work, health and guard debt over fixtures."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "tests/fixtures/dashboard"
_spec = importlib.util.spec_from_file_location("collect_ops", ROOT / "scripts/dashboard/collect.py")
assert _spec is not None and _spec.loader is not None
col = importlib.util.module_from_spec(_spec)
sys.modules["collect_ops"] = col
_spec.loader.exec_module(col)

REPO = "mtkublin/rising-dough"
TODAY = dt.date(2027, 1, 9)
TAG_DATE = dt.date(2026, 12, 12)


def fixture(name: str) -> Any:
    return json.loads((FIX / name).read_text())


def test_release_exact_values() -> None:
    items = col.release(
        fixture("deploy_status.json"),
        "v3.7.1",
        TAG_DATE,
        {"c640", "c641"},
        fixture("merged_prs.json"),
        repo=REPO,
    )["items"]
    assert items["prod_version"] == "v3.7.1"
    assert items["prod_state"] == "ok"
    assert items["status_url"] == "https://budget.rising-dough.eu/.well-known/bp-deploy-status.json"
    assert items["latest_tag"] == "v3.7.1"
    assert items["tag_url"] == "https://github.com/mtkublin/rising-dough/releases/tag/v3.7.1"
    assert items[
        "merged_since_tag"
    ] == [  # the PR inside the tag and one without a merge commit: out
        {
            "number": 640,
            "title": "second after",
            "url": "https://github.com/mtkublin/rising-dough/pull/640",
        },
        {
            "number": 641,
            "title": "after the tag",
            "url": "https://github.com/mtkublin/rising-dough/pull/641",
        },
    ]
    assert items["merged_url"] == (
        "https://github.com/mtkublin/rising-dough/pulls"
        "?q=is%3Apr%20is%3Amerged%20base%3Amain%20merged%3A%3E%3D2026-12-12"
    )


def test_release_without_status_keeps_the_rest() -> None:
    items = col.release(None, "v3.7.1", TAG_DATE, set(), [], repo=REPO)["items"]
    assert (items["prod_version"], items["prod_state"]) == (None, "unavailable")
    assert items["merged_since_tag"] == []


def test_prs_checks_and_ready_flag() -> None:
    items = col.prs(fixture("open_prs.json"))["items"]
    assert [(p["number"], p["checks"], p["draft"], p["ready"]) for p in items] == [
        (10, "SUCCESS", True, False),  # green but draft: not ready
        (11, "FAILURE", False, False),
        (12, "SUCCESS", False, True),
        (13, "PENDING", False, False),
        (14, "NONE", False, False),
    ]
    assert items[2]["title"] == "green"
    assert items[2]["url"] == "https://github.com/mtkublin/rising-dough/pull/12"


def test_stuck_stale_boundary_and_dor() -> None:
    dor = {22: ["missing field: acceptance"], 23: []}
    items = col.stuck(fixture("stuck_issues.json"), dor, TODAY)["items"]
    assert items["stale_in_progress"] == [  # 3 days is stale, 2 days is not
        {
            "number": 20,
            "title": "stale exactly 3 days",
            "url": "https://github.com/mtkublin/rising-dough/issues/20",
            "updated": "2027-01-06",
        }
    ]
    assert items["todo_failing_dor"] == [
        {
            "number": 22,
            "title": "todo failing",
            "url": "https://github.com/mtkublin/rising-dough/issues/22",
            "problems": ["missing field: acceptance"],
        }
    ]


def test_health_rows_and_missing_runs() -> None:
    ci = {"conclusion": "success", "createdAt": "2026-12-12T07:41:57Z", "url": "https://x/1"}
    rel = {"databaseId": 9, "conclusion": "failure", "createdAt": "2026-12-11T10:00:00Z"}
    drill = col.drill_run({**rel, "url": "https://x/9"}, fixture("release_jobs.json"))
    assert drill["conclusion"] == "failure"  # one failed drill job outweighs a green one
    items = col.health({"ci": ci, "drill": drill})["items"]
    assert items == [
        {
            "name": "ci",
            "label": "CI on main",
            "conclusion": "success",
            "date": "2026-12-12",
            "url": "https://x/1",
        },
        {"name": "e2e", "label": "e2e (weekly)", "conclusion": None, "date": None, "url": None},
        {
            "name": "drill",
            "label": "Release drill",
            "conclusion": "failure",
            "date": "2026-12-11",
            "url": "https://x/9",
        },
    ]


def test_drill_run_without_drill_job_has_empty_conclusion() -> None:
    run = col.drill_run({"createdAt": "2026-12-11T10:00:00Z"}, [{"name": "guard"}])
    assert run["conclusion"] == ""
    assert col.health({"drill": run})["items"][2]["conclusion"] is None


OLD = (
    '[[entry]]\npath = "a"\ncount = 3\n\n[[entry]]\npath = "b"\ncount = 1\n\n'
    '[[permanent]]\npath = "c"\ncount = 9\nreason = "kept"\n'
)
NEW = (
    'guard = "g"\n\n[[entry]]\npath = "a"\ncount = 5\n\n'
    '[[framework]]\npath = "d"\ncount = 7\nreason = "fw"\n'
)


def test_guard_debt_sums_entry_counts_and_delta() -> None:
    now, before = col.allowlist_entries([OLD, NEW]), col.allowlist_entries([OLD])
    assert (now, before) == (9, 4)  # permanent and framework rows are not debt
    assert col.guard_debt(now, before, REPO) == {
        "items": {
            "entries": 9,
            "delta_7d": 5,
            "url": "https://github.com/mtkublin/rising-dough/tree/main/tests/architecture/allowlists",
        }
    }
    assert col.guard_debt(1, 4, REPO)["items"]["delta_7d"] == -3
    assert col.guard_debt(1, None, REPO)["items"]["delta_7d"] is None


def test_every_source_failing_still_writes_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(*args: str) -> str:
        raise RuntimeError("gh down")

    monkeypatch.setattr(col, "gh", down)
    out = tmp_path / "dashboard.json"
    assert col.main(["--out", str(out)]) == 0
    data = json.loads(out.read_text())
    for name in ("release", "prs", "stuck", "health"):
        assert data[name] == {"unavailable": True, "error": "gh down"}
    assert "entries" in data["guard_debt"]["items"]  # the local source does not need gh
