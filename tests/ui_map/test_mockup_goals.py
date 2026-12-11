"""Goals names resolve against the goals handoff package (T-GS06b, docs/design/goals-starter/)."""

from __future__ import annotations

import pytest

from tests.ui_map import _html, goals as app_goals
from tests.ui_map.locator import Locator
from tests.ui_map.mockup import goals as mockup_goals
from tests.ui_map.mockup_routes import GOALS_ROOT, handoff_target
from tests.ui_map.target import public_names

_PAGES = GOALS_ROOT / "pages" / "goals"
_SAMPLE = "Vacation"  # the sample goal on list.html and detail--envelope.html


def _page(name: str) -> str:
    return (_PAGES / name).read_text(encoding="utf-8")


def _loc(name: str) -> Locator:
    value = getattr(mockup_goals, name)
    if callable(value):
        value = value(_SAMPLE)
    assert isinstance(value, Locator)
    return value


_LIST = (
    "heading",
    "goal_list",
    "rows",
    "new_goal",
    "goal_link",
    "row_menu",
    "reorder_handle",
)
_DETAIL = (
    "detail_heading",
    "allocate",
    "release",
    "edit",
    "archive",
    "history_heading",
    "history",
    "held_in",
    "history_rows",
)
_NEW_FIELDS = ("name", "target", "currency", "deadline", "colour", "note")
_ALLOCATE_FIELDS = ("from_account", "amount", "date")


def test_variant_defines_every_app_name() -> None:
    assert public_names(app_goals) <= public_names(mockup_goals)


@pytest.mark.parametrize("name", _LIST)
def test_list_name_resolves_on_the_goals_list(name: str) -> None:
    assert _html.count(_page("list.html"), _loc(name)) >= 1, name


def test_list_has_one_row_per_active_goal_with_one_menu_and_handle() -> None:
    html = _page("list.html")
    assert _html.count(html, mockup_goals.rows) == 4
    assert _html.count(html, mockup_goals.row_menu(_SAMPLE)) == 1
    assert _html.count(html, mockup_goals.reorder_handle(_SAMPLE)) == 1


@pytest.mark.parametrize("name", _DETAIL)
def test_detail_name_resolves_on_the_envelope_detail(name: str) -> None:
    assert _html.count(_page("detail--envelope.html"), _loc(name)) >= 1, name


def test_detail_history_lists_six_allocation_events() -> None:
    assert _html.count(_page("detail--envelope.html"), mockup_goals.history_rows) == 6


@pytest.mark.parametrize("name", _NEW_FIELDS)
def test_new_goal_field_resolves_on_the_new_goal_dialog(name: str) -> None:
    if not (_PAGES / "new.html").is_file():
        pytest.skip("new.html arrives with T-GS33")
    html = _page("new.html")
    assert _html.count(html, mockup_goals.new_dialog) == 1
    assert _html.count(html, _loc(name)) == 1, name


@pytest.mark.parametrize("name", _ALLOCATE_FIELDS)
def test_allocate_field_resolves_on_the_allocate_dialog(name: str) -> None:
    if not (_PAGES / "allocate.html").is_file():
        pytest.skip("allocate.html arrives with T-GS33")
    html = _page("allocate.html")
    assert _html.count(html, mockup_goals.allocate_dialog) == 1
    assert _html.count(html, _loc(name)) == 1, name


@pytest.mark.parametrize(
    ("route", "page"),
    [
        ("/goals/new", "new.html"),
        ("/goals/12/allocate", "allocate.html"),
        ("/goals/12/release", "release.html"),
        ("/goals/12/archive", "archive--reached.html"),
    ],
)
def test_goal_action_routes_map_to_existing_goals_pages(route: str, page: str) -> None:
    if not (_PAGES / page).is_file():
        pytest.skip(f"{page} arrives with T-GS33")
    assert handoff_target(route) == (GOALS_ROOT, f"pages/goals/{page}")
