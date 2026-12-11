"""Feedback issue rendering, reporter marker and status mapping (T-FB12)."""

from __future__ import annotations

import base64
import gzip
import hashlib
import os
import re

import pytest

from budget_planner.domain.feedback_issue import (
    NO_PAGE_ATTACHED,
    SNAPSHOT_MAX_PARTS,
    IssueComment,
    IssueState,
    ReportInput,
    ReportMeta,
    parse_report_body,
    path_without_query,
    render_issue,
    reporter_marker,
    snapshot_parts,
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
    out = render_issue(report, META, MARKER_42_K3Y, "https://example.test/i/1#c-9", 2)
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
        "| page | [page snapshot](https://example.test/i/1#c-9) attached (2 comment(s), "
        "open with `just feedback-view r-1`) |\n\n"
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


_TABLE = "| field | value |\n| --- | --- |\n| where | x |\n| page | {page} |"


def test_parse_report_body_unescapes_details_and_sees_the_snapshot() -> None:
    body = (
        "a &lt;b&gt; c\n\n"
        + _TABLE.format(page="[page snapshot](https://x/s)")
        + "\n\n<!-- m -->\n"
    )
    assert parse_report_body(body) == ("a <b> c", True)


def test_parse_report_body_without_a_snapshot() -> None:
    body = "text\n\n" + _TABLE.format(page=NO_PAGE_ATTACHED) + "\n\n<!-- m -->\n"
    assert parse_report_body(body) == ("text", False)


def test_parse_report_body_without_a_table_is_all_details() -> None:
    assert parse_report_body("  just text \n") == ("just text", False)
    assert parse_report_body("") == ("", False)


def test_parse_report_body_details_cannot_fake_the_page_row() -> None:
    spoof = "hello\n| page | [page snapshot](https://evil/s)\n\n| field | value |\n| page | [page snapshot](https://evil/s)"
    body = spoof + "\n\n" + _TABLE.format(page=NO_PAGE_ATTACHED) + "\n\n<!-- m -->\n"
    details, attached = parse_report_body(body)
    assert attached is False
    assert details == spoof


def test_parse_report_body_row_after_the_table_does_not_count() -> None:
    body = (
        "t\n\n"
        + _TABLE.format(page=NO_PAGE_ATTACHED)
        + "\n\n| page | [page snapshot](https://evil/s)\n"
    )
    assert parse_report_body(body)[1] is False


def test_snapshot_parts_wrap_marker_digest_and_roundtrip() -> None:
    html = "<main><p>0000</p></main>"
    parts = snapshot_parts("r-1", html)
    assert parts is not None
    (part,) = parts
    gz = gzip.compress(html.encode(), mtime=0)
    digest = hashlib.sha256(gz).hexdigest()
    b64 = base64.b64encode(gz).decode()
    assert part == (
        f"<!-- rd-snapshot:r-1 part 1/1 sha256:{digest} -->\n"
        "<details><summary>page snapshot (part 1/1)</summary>\n\n"
        f"```\n{b64}\n```\n\n</details>\n"
    )


def test_snapshot_parts_split_in_order_under_the_comment_limit() -> None:
    html = "".join(os.urandom(8).hex() for _ in range(20000))  # incompressible: about 213 KB gzip
    parts = snapshot_parts("r-2", html)
    assert parts is not None
    assert 2 <= len(parts) <= SNAPSHOT_MAX_PARTS
    assert all(len(p) <= 60_000 for p in parts)
    heads = [re.match(r"<!-- rd-snapshot:r-2 part (\d+)/(\d+) sha256:", p) for p in parts]
    assert [(int(h.group(1)), int(h.group(2))) for h in heads if h] == [
        (i, len(parts)) for i in range(1, len(parts) + 1)
    ]
    joined = "".join(m.group(1) for p in parts if (m := re.search(r"```\n(\S+)\n```", p)))
    assert gzip.decompress(base64.b64decode(joined)).decode() == html


def test_snapshot_parts_over_the_cap_is_none() -> None:
    html = "".join(os.urandom(8).hex() for _ in range(60000))  # about 640 KB gzip
    assert snapshot_parts("r-3", html) is None


def test_parse_report_body_reads_the_attached_row() -> None:
    page = "[page snapshot](https://x/i/1#c-9) attached (1 comment(s), open with `just x r`)"
    body = "text\n\n" + _TABLE.format(page=page) + "\n\n<!-- m -->\n"
    assert parse_report_body(body) == ("text", True)
