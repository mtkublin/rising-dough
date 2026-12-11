"""T-FB16: feedback service submit and Your reports (ADR-0182)."""

from __future__ import annotations

import base64
import gzip
import hashlib
import os
import re
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr

from budget_planner.config import Settings
from budget_planner.domain.feedback_issue import (
    IssueComment,
    ReportInput,
    ReportMeta,
    reporter_marker,
)
from budget_planner.domain.ports import (
    FeedbackIssue,
    IssueRef,
    IssueSummary,
    SinkUnavailableError,
)
from budget_planner.services import feedback as svc
from budget_planner.web.app import create_app
from tests.fakes.feedback_sink import RecordingFeedbackSink

pytestmark = pytest.mark.unit

T0 = datetime(2026, 12, 10, 12, 0, 10, tzinfo=UTC)
KEY = "k" * 32
REPORT = ReportInput(title="Totals look wrong", location="today.hero", details="The total is off.")


class DownSink(RecordingFeedbackSink):
    """Every call fails as an unreachable tracker."""

    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        raise SinkUnavailableError("down")

    def find_reports(self, marker: str) -> list[IssueSummary]:
        raise SinkUnavailableError("down")


class DoneSink(RecordingFeedbackSink):
    """Returns one closed report with a user note."""

    def find_reports(self, marker: str) -> list[IssueSummary]:
        return [
            IssueSummary(
                number=7,
                url="u",
                title="t",
                state="closed",
                state_reason="completed",
                comments=(IssueComment("2026-12-01T00:00:00Z", "user-note: fixed in 3.6"),),
            )
        ]


def _meta(report_id: str = "r-0001") -> ReportMeta:
    return ReportMeta(
        report_id=report_id,
        submitted_at_utc="2026-12-10T12:00:10Z",
        view="today",
        path="/today",
        app_version="3.6.0",
        theme="dark",
        viewport="1440x900",
        browser="Firefox",
        locale="en",
        time_zone="Europe/Warsaw",
    )


def _submit(
    conn: sqlite3.Connection,
    sink: RecordingFeedbackSink,
    cache: svc.FeedbackCache,
    *,
    user_id: int = 1,
    gz: bytes | None = None,
    report_id: str = "r-0001",
    type_: str = "bug",
    report: ReportInput = REPORT,
) -> svc.SubmitResult:
    return svc.submit(
        conn,
        sink,
        cache,
        user_id=user_id,
        marker_key=KEY,
        type_=type_,
        report=report,
        meta=_meta(report_id),
        snapshot_gz=gz,
        now=T0,
    )


def _counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            " AND name != 'auth_rate_limit'"
        )
    ]
    return {
        t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]  # noqa: S608  # names from sqlite_master
        for t in tables
    }


