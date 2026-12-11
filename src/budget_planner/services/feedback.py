"""Feedback service: submit a report and list the reporter's reports (ADR-0182, requirements 17).

Nothing about a report is stored on the host: the sink (GitHub) is the only store. The only
DB writes are the rate-limit buckets. ``list_mine`` keeps a short per-marker cache in a
``FeedbackCache`` held on ``app.state`` (no module-level state, G20).
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Final, Literal

from budget_planner.domain import snapshot
from budget_planner.domain.feedback import FeedbackStatus, validate_report
from budget_planner.domain.feedback_issue import (
    SNAPSHOT_FAILED_NOTE,
    SNAPSHOT_TOO_LARGE_NOTE,
    IssueState,
    ReportInput,
    ReportMeta,
    parse_report_body,
    render_issue,
    reporter_marker,
    snapshot_parts,
    user_note,
    user_status,
)
from budget_planner.domain.ports import (
    FeedbackIssue,
    FeedbackSink,
    IssueRef,
    IssueSummary,
    SinkUnavailableError,
)
from budget_planner.services import rate_limit

logger = logging.getLogger(__name__)
LIST_CACHE_TTL: Final = timedelta(minutes=3)
ISSUE_TYPES: Final = MappingProxyType({"bug": "Bug", "feature": "Feature"})

SubmitStatus = Literal["sent", "invalid", "rate_limited", "unavailable"]
SnapshotOutcome = Literal["none", "attached", "failed", "rejected", "too_large"]


@dataclass(frozen=True, slots=True)
class SubmitResult:
    """Outcome of :func:`submit`; ``errors`` maps field to message when ``invalid``."""

    status: SubmitStatus
    errors: dict[str, str] = field(default_factory=dict)
    retry_after_seconds: int = 0
    ref: IssueRef | None = None
    snapshot: SnapshotOutcome = "none"


@dataclass(frozen=True, slots=True)
class ReportRow:
    """One line of "Your reports"."""

    number: int
    url: str
    title: str
    status: FeedbackStatus
    note: str | None
    created_at: str
    issue_type: str | None
    location: str | None
    details: str = ""
    page_attached: bool = False


@dataclass(frozen=True, slots=True)
class CachedList:
    """Rows fetched for a marker and when."""

    fetched_at: datetime
    rows: tuple[ReportRow, ...]


@dataclass(frozen=True, slots=True)
class FeedbackCache:
    """Per-marker list cache and just-sent rows; build one in ``create_app`` (``app.state``).

    The dicts are the cache storage: the object is never rebound, only filled through its methods.
    """

    fetched: dict[str, CachedList] = field(default_factory=dict)
    sent: dict[str, tuple[ReportRow, ...]] = field(default_factory=dict)

    def remember_sent(self, marker: str, row: ReportRow) -> None:
        """Show ``row`` first in the marker's list until the tracker's search returns it."""
        self.sent[marker] = (row, *self.sent.get(marker, ()))

    def remember_fetched(self, marker: str, entry: CachedList) -> None:
        """Keep the fetched list for ``marker``."""
        self.fetched[marker] = entry


@dataclass(frozen=True, slots=True)
class MineResult:
    """The reporter's list; ``unavailable`` when the tracker could not be reached."""

    rows: tuple[ReportRow, ...]
    unavailable: bool = False


def _summary_row(summary: IssueSummary) -> ReportRow:
    state = IssueState(summary.state, summary.state_reason, summary.project_status)
    details, page_attached = parse_report_body(summary.body)
    return ReportRow(
        number=summary.number,
        url=summary.url,
        title=summary.title,
        status=user_status(state),
        note=user_note(summary.comments),
        created_at=summary.created_at,
        issue_type=summary.issue_type,
        location=summary.location,
        details=details,
        page_attached=page_attached,
    )


def _merge(sent: tuple[ReportRow, ...], fetched: tuple[ReportRow, ...]) -> tuple[ReportRow, ...]:
    known = {r.number for r in fetched}
    fresh = tuple(r for r in sent if r.number not in known)
    return fresh + fetched


def _snapshot_parts(
    report_id: str, gz: bytes | None
) -> tuple[tuple[str, ...] | None, SnapshotOutcome]:
    """Decode, sanitize, mask and cut into comment parts; ``(parts, outcome)``.

    ``outcome`` is ``attached`` as a promise only: the parts are posted after the issue exists.
    """
    if gz is None:
        return None, "none"
    decoded = snapshot.decode(gz)
    if decoded.status != "ok":
        return None, "rejected"
    html = snapshot.mask(snapshot.sanitize(decoded.text))
    parts = snapshot_parts(report_id, html)
    if parts is None:
        return None, "too_large"
    return parts, "attached"


