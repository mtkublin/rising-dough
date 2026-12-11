"""Feedback report as a GitHub issue, reporter marker, issue status mapping (ADR-0182). Pure."""

from __future__ import annotations

import base64
import gzip
import hashlib
import hmac
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from budget_planner.domain.feedback import FEEDBACK_STATUSES, LOCATIONS, FeedbackStatus

MARKER_PREFIX = "rd-reporter:"
USER_NOTE_PREFIX = "user-note:"
NO_PAGE_ATTACHED = "no page attached"
SNAPSHOT_FAILED_NOTE = "page could not be attached"
SNAPSHOT_TOO_LARGE_NOTE = "page could not be attached: the page was too large"
SNAPSHOT_MARKER_PREFIX = "rd-snapshot:"
SNAPSHOT_MAX_PARTS = 10
SNAPSHOT_PART_CHARS = 59_000  # base64 chars per comment; wrapper stays far below 60,000
SNAPSHOT_COMMENT_MAX = 60_000  # GitHub allows 65,536; the rest is headroom
LABEL_USER_REPORT = "user-report"
LABEL_NEEDS_TRIAGE = "needs-triage"

_MENTION = re.compile(r"(?<!\w)@(?=\w)")
_STATUS_BY_KEY: Mapping[str, FeedbackStatus] = MappingProxyType(
    {s.key: s for s in FEEDBACK_STATUSES}
)
_PROJECT_STATUS_KEY: Mapping[str, str] = MappingProxyType(
    {
        "backlog": "received",
        "todo": "planned",
        "in progress": "in_progress",
        "in review": "in_progress",
    }
)


@dataclass(frozen=True, slots=True)
class ReportInput:
    """What the reporter typed."""

    title: str
    location: str
    details: str


@dataclass(frozen=True, slots=True)
class ReportMeta:
    """What the server and browser add without asking (never an e-mail or user id)."""

    report_id: str
    submitted_at_utc: str
    view: str
    path: str
    app_version: str
    theme: str
    viewport: str
    browser: str
    locale: str
    time_zone: str


@dataclass(frozen=True, slots=True)
class RenderedIssue:
    """Title, body and labels sent to GitHub."""

    title: str
    body: str
    labels: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class IssueState:
    """The GitHub facts a status is derived from."""

    state: str  # "open" | "closed"
    state_reason: str | None = None  # "completed" | "not_planned" | None
    project_status: str | None = None  # the board column name, e.g. "In progress"


@dataclass(frozen=True, slots=True)
class IssueComment:
    """One issue comment; ``created_at`` is ISO 8601 so strings sort chronologically."""

    created_at: str
    body: str


def reporter_marker(user_id: int | str, key: str | bytes) -> str:
    """Return ``<!-- rd-reporter:<hex> -->``, HMAC-SHA256 of the user id under ``key``."""
    key_bytes = key.encode() if isinstance(key, str) else key
    digest = hmac.new(key_bytes, str(user_id).encode(), hashlib.sha256).hexdigest()
    return f"<!-- {MARKER_PREFIX}{digest} -->"


def _safe(text: str) -> str:
    """Neutralise markup that could close the marker comment or mention someone."""
    escaped = text.replace("<", "&lt;").replace(">", "&gt;")
    return _MENTION.sub("@\u200b", escaped)


def _table_cell(text: str) -> str:
    """Escape a one-line table cell."""
    return _safe(" ".join(text.split())).replace("|", "\\|")


def path_without_query(path: str) -> str:
    """The URL path cut at the first `?` or `#`: query and hash can carry user data."""
    return path.split("?", 1)[0].split("#", 1)[0]


def _location_label(key: str) -> str:
    for loc in LOCATIONS:
        if loc.key == key:
            return loc.label
    return key


