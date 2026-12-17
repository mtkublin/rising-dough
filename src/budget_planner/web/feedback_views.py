"""View models for Settings, feedback tab, "Your reports" (T-FB24a, ADR-0182, spec feedback.md).

Turns :class:`budget_planner.services.feedback.MineResult` into what
``pages/settings/feedback.html`` prints: no logic is left in the template.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Final
from zoneinfo import ZoneInfo

from fastapi import Request

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.feedback import LOCATIONS
from budget_planner.services import feedback as feedback_service
from budget_planner.services.feedback import MineResult, ReportRow

_TYPE_LABELS: Final = MappingProxyType({"Bug": "bug report", "Feature": "feature request"})
_LOCATION_LABELS: Final = MappingProxyType({loc.key: loc.label for loc in LOCATIONS})


@dataclass(frozen=True, slots=True)
class ReportRowView:
    """One line of the list; the whole row is one link."""

    href: str
    type_label: str
    title: str
    where: str
    sent: str
    status_glyph: str
    status_label: str
    status_key: str
    note: str | None
    tour_first: bool = False  # the first report: slots 2 and 3 of the feedback page tour (#352)


@dataclass(frozen=True, slots=True)
class YourReportsView:
    """The page: ``unavailable`` replaces the list, no rows shows the empty state."""

    rows: tuple[ReportRowView, ...]
    count_line: str
    unavailable: bool


def _display_time(created_at: str, tz: str) -> datetime | None:
    """The ISO instant in the display timezone (a naive stamp is UTC, ADR-0007)."""
    if not created_at:
        return None
    stamp = datetime.fromisoformat(created_at)
    aware = stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)
    return aware.astimezone(ZoneInfo(tz))


def _sent_day(created_at: str, tz: str) -> str:
    local = _display_time(created_at, tz)
    return local.strftime("%d %b").upper() if local else ""


def _report_line(row: ReportRow, tz: str) -> ReportRowView:
    return ReportRowView(
        href=f"/settings/feedback/{row.number}",
        type_label=_TYPE_LABELS.get(row.issue_type or "", "bug report"),
        title=row.title,
        where=_LOCATION_LABELS.get(row.location or "", row.location or ""),
        sent=_sent_day(row.created_at, tz),
        status_glyph=row.status.glyph,
        status_label=row.status.label,
        status_key=row.status.key,
        note=row.note,
    )


def your_reports_view(result: MineResult, tz: str) -> YourReportsView:
    """Rows newest first (issue numbers only grow), with the "{n} · newest first" line."""
    newest_first = sorted(result.rows, key=lambda r: r.number, reverse=True)
    rows = tuple(_report_line(r, tz) for r in newest_first)
    if rows:
        rows = (replace(rows[0], tour_first=True), *rows[1:])
    unavailable = result.unavailable and not rows
    return YourReportsView(
        rows=rows, count_line=f"{len(rows)} · newest first", unavailable=unavailable
    )


@dataclass(frozen=True, slots=True)
class ReportDetailView:
    """One report in the read-only dialog (spec feedback.md, report detail)."""

    heading: str
    status_glyph: str
    status_label: str
    status_key: str
    note: str | None
    title: str
    where: str
    sent: str
    page_attached: bool
    details: str


def find_report(result: MineResult, number: int) -> ReportRow | None:
    """The report among the user's own marker results, or None (never any other issue)."""
    return next((r for r in result.rows if r.number == number), None)


def report_detail_view(row: ReportRow, tz: str) -> ReportDetailView:
    """The dialog's printed values: "bug report · 20 nov", "20 nov 2026, 14:03" in ``tz``."""
    local = _display_time(row.created_at, tz)
    type_label = _TYPE_LABELS.get(row.issue_type or "", "bug report")
    day = local.strftime("%d %b").lower() if local else ""
    return ReportDetailView(
        heading=f"{type_label} · {day}" if day else type_label,
        status_glyph=row.status.glyph,
        status_label=row.status.label,
        status_key=row.status.key,
        note=row.note,
        title=row.title,
        where=_LOCATION_LABELS.get(row.location or "", row.location or ""),
        sent=local.strftime("%d %b %Y, %H:%M").lower() if local else "",
        page_attached=row.page_attached,
        details=row.details,
    )


def mine_reports(request: Request, settings: Settings, user_id: int) -> MineResult:
    """The signed-in user's own reports (cached per marker), for the list and the dialog."""
    return feedback_service.list_mine(
        request.app.state.feedback_sink,
        request.app.state.feedback_cache,
        user_id=user_id,
        marker_key=settings.feedback_marker_key.get_secret_value(),
        now=clock.utc_now(),
    )
