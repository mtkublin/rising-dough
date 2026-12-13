"""Starter names resolve against the goals-starter handoff pages (T-GS25)."""

from __future__ import annotations

import pytest

from tests.ui_map import _html, starter as app_starter
from tests.ui_map.locator import Locator
from tests.ui_map.mockup import starter as mockup_starter
from tests.ui_map.mockup_routes import GOALS_ROOT

_PAGES = GOALS_ROOT / "pages"


def _page(name: str) -> str:
    return (_PAGES / name).read_text(encoding="utf-8")


TODAY = _page("today/today.html")
COVERED = _page("today/checkin-undo.html")
EARLIER = _page("today/checkin-undo--earlier.html")
TOAST = _page("today/today--milestone-toast.html")
WELCOME = _page("today/today--welcome.html")  # the welcome dialog is a Today state
DRAWER = _page("starter/drawer.html")
PREFERENCES = _page("settings/preferences.html")
PREFERENCES_OFF = _page("settings/preferences--starter-off.html")


def _own_names(module: object) -> set[str]:
    """Locators and builders the module itself defines (not its re-exports)."""
    name = getattr(module, "__name__", "")
    return {
        n
        for n, v in vars(module).items()
        if not n.startswith("_")
        and (isinstance(v, Locator) or (callable(v) and getattr(v, "__module__", "") == name))
    }


def test_variant_defines_every_app_name() -> None:
    assert _own_names(app_starter) <= set(vars(mockup_starter))


@pytest.mark.parametrize(
    "page", [TODAY, COVERED, EARLIER, PREFERENCES], ids=["today", "covered", "earlier", "prefs"]
)
def test_badge_resolves_on_every_shell_page(page: str) -> None:
    assert _html.count(page, mockup_starter.badge) == 1


def test_today_card_name_state_line_and_check_in() -> None:
    assert _html.count(TODAY, mockup_starter.card_name) == 1
    assert _html.count(TODAY, mockup_starter.state_line("rising")) == 1
    assert _html.count(TODAY, mockup_starter.check_in) == 1
    assert _html.count(TODAY, mockup_starter.earlier_day) == 1
    assert _html.count(TODAY, mockup_starter.undo) == 0


def test_check_in_covered_shows_status_and_undo_instead_of_the_button() -> None:
    assert _html.count(COVERED, mockup_starter.checked_in) == 1
    assert _html.count(COVERED, mockup_starter.undo) == 1
    assert _html.count(COVERED, mockup_starter.check_in) == 0


def test_earlier_day_covered_keeps_the_button_and_undoes_that_day() -> None:
    assert _html.count(EARLIER, mockup_starter.check_in) == 1
    assert _html.count(EARLIER, mockup_starter.undo_earlier("monday")) == 1
    assert _html.count(EARLIER, mockup_starter.undo) == 0
    assert _html.count(EARLIER, mockup_starter.earlier_day) == 0


def test_drawer_lists_feeds_setup_and_milestones() -> None:
    assert _html.count(DRAWER, mockup_starter.drawer) == 1
    assert _html.count(DRAWER, mockup_starter.drawer_close) == 1
    assert _html.count(DRAWER, mockup_starter.state_line("rising")) >= 1
    assert _html.count(DRAWER, mockup_starter.achievements_list) == 3
    assert _html.count(DRAWER, mockup_starter.rows(mockup_starter.drawer)) == 7 + 10 + 4


def test_milestone_toast_has_the_milestones_link() -> None:
    assert _html.count(TOAST, mockup_starter.toast) == 1
    assert _html.count(TOAST, mockup_starter.toast_milestones) == 1
    assert _html.count(TODAY, mockup_starter.toast_milestones) == 0


def test_welcome_dialog_meets_levi_with_two_actions() -> None:
    assert _html.count(WELCOME, mockup_starter.welcome_dialog) == 1
    assert _html.count(WELCOME, mockup_starter.welcome_title) == 1
    assert _html.count(WELCOME, mockup_starter.say_hi) == 1
    assert _html.count(WELCOME, mockup_starter.hide_it) == 1


def test_preferences_starter_card_has_the_switch_and_the_name_field() -> None:
    assert _html.count(PREFERENCES, mockup_starter.starter_form) == 1
    assert _html.count(PREFERENCES, mockup_starter.starter_group) == 1
    assert _html.count(PREFERENCES, mockup_starter.starter_option("shown")) == 1
    assert _html.count(PREFERENCES, mockup_starter.starter_option("hidden")) == 1
    assert _html.count(PREFERENCES, mockup_starter.starter_name) == 1
    assert _html.resolve_one(PREFERENCES, mockup_starter.starter_name)["value"] == "Levi"
    hidden = _html.resolve_one(PREFERENCES_OFF, mockup_starter.starter_option("hidden"))
    assert hidden["aria-pressed"] == "true"
