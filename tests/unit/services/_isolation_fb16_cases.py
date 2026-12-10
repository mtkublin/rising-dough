"""Isolation cases for the feedback service (T-FB16): one reporter never sees another's list."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from budget_planner.domain.feedback_issue import ReportInput, ReportMeta
from budget_planner.services import feedback
from tests.fakes.feedback_sink import RecordingFeedbackSink
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_NOW = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
_KEY = "k" * 32
_META = ReportMeta(
    "r-1", "2026-12-10T12:00:00Z", "today", "/today", "3.6.0", "dark", "1x1", "b", "en", "UTC"
)
_REPORT = ReportInput("Owner report", "today", "Only the owner filed this.")


@covers("feedback.submit")
def _case_submit(conn: sqlite3.Connection, world: World) -> None:
    sink = RecordingFeedbackSink()
    cache = feedback.FeedbackCache()
    result = feedback.submit(
        conn, sink, cache, user_id=OWNER_ID, marker_key=_KEY, type_="bug",
        report=_REPORT, meta=_META, snapshot_gz=None, now=_NOW,
    )  # fmt: skip
    assert result.status == "sent"
    mine = feedback.list_mine(sink, cache, user_id=OWNER_ID, marker_key=_KEY, now=_NOW)
    theirs = feedback.list_mine(sink, cache, user_id=OTHER_ID, marker_key=_KEY, now=_NOW)
    assert [r.title for r in mine.rows] == ["Owner report"]
    assert theirs.rows == ()


@covers("feedback.list_mine")
def _case_list_mine(conn: sqlite3.Connection, world: World) -> None:
    sink = RecordingFeedbackSink()
    cache = feedback.FeedbackCache()
    feedback.submit(
        conn, sink, cache, user_id=OWNER_ID, marker_key=_KEY, type_="bug",
        report=_REPORT, meta=_META, snapshot_gz=None, now=_NOW,
    )  # fmt: skip
    fresh = feedback.FeedbackCache()
    assert [
        r.title
        for r in feedback.list_mine(sink, fresh, user_id=OWNER_ID, marker_key=_KEY, now=_NOW).rows
    ] == ["Owner report"]
    assert feedback.list_mine(sink, fresh, user_id=OTHER_ID, marker_key=_KEY, now=_NOW).rows == ()
