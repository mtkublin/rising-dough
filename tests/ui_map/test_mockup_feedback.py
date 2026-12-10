"""Feedback names resolve against the feedback handoff package (T-FB06, docs/design/feedback/)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.ui_map import _html, feedback as app_feedback
from tests.ui_map.locator import Locator
from tests.ui_map.mockup import feedback as mockup_feedback
from tests.ui_map.mockup_routes import FEEDBACK_ROOT, handoff_page
from tests.ui_map.target import public_names

_PAGES = FEEDBACK_ROOT / "pages" / "feedback"


def _page(name: str) -> str:
    return (_PAGES / name).read_text(encoding="utf-8")


# Dialog names on the entry dialog page (bug, empty) and where they resolve exactly once.
_DIALOG = (
    "dialog",
    "heading",
    "close",
    "type_bug",
    "type_feature",
    "title",
    "where",
    "details",
    "public_notice",
    "attach",
    "attach_hint",
    "send",
    "discard_dialog",
)
_HELP = ("help_menu", "help_row_shortcuts", "help_row_feedback", "help_row_reports")


def _loc(name: str) -> Locator:
    loc = getattr(mockup_feedback, name)
    assert isinstance(loc, Locator)
    return loc


def test_variant_defines_every_app_name() -> None:
    assert public_names(app_feedback) <= public_names(mockup_feedback)


@pytest.mark.parametrize("name", _DIALOG)
def test_dialog_name_resolves_once_on_the_entry_page(name: str) -> None:
    assert _html.count(_page("bug-empty.html"), _loc(name)) == 1, name


def test_where_options_resolve_in_the_open_list() -> None:
    assert _html.count(_page("where-open.html"), mockup_feedback.where_options) == 1


def test_retry_resolves_on_the_send_failed_page() -> None:
    assert _html.count(_page("send-failed.html"), mockup_feedback.retry) == 1


@pytest.mark.parametrize("name", _HELP)
@pytest.mark.parametrize("page", ["bug-empty.html", "reports.html", "reports--empty.html"])
def test_help_menu_rows_resolve_on_every_page(name: str, page: str) -> None:
    opened = _page(page).replace(' aria-label="Help" hidden>', ' aria-label="Help">')  # menu opened
    assert _html.count(opened, _loc(name)) == 1, (name, page)


@pytest.mark.parametrize(
    "name", ["reports_page_heading", "reports_heading", "reports_list", "report_rows"]
)
def test_reports_list_names_resolve(name: str) -> None:
    html = _page("reports.html")
    assert _html.count(html, _loc(name)) >= 1, name
    assert _html.count(html, mockup_feedback.report_rows) == 6


def test_report_detail_dialog_resolves() -> None:
    html = _page("reports--detail.html")
    assert _html.count(html, mockup_feedback.report_dialog) == 1
    assert _html.count(html, mockup_feedback.report_dialog_heading) == 1


def test_reports_empty_state_offers_send_feedback() -> None:
    html = _page("reports--empty.html")
    assert _html.count(html, mockup_feedback.reports_heading) == 1
    assert _html.count(html, mockup_feedback.reports_send_feedback) == 1
    assert _html.count(html, mockup_feedback.report_rows) == 0


def test_reports_unreachable_state_offers_try_again() -> None:
    html = _page("reports--unreachable.html")
    assert _html.count(html, mockup_feedback.reports_try_again) == 1
    assert _html.count(html, mockup_feedback.report_rows) == 0


def test_settings_feedback_route_maps_to_the_reports_page() -> None:
    page = handoff_page("/settings/feedback")
    assert page == "../feedback/pages/feedback/reports.html"
    assert Path(FEEDBACK_ROOT.parent / "rising-dough-frontend" / page).resolve().is_file()
