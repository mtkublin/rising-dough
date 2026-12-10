"""Feedback issue rendering, reporter marker and status mapping (T-FB12)."""

from __future__ import annotations

import pytest

from budget_planner.domain.feedback_issue import (
    IssueComment,
    IssueState,
    ReportInput,
    ReportMeta,
    path_without_query,
    render_issue,
    reporter_marker,
    user_note,
    user_status,
)

MARKER_42_K3Y = (
    "<!-- rd-reporter:ce2d7caed289663313ba19a67f407a6399386128229b71b5677998b370082fdb -->"
)

META = ReportMeta(
    report_id="r-1",
    submitted_at_utc="2026-11-20T14:03:12Z",
    view="ledger.actual",
    path="/ledger?tab=actual",
    app_version="2.14.0",
    theme="dark",
    viewport="1440x900@2",
    browser="Firefox/132",
    locale="en-GB",
    time_zone="Europe/Warsaw",
)


def test_marker_exact_and_key_dependent() -> None:
    assert reporter_marker(42, "k3y") == MARKER_42_K3Y
    assert reporter_marker("42", b"k3y") == MARKER_42_K3Y
    assert reporter_marker(42, "other") == (
        "<!-- rd-reporter:bbc9a7ab0cc314dd8dd6f16282b3d34f8fac7a02b517dc56d122002228b488a3 -->"
    )


def test_render_exact_body_with_snapshot() -> None:
    report = ReportInput(
        title="Total is off", location="ledger.planned", details="Line one\nLine two"
    )
    out = render_issue(report, META, MARKER_42_K3Y, "https://example.test/s/r-1.html")
    assert out.title == "Total is off"
    assert out.labels == ("user-report", "needs-triage", "area:ledger.planned")
    assert out.body == (
        "Line one\nLine two\n\n"
        "| field | value |\n"
        "| --- | --- |\n"
        "| where | ledger · planned (`ledger.planned`) |\n"
        "| view | `ledger.actual` |\n"
        "| path | `/ledger` |\n"
        "| location changed | yes |\n"
        "| app version | 2.14.0 |\n"
        "| theme | dark |\n"
        "| viewport | 1440x900@2 |\n"
        "| browser | Firefox/132 |\n"
        "| locale | en-GB |\n"
        "| time zone | Europe/Warsaw |\n"
        "| submitted at (UTC) | 2026-11-20T14:03:12Z |\n"
        "| report id | r-1 |\n"
        "| page | [page snapshot](https://example.test/s/r-1.html) |\n\n"
        f"{MARKER_42_K3Y}\n"
    )


def test_render_without_snapshot_and_unchanged_location() -> None:
    report = ReportInput(title="t", location="ledger.actual", details="details here")
    body = render_issue(report, META, MARKER_42_K3Y, None).body
    assert "| location changed | no |" in body
    assert "| page | no page attached |" in body


def test_render_escapes_user_text() -> None:
    report = ReportInput(title="t", location="app.other", details="hi @bob --> <b>x</b>")
    body = render_issue(report, META, MARKER_42_K3Y, None).body
    assert body.startswith("hi @\u200bbob --&gt; &lt;b&gt;x&lt;/b&gt;\n\n")
    assert body.count("-->") == 1  # only the real marker closes a comment
    assert "@bob" not in body


@pytest.mark.parametrize(
    ("issue", "key"),
    [
        (IssueState("open", None, "Backlog"), "received"),
        (IssueState("open", None, "Todo"), "planned"),
        (IssueState("open", None, "In progress"), "in_progress"),
        (IssueState("open", None, "In review"), "in_progress"),
        (IssueState("closed", "completed", "Done"), "done"),
        (IssueState("closed", "not_planned", None), "wont_do"),
        (IssueState("open", None, "Weird"), "received"),
        (IssueState("open"), "received"),
    ],
)
def test_user_status(issue: IssueState, key: str) -> None:
    assert user_status(issue).key == key


def test_user_note_newest_wins() -> None:
    comments = [
        IssueComment("2026-12-01T10:00:00Z", "user-note: first"),
        IssueComment("2026-12-03T10:00:00Z", "user-note:  newest one "),
        IssueComment("2026-12-04T10:00:00Z", "internal chatter"),
    ]
    assert user_note(comments) == "newest one"
    assert user_note([IssueComment("2026-12-04T10:00:00Z", "nope")]) is None
    assert user_note([]) is None


@pytest.mark.parametrize(
    ("raw", "cut"),
    [
        ("/ledger?q=Takeaway", "/ledger"),
        ("/ledger#txn", "/ledger"),
        ("/ledger?q=Takeaway#txn", "/ledger"),
        ("/ledger#txn?x=1", "/ledger"),
        ("/ledger", "/ledger"),
    ],
)
def test_path_without_query(raw: str, cut: str) -> None:
    assert path_without_query(raw) == cut
