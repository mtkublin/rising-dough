"""Feedback triage (T-MT73): report links, body edit, status mirror. Pure functions, no gh."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "feedback_triage", ROOT / "scripts/issues/feedback_triage.py"
)
assert _spec is not None and _spec.loader is not None
ft = importlib.util.module_from_spec(_spec)
sys.modules["feedback_triage"] = ft
_spec.loader.exec_module(ft)

TASK_BODY = """### Why

Fix it.

### Docs impact

none

### Links

_No response_
"""


def work(number: int, state: str = "open", reason: str = "", status: str = "todo") -> object:
    return ft.Work(number=number, state=state, reason=reason, status=status)


def test_parse_reports_reads_every_reports_line_once() -> None:
    body = "Why\n\nReports: #615, #619\n- Reports: #615 and #620\nnot Reports: here #1"
    assert ft.parse_reports(body) == (615, 619, 620)
    assert ft.parse_reports("Closes #615") == ()


def test_add_reports_fills_an_empty_links_section() -> None:
    new = ft.add_reports(TASK_BODY, 615)
    assert new.endswith("### Links\n\nReports: #615\n")
    assert ft.add_reports(new, 615) == new


def test_add_reports_opens_a_filled_links_section() -> None:
    body = "### Why\n\nx\n\n### Links\n\nADR-0182\n"
    assert ft.add_reports(body, 615) == "### Why\n\nx\n\n### Links\n\nReports: #615\n\nADR-0182\n"


def test_add_reports_grows_the_existing_line() -> None:
    assert ft.add_reports("a\nReports: #615\nb", 619) == "a\nReports: #615, #619\nb"
    assert ft.add_reports("a\nReports:\nb", 619) == "a\nReports: #619\nb"


def test_add_reports_appends_without_a_links_section() -> None:
    assert ft.add_reports("Free text.\n", 620) == "Free text.\n\nReports: #620\n"


def test_mirror_target_none_without_links() -> None:
    assert ft.mirror_target([]) is None


def test_mirror_target_open_work() -> None:
    assert ft.mirror_target([work(1, status="backlog")]) == ft.Target(status="todo")
    assert ft.mirror_target([work(1), work(2, status="in-review")]) == ft.Target(
        status="in-progress"
    )
    # A closed item does not hold the report back while another is still open.
    closed = work(1, "closed", "completed", "done")
    assert ft.mirror_target([closed, work(2, status="todo")]) == ft.Target(status="todo")


def test_mirror_target_all_closed() -> None:
    done = work(1, "closed", "completed", "done")
    dropped = work(2, "closed", "not_planned", "")
    assert ft.mirror_target([done, dropped]) == ft.Target(close="completed")
    assert ft.mirror_target([dropped]) == ft.Target(close="not_planned")


def test_mirror_argvs_sets_status_once() -> None:
    report = work(615, status="backlog")
    assert ft.mirror_argvs(report, ft.Target(status="todo"), "o/r") == [
        ["api", "--method", "PATCH", "repos/o/r/issues/615", "-f", "status=Todo"]
    ]
    assert ft.mirror_argvs(work(615, status="todo"), ft.Target(status="todo"), "o/r") == []
    assert ft.mirror_argvs(report, None, "o/r") == []


def test_mirror_argvs_closes_and_reopens() -> None:
    report = work(615, status="in-progress")
    assert ft.mirror_argvs(report, ft.Target(close="not_planned"), "o/r") == [
        ["issue", "close", "615", "--repo", "o/r", "--reason", "not planned"]
    ]
    done = work(615, "closed", "completed", "done")
    assert ft.mirror_argvs(done, ft.Target(close="completed"), "o/r") == []
    assert ft.mirror_argvs(done, ft.Target(status="in-progress"), "o/r") == [
        ["issue", "reopen", "615", "--repo", "o/r"],
        ["api", "--method", "PATCH", "repos/o/r/issues/615", "-f", "status=In progress"],
    ]


def test_inbox_row_shows_triage_state_locations_and_links() -> None:
    issue = {
        "number": 620,
        "title": "Filter section",
        "state": "open",
        "type": {"name": "Bug"},
        "status": {"id": 2, "category": "backlog"},
        "labels": [
            {"name": "user-report"},
            {"name": "needs-triage"},
            {"name": "area:ledger.actual"},
        ],
    }
    row = ft.inbox_row(issue, [])
    assert row.split() == ["#620", "Bug", "TRIAGE", "ledger.actual", "-", "Filter", "section"]
    issue["labels"] = [{"name": "user-report"}, {"name": "area:today"}]
    issue["status"] = {"id": 3, "category": "planned"}
    assert ft.inbox_row(issue, [630, 631]).split()[2:5] == ["todo", "today", "#630,#631"]


def test_derived_area_takes_the_view() -> None:
    assert ft.derived_area(["user-report", "area:ledger.actual"]) == "area:ledger"
    assert ft.derived_area(["area:today"]) == "area:today"
    assert ft.derived_area(["user-report"]) == ""


def test_triage_comment_lists_work() -> None:
    assert ft.triage_comment([630, 631]) == (
        "<!-- feedback-triage -->\n"
        "Triaged: tracked in #630, #631. The status of this report follows that work."
    )


def test_to_announce_covers_spawned_work() -> None:
    assert ft.to_announce([640], [640, 641], untriaged=True) == [640]
    assert ft.to_announce([], [634], untriaged=True) == [634]
    assert ft.to_announce([], [634], untriaged=False) == []