def submit(  # one submit = the reporter's fields, the ports and the clock
    conn: sqlite3.Connection,
    sink: FeedbackSink,
    cache: FeedbackCache,
    *,
    user_id: int,
    marker_key: str,
    type_: str,
    report: ReportInput,
    meta: ReportMeta,
    snapshot_gz: bytes | None,
    now: datetime,
) -> SubmitResult:
    """Validate, rate limit, file the issue; nothing is stored on the host."""
    if not marker_key:  # an unkeyed marker would be an enumerable hash of the user id
        return SubmitResult("unavailable")
    errors = validate_report(
        type_=type_, title=report.title, location=report.location, details=report.details
    )
    if errors:
        return SubmitResult("invalid", errors=dict(errors))
    decision = rate_limit.consume(
        conn,
        rate_limit.SCOPE_FEEDBACK,
        rate_limit.user_identity(user_id),
        rate_limit.feedback_rules(),
        now=now,
    )
    if not decision.allowed:
        return SubmitResult("rate_limited", retry_after_seconds=decision.retry_after_seconds)
    marker = reporter_marker(user_id, marker_key)
    filed = _file(
        sink, type_=type_, report=report, meta=meta, marker=marker, snapshot_gz=snapshot_gz
    )
    if filed is None:
        return SubmitResult("unavailable")
    ref, outcome = filed
    cache.remember_sent(marker, _sent_row(ref, type_, report, meta))
    return SubmitResult("sent", ref=ref, snapshot=outcome)


def _file(  # the report, its context and the port
    sink: FeedbackSink,
    *,
    type_: str,
    report: ReportInput,
    meta: ReportMeta,
    marker: str,
    snapshot_gz: bytes | None,
) -> tuple[IssueRef, SnapshotOutcome] | None:
    """File the issue, then attach the snapshot; ``None`` when the tracker is unavailable.

    Order (ADR-0183): the issue first, then the comment parts, then the body's
    page row. A failed part leaves the issue with a "page could not be attached" note.
    """
    parts, outcome = _snapshot_parts(meta.report_id, snapshot_gz)
    rendered = render_issue(report, meta, marker, None)
    issue = FeedbackIssue(
        title=rendered.title,
        body=rendered.body,
        labels=rendered.labels,
        marker=marker,
        issue_type=ISSUE_TYPES[type_],
    )
    try:
        ref = sink.file_report(issue)
    except SinkUnavailableError:
        logger.warning("feedback: tracker unavailable, report not filed")
        return None
    if parts is not None:
        outcome = _attach(sink, ref, report=report, meta=meta, marker=marker, parts=parts)
    if outcome == "too_large":
        _note(sink, ref, SNAPSHOT_TOO_LARGE_NOTE)
    elif outcome == "failed":
        _note(sink, ref, SNAPSHOT_FAILED_NOTE)
    return ref, outcome


def _attach(  # the filed issue, the report it was rendered from and the comment parts
    sink: FeedbackSink,
    ref: IssueRef,
    *,
    report: ReportInput,
    meta: ReportMeta,
    marker: str,
    parts: tuple[str, ...],
) -> SnapshotOutcome:
    try:
        posted = sink.post_snapshot_parts(ref, parts)
    except SinkUnavailableError:
        logger.warning("feedback: snapshot not attached to issue %d", ref.number)
        return "failed"
    attached = render_issue(report, meta, marker, posted.url, len(parts))
    try:
        sink.update_issue_body(ref, attached.body)
    except SinkUnavailableError:
        # Never leave a public page on an issue that says "no page attached".
        logger.warning("feedback: body edit failed on issue %d, removing the parts", ref.number)
        sink.delete_snapshot_parts(posted.comment_ids)
        return "failed"
    return "attached"


def _note(sink: FeedbackSink, ref: IssueRef, note: str) -> None:
    try:
        sink.note_snapshot_failed(ref, note)
    except SinkUnavailableError:
        logger.warning("feedback: could not note the missing snapshot on issue %d", ref.number)


def _sent_row(ref: IssueRef, type_: str, report: ReportInput, meta: ReportMeta) -> ReportRow:
    return _summary_row(
        IssueSummary(
            number=ref.number,
            url=ref.url,
            title=report.title,
            state="open",
            created_at=meta.submitted_at_utc,
            issue_type=ISSUE_TYPES[type_],
            location=report.location,
            body=report.details,
        )
    )


def list_mine(
    sink: FeedbackSink,
    cache: FeedbackCache,
    *,
    user_id: int,
    marker_key: str,
    now: datetime,
) -> MineResult:
    """The reporter's reports, cached 3 minutes per marker; just-sent ones are prepended."""
    if not marker_key:
        return MineResult((), unavailable=True)
    marker = reporter_marker(user_id, marker_key)
    hit = cache.fetched.get(marker)
    sent = cache.sent.get(marker, ())
    if hit is not None and now - hit.fetched_at < LIST_CACHE_TTL:
        return MineResult(_merge(sent, hit.rows))
    try:
        rows = tuple(_summary_row(s) for s in sink.find_reports(marker))
    except SinkUnavailableError:
        stale = hit.rows if hit is not None else ()
        return MineResult(_merge(sent, stale), unavailable=True)
    cache.remember_fetched(marker, CachedList(fetched_at=now, rows=rows))
    return MineResult(_merge(sent, rows))
