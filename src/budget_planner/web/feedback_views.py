"""View models for Settings, feedback tab, "Your reports" (T-FB24a, ADR-0182, spec feedback.md).

Turns :class:`budget_planner.services.feedback.MineResult` into what
``pages/settings/feedback.html`` prints: no logic is left in the template.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Final

from budget_planner.domain.feedback import LOCATIONS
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


@dataclass(frozen=True, slots=True)
class YourReportsView:
    """The page: ``unavailable`` replaces the list, no rows shows the empty state."""

    rows: tuple[ReportRowView, ...]
    count_line: str
    unavailable: bool


def _sent_day(created_at: str) -> str:
    if not created_at:
        return ""
    return datetime.fromisoformat(created_at).strftime("%d %b").upper()


def _report_line(row: ReportRow) -> ReportRowView:
    return ReportRowView(
        href=row.url,
        type_label=_TYPE_LABELS.get(row.issue_type or "", "bug report"),
        title=row.title,
        where=_LOCATION_LABELS.get(row.location or "", row.location or ""),
        sent=_sent_day(row.created_at),
        status_glyph=row.status.glyph,
        status_label=row.status.label,
        status_key=row.status.key,
        note=row.note,
    )


def your_reports_view(result: MineResult) -> YourReportsView:
    """Rows newest first (issue numbers only grow), with the "{n} · newest first" line."""
    newest_first = sorted(result.rows, key=lambda r: r.number, reverse=True)
    rows = tuple(_report_line(r) for r in newest_first)
    unavailable = result.unavailable and not rows
    return YourReportsView(
        rows=rows, count_line=f"{len(rows)} · newest first", unavailable=unavailable
    )