def _limit_rows(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM auth_rate_limit").fetchone()[0])


def test_submit_files_issue_and_stores_nothing(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    before = _counts(conn)
    result = _submit(conn, sink, svc.FeedbackCache())
    assert result.status == "sent"
    assert result.ref == IssueRef(number=1, url="https://example.invalid/issues/1")
    assert len(sink.filed) == 1
    issue = sink.filed[0]
    assert issue.title == "Totals look wrong"
    assert issue.issue_type == "Bug"
    assert issue.labels == ("user-report", "needs-triage", "area:today.hero")
    assert issue.marker == reporter_marker(1, KEY)
    assert "The total is off." in issue.body
    assert "no page attached" in issue.body
    assert _counts(conn) == before
    assert _limit_rows(conn) == 2


def test_feature_type_maps_to_feature_issue_type(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    _submit(conn, sink, svc.FeedbackCache(), type_="feature")
    assert sink.filed[0].issue_type == "Feature"


def test_invalid_report_is_not_filed_nor_counted(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    bad = ReportInput(title="", location="nowhere", details="")
    result = _submit(conn, sink, svc.FeedbackCache(), report=bad)
    assert result.status == "invalid"
    assert set(result.errors) == {"title", "location", "details"}
    assert sink.filed == []
    assert _limit_rows(conn) == 0


def test_sixth_submit_in_a_minute_is_denied(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    cache = svc.FeedbackCache()
    for i in range(5):
        assert _submit(conn, sink, cache, report_id=f"r-{i}").status == "sent"
    denied = _submit(conn, sink, cache, report_id="r-6")
    assert denied.status == "rate_limited"
    assert denied.retry_after_seconds == 50
    assert len(sink.filed) == 5
    assert _submit(conn, sink, cache, user_id=2, report_id="r-7").status == "sent"


def test_sink_unavailable_returns_unavailable(conn: sqlite3.Connection) -> None:
    cache = svc.FeedbackCache()
    result = _submit(conn, DownSink(), cache)
    assert result.status == "unavailable"
    assert cache.sent == {}


def _group(pattern: str, text: str) -> str:
    found = re.search(pattern, text)
    assert found is not None
    return found.group(1)


def _joined(parts: list[str]) -> tuple[str, str]:
    """(html, sha256 in the markers) from the posted comment bodies, as the viewer joins them."""
    digests = {_group(r"sha256:([0-9a-f]{64})", p) for p in parts}
    assert len(digests) == 1
    text = "".join(_group(r"```\n(\S+)\n```", p) for p in parts)
    gz = base64.b64decode(text)
    assert hashlib.sha256(gz).hexdigest() == digests.pop()
    return gzip.decompress(gz).decode(), hashlib.sha256(gz).hexdigest()


def test_snapshot_is_sanitized_masked_and_posted_as_comments(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    html = "<main><script>alert(1)</script><p>Groceries 12,50</p></main>"
    result = _submit(conn, sink, svc.FeedbackCache(), gz=gzip.compress(html.encode()))
    assert result.snapshot == "attached"
    (part,) = sink.comments[1]
    assert part.startswith("<!-- rd-snapshot:r-0001 part 1/1 sha256:")
    assert "<details><summary>page snapshot (part 1/1)</summary>" in part
    stored, _ = _joined(sink.comments[1])
    assert "script" not in stored
    assert "Groceries" not in stored
    assert "12,50" not in stored
    body = sink.filed[0].body
    assert (
        "| page | [page snapshot](https://example.invalid/issues/1#issuecomment-1) attached "
        "(1 comment(s), open with `just feedback-view r-0001`) |"
    ) in body
    assert "no page attached" not in body


def test_large_snapshot_is_split_below_the_comment_limit(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    html = "<main>" + "".join(f"<p>{os.urandom(8).hex()}</p>" for _ in range(30000)) + "</main>"
    result = _submit(conn, sink, svc.FeedbackCache(), gz=gzip.compress(html.encode()))
    assert result.snapshot == "attached"
    parts = sink.comments[1]
    assert len(parts) >= 2
    assert all(len(p) <= 60_000 for p in parts)
    assert [f"part {i}/{len(parts)}" in p for i, p in enumerate(parts, start=1)] == [True] * len(
        parts
    )
    _joined(parts)
    assert f"({len(parts)} comment(s)" in sink.filed[0].body


def test_snapshot_over_the_part_cap_is_not_attached(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    sink = RecordingFeedbackSink()
    monkeypatch.setattr(svc, "snapshot_parts", lambda *_args: None)
    result = _submit(conn, sink, svc.FeedbackCache(), gz=gzip.compress(b"<p>x</p>"))
    assert result.status == "sent"
    assert result.snapshot == "too_large"
    assert sink.comments == {}
    assert sink.notes == ["page could not be attached: the page was too large"]
    assert "no page attached" in sink.filed[0].body


def test_invalid_snapshot_is_dropped_but_report_filed(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    result = _submit(conn, sink, svc.FeedbackCache(), gz=b"not gzip")
    assert result.status == "sent"
    assert result.snapshot == "rejected"
    assert sink.comments == {}
    assert "no page attached" in sink.filed[0].body


def test_oversized_snapshot_is_rejected(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    big = gzip.compress(b"a" * (2 * 1024 * 1024 + 1))
    assert _submit(conn, sink, svc.FeedbackCache(), gz=big).snapshot == "rejected"
    assert sink.comments == {}


def test_a_failing_body_edit_deletes_the_posted_parts(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink(fail_body=True)
    result = _submit(conn, sink, svc.FeedbackCache(), gz=gzip.compress(b"<p>x</p>"))
    assert result.status == "sent"
    assert result.snapshot == "failed"
    assert sink.deleted == ["1-1"]
    assert sink.comments == {}
    assert sink.notes == ["page could not be attached"]
    assert sink.failed_snapshots == [IssueRef(number=1, url="https://example.invalid/issues/1")]
    assert "| page | no page attached |" in sink.filed[0].body


def test_a_real_oversized_page_is_not_attached(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    # 1.84 MB raw (under the 2 MB decode cap), about 570 KB gzipped: more than 10 parts.
    items = (
        f'<p class="c{os.urandom(16).hex()}" data-x="{os.urandom(16).hex()}">a</p>'
        for _ in range(20000)
    )
    html = "<main>" + "".join(items) + "</main>"
    result = _submit(conn, sink, svc.FeedbackCache(), gz=gzip.compress(html.encode()))
    assert result.status == "sent"
    assert result.snapshot == "too_large"
    assert sink.comments == {}
    assert sink.notes == ["page could not be attached: the page was too large"]


def test_a_failing_part_leaves_no_parts_and_notes_the_issue(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink(fail_part=2)
    html = "<main>" + "".join(f"<p>{os.urandom(8).hex()}</p>" for _ in range(30000)) + "</main>"
    result = _submit(conn, sink, svc.FeedbackCache(), gz=gzip.compress(html.encode()))
    assert result.status == "sent"
    assert result.snapshot == "failed"
    assert sink.comments == {}
    assert sink.failed_snapshots == [IssueRef(number=1, url="https://example.invalid/issues/1")]
    assert sink.notes == ["page could not be attached"]
    assert "| page | no page attached |" in sink.filed[0].body


def test_list_mine_caches_three_minutes_and_shows_just_sent(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    cache = svc.FeedbackCache()
    first = svc.list_mine(sink, cache, user_id=1, marker_key=KEY, now=T0)
    assert first == svc.MineResult(rows=())
    _submit(conn, sink, cache)
    again = svc.list_mine(sink, cache, user_id=1, marker_key=KEY, now=T0 + timedelta(minutes=1))
    assert [r.title for r in again.rows] == ["Totals look wrong"]
    assert again.rows[0].status.key == "received"
    assert again.rows[0].number == 1
    # a report added behind the cache's back is not seen before 3 minutes
    sink.filed.append(FeedbackIssue(title="Other", body="b", marker=reporter_marker(1, KEY)))
    cached = svc.list_mine(
        sink, cache, user_id=1, marker_key=KEY, now=T0 + timedelta(minutes=2, seconds=59)
    )
    assert len(cached.rows) == 1
    fresh = svc.list_mine(
        sink, cache, user_id=1, marker_key=KEY, now=T0 + timedelta(minutes=3, seconds=1)
    )
    assert [r.title for r in fresh.rows] == ["Totals look wrong", "Other"]


def test_list_mine_maps_status_and_note() -> None:
    result = svc.list_mine(DoneSink(), svc.FeedbackCache(), user_id=1, marker_key=KEY, now=T0)
    assert result.rows[0].status.key == "done"
    assert result.rows[0].note == "fixed in 3.6"


def test_list_mine_unavailable_is_flagged() -> None:
    result = svc.list_mine(DownSink(), svc.FeedbackCache(), user_id=1, marker_key=KEY, now=T0)
    assert result == svc.MineResult(rows=(), unavailable=True)


def test_user_b_never_sees_user_a_reports(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    cache = svc.FeedbackCache()
    _submit(conn, sink, cache, user_id=1)
    mine = svc.list_mine(sink, cache, user_id=1, marker_key=KEY, now=T0)
    theirs = svc.list_mine(sink, cache, user_id=2, marker_key=KEY, now=T0)
    assert len(mine.rows) == 1
    assert theirs.rows == ()


@pytest.mark.parametrize(
    ("enabled", "token", "key", "expected"),
    [
        (False, "", "", "NoopFeedbackSink"),
        (False, "ghp_x", "k", "NoopFeedbackSink"),
        (True, "", "k", "NoopFeedbackSink"),
        (True, "ghp_x", "", "NoopFeedbackSink"),
        (True, "ghp_x", "k", "GitHubFeedbackSink"),
    ],
)
def test_app_picks_sink_by_switch_token_and_key(
    enabled: bool, token: str, key: str, expected: str
) -> None:
    cfg = Settings(
        _env_file=None,
        feedback_enabled=enabled,
        feedback_github_token=SecretStr(token),
        feedback_marker_key=SecretStr(key),
    )
    app = create_app(settings=cfg)
    assert type(app.state.feedback_sink).__name__ == expected
    assert app.state.feedback_cache == svc.FeedbackCache()


def test_empty_marker_key_is_refused(conn: sqlite3.Connection) -> None:
    sink = RecordingFeedbackSink()
    cache = svc.FeedbackCache()
    result = svc.submit(
        conn,
        sink,
        cache,
        user_id=1,
        marker_key="",
        type_="bug",
        report=REPORT,
        meta=_meta(),
        snapshot_gz=None,
        now=T0,
    )
    assert result.status == "unavailable"
    assert sink.filed == []
    assert _limit_rows(conn) == 0
    mine = svc.list_mine(sink, cache, user_id=1, marker_key="", now=T0)
    assert mine == svc.MineResult(rows=(), unavailable=True)