def snapshot_parts(report_id: str, html: str) -> tuple[str, ...] | None:
    """The masked page as issue-comment bodies, or ``None`` when it needs over the part cap.

    The gzip bytes (fixed header, no timestamp) are base64-encoded and cut into parts; every
    part carries ``<!-- rd-snapshot:<id> part i/n sha256:<hex of the gzip bytes> -->``.
    """
    gz = gzip.compress(html.encode(), mtime=0)
    digest = hashlib.sha256(gz).hexdigest()
    text = base64.b64encode(gz).decode("ascii")
    chunks = [text[i : i + SNAPSHOT_PART_CHARS] for i in range(0, len(text), SNAPSHOT_PART_CHARS)]
    total = len(chunks)
    if total > SNAPSHOT_MAX_PARTS:
        return None
    return tuple(
        f"<!-- {SNAPSHOT_MARKER_PREFIX}{report_id} part {i}/{total} sha256:{digest} -->\n"
        f"<details><summary>page snapshot (part {i}/{total})</summary>\n\n"
        f"```\n{chunk}\n```\n\n</details>\n"
        for i, chunk in enumerate(chunks, start=1)
    )


def render_issue(
    report: ReportInput,
    meta: ReportMeta,
    marker: str,
    snapshot_url: str | None,
    snapshot_comments: int = 0,
) -> RenderedIssue:
    """Build the issue GitHub receives; the title is kept as typed."""
    snapshot = NO_PAGE_ATTACHED
    if snapshot_url:
        snapshot = (
            f"[page snapshot]({snapshot_url}) attached ({snapshot_comments} comment(s), "
            f"open with `just feedback-view {_table_cell(meta.report_id)}`)"
        )
    changed = "yes" if report.location != meta.view else "no"
    rows = (
        ("where", f"{_location_label(report.location)} (`{report.location}`)"),
        ("view", f"`{_table_cell(meta.view)}`"),
        ("path", f"`{_table_cell(path_without_query(meta.path))}`"),
        ("location changed", changed),
        ("app version", _table_cell(meta.app_version)),
        ("theme", _table_cell(meta.theme)),
        ("viewport", _table_cell(meta.viewport)),
        ("browser", _table_cell(meta.browser)),
        ("locale", _table_cell(meta.locale)),
        ("time zone", _table_cell(meta.time_zone)),
        ("submitted at (UTC)", _table_cell(meta.submitted_at_utc)),
        ("report id", _table_cell(meta.report_id)),
        ("page", snapshot),
    )
    table = "\n".join(["| field | value |", "| --- | --- |", *(f"| {k} | {v} |" for k, v in rows)])
    body = f"{_safe(report.details.strip())}\n\n{table}\n\n{marker}\n"
    return RenderedIssue(
        title=report.title,
        body=body,
        labels=(LABEL_USER_REPORT, LABEL_NEEDS_TRIAGE, f"area:{report.location}"),
    )


_TABLE_START = "\n\n| field | value |"
_PAGE_ROW = "\n| page | [page snapshot]("


def parse_report_body(body: str) -> tuple[str, bool]:
    """The reporter's details and whether a page snapshot is attached, from a filed issue body.

    The field table is the last one in the body, so details text that imitates a table or a
    ``page`` row sits before it and is never read as metadata.
    """
    details, sep, rest = body.rpartition(_TABLE_START)
    if not sep:
        return body.strip().replace("&lt;", "<").replace("&gt;", ">"), False
    table = rest.split("\n\n", 1)[0]
    shown = details.strip().replace("&lt;", "<").replace("&gt;", ">")  # undo ``_safe``
    return shown, _PAGE_ROW in f"\n{table}"


def user_status(issue: IssueState) -> FeedbackStatus:
    """Map GitHub state to the reporter's status; unknown shows as received."""
    if issue.state == "closed":
        key = "wont_do" if issue.state_reason == "not_planned" else "done"
    else:
        key = _PROJECT_STATUS_KEY.get((issue.project_status or "").strip().lower(), "received")
    return _STATUS_BY_KEY[key]


def user_note(comments: Sequence[IssueComment]) -> str | None:
    """Text after ``user-note:`` from the newest comment that starts with it, else None."""
    for comment in sorted(comments, key=lambda c: c.created_at, reverse=True):
        body = comment.body.strip()
        if body.startswith(USER_NOTE_PREFIX):
            return body[len(USER_NOTE_PREFIX) :].strip()
    return None
