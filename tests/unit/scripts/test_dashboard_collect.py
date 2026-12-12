"""Dashboard collector (T-PD02): pure builders over recorded API fixtures."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "tests/fixtures/dashboard"
_spec = importlib.util.spec_from_file_location("collect", ROOT / "scripts/dashboard/collect.py")
assert _spec is not None and _spec.loader is not None
col = importlib.util.module_from_spec(_spec)
sys.modules["collect"] = col
_spec.loader.exec_module(col)

REPO = "mtkublin/rising-dough"
TODAY = dt.date(2027, 1, 9)
QUERIES = tomllib.loads((ROOT / "scripts/dashboard/queries.toml").read_text())


def fixture(name: str) -> Any:
    return json.loads((FIX / name).read_text())


def test_counts_exact_values_and_urls() -> None:
    result = col.counts(fixture("search_totals.json"), QUERIES["counts"], REPO)["items"]
    assert {k: v["count"] for k, v in result.items()} == fixture("search_totals.json")
    assert result["ideation_features"]["url"] == (
        "https://github.com/mtkublin/rising-dough/issues"
        "?q=is%3Aissue%20is%3Aopen%20type%3AFeature%20label%3Aideation"
    )
    assert result["maintenance"]["url"].endswith("label%3Aplan%3Amaintenance")
    assert result["triage_bugs"]["query"] == "is:issue is:open type:Bug label:needs-triage"


def test_queries_cover_every_count() -> None:
    assert set(QUERIES["counts"]) == set(fixture("search_totals.json"))


def test_milestones_order_features_and_slip() -> None:
    items = col.milestones(fixture("milestones.json"), fixture("features.json"), TODAY)["items"]
    assert [m["title"] for m in items] == ["3.8.1 Licensing", "3.9.0 Guide", "Backlog ideas"]
    first = items[0]
    assert (first["due"], first["open"], first["closed"]) == ("2027-01-10", 2, 6)
    assert [(f["number"], f["title"]) for f in first["features"]] == [
        (630, "Licensing"),
        (631, "Licence text"),
    ]
    assert first["slip"] is False  # due in 1 day but 2/8 = 25 % open, not over
    assert items[1]["slip"] is False  # 1/4 open and due in 23 days
    assert items[2]["due"] is None
    assert items[2]["slip"] is False  # no due date, never slips


@pytest.mark.parametrize(
    ("days", "open_n", "closed_n", "expected"),
    [
        (7, 3, 9, False),  # 25 % open exactly
        (7, 4, 11, True),  # just over 25 %
        (8, 4, 11, False),  # over 25 % but due in 8 days
        (7, 1, 0, True),  # all open, on the 7-day edge
        (0, 5, 5, True),
        (-3, 5, 5, True),  # overdue
        (-3, 0, 5, False),  # overdue but complete
        (1, 0, 0, False),  # empty milestone
    ],
)
def test_slip_boundaries(days: int, open_n: int, closed_n: int, expected: bool) -> None:
    assert col.slip(TODAY + dt.timedelta(days=days), open_n, closed_n, TODAY) is expected


def test_waiting_lines_and_due_state() -> None:
    items = col.waiting(fixture("waiting_issues.json"), TODAY, ["v3.8.0", "v3.7.1"])["items"]
    got = [(i["number"], i["line"], i["due"]) for i in items]
    assert got == [
        (650, "Not before: 2027-01-09", True),
        (660, "Waits for: operator decision", False),
        (670, "Not before: next release after v3.7.1", True),
        (680, "(no Not before / Waits for line)", False),
        (700, "Not before: 2027-03-01", False),
    ]
    assert items[0]["url"] == "https://github.com/mtkublin/rising-dough/issues/650"


def test_waiting_release_not_due_without_newer_tag() -> None:
    items = col.waiting(fixture("waiting_issues.json"), TODAY, ["v3.7.1"])["items"]
    assert {i["number"]: i["due"] for i in items}[670] is False


def test_section_reports_unavailable_on_failure() -> None:
    def boom() -> dict[str, Any]:
        raise RuntimeError("gh down")

    assert col.section(boom) == {"unavailable": True, "error": "gh down"}


def test_main_writes_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    totals = fixture("search_totals.json")

    def fake_gh(*args: str) -> str:
        if args[0] == "api" and args[1].startswith("repos/"):
            return json.dumps(fixture("milestones.json"))
        if args[0] == "api":
            return json.dumps({"total_count": 7})
        if args[:2] == ("issue", "list") and "--label" in args:
            return json.dumps(fixture("waiting_issues.json"))
        if args[:2] == ("issue", "list"):
            return json.dumps(fixture("features.json"))
        if args[0] == "release":
            return "v3.8.0\nv3.7.1\n"
        raise AssertionError(args)

    monkeypatch.setattr(col, "gh", fake_gh)
    out = tmp_path / "dashboard.json"
    assert col.main(["--out", str(out)]) == 0
    data = json.loads(out.read_text())
    assert set(data) == {
        "generated_at",
        "milestones",
        "counts",
        "waiting",
        "release",
        "prs",
        "stuck",
        "health",
        "guard_debt",
    }
    assert set(data["counts"]["items"]) == set(totals)
    assert all(v["count"] == 7 for v in data["counts"]["items"].values())
    assert len(data["milestones"]["items"]) == 3
    assert len(data["waiting"]["items"]) == 5
