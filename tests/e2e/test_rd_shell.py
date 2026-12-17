"""New app shell journeys on either target (T-UR02; ADR-0106, ADR-0107).

``--target=mockup`` runs them against the handoff (``pages/today.html`` and
``pages/settings/preferences.html``); the default target runs them against the
dev placeholder page ``/dev/shell`` that extends ``layouts/base.html``.
"""

from __future__ import annotations

import re
from typing import Any

import pytest

from tests.e2e.mockup_target import Journey
from tests.ui_map import (
    entries,
    ledger as ledger_map,
    plan as plan_map,
    rd_shell as shell,
    settings as settings_map,
)
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

# nav label -> (route the app link points at, handoff page suffix)
_NAV = {
    "today": ("/today", "pages/today.html"),
    "ledger": ("/ledger", "pages/ledger/actual.html"),
    "plan": ("/plan", "pages/plan/budget.html"),
    "accounts": ("/accounts", "pages/accounts.html"),
}


def _url_matches(journey: Journey, label: str) -> re.Pattern[str]:
    route, page = _NAV[label]
    tail = page if journey.target == "mockup" else route
    return re.compile(re.escape(tail) + r"$")


def _today_keys(journey: Journey) -> str:
    """The handoff board uses ``g o`` for Today; the app uses ``g t`` (ADR-0147 section 5)."""
    return "g o" if journey.target == "mockup" else "g t"


def _loc(journey: Journey, locator: Any) -> Any:
    return to_playwright(journey.page, locator)


def test_regions_and_dialog_roots_are_on_the_page(journey: Journey) -> None:
    journey.goto("/dev/shell")
    for root in (shell.modal_root, shell.drawer_root, shell.toast_root, shell.flash_region):
        assert _loc(journey, root).count() == 1
    assert _loc(journey, shell.main).count() == 1
    assert _loc(journey, shell.palette).count() == 1
    assert _loc(journey, shell.shortcuts).count() == 1
    assert _loc(journey, shell.palette_dialog).is_visible() is False
    assert _loc(journey, shell.shortcuts_dialog).is_visible() is False


def test_skip_link_is_first_tab_stop_and_targets_main(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("Tab")
    link = _loc(journey, shell.skip_link)
    assert link.evaluate("el => el === document.activeElement") is True
    assert link.get_attribute("href") == "#main"
    assert _loc(journey, shell.main).get_attribute("id") == "main"


def test_desktop_rail_shows_four_links_and_hides_tab_bar(journey: Journey) -> None:
    journey.page.set_viewport_size({"width": 1280, "height": 800})
    journey.goto("/dev/shell")
    assert _loc(journey, shell.header).is_visible()
    assert _loc(journey, shell.nav_desktop).is_visible()
    assert _loc(journey, shell.nav_phone).is_visible() is False
    for label in _NAV:
        assert _loc(journey, shell.nav_link(label)).is_visible(), label
    assert _loc(journey, shell.nav_link("today")).get_attribute("aria-current") == "page"
    assert _loc(journey, shell.nav_link("ledger")).get_attribute("aria-keyshortcuts") == "g l"
    assert _loc(journey, shell.nav_link("today")).get_attribute("aria-keyshortcuts") == _today_keys(
        journey
    )


def test_phone_shows_tab_bar_and_hides_desktop_rail(journey: Journey) -> None:
    journey.page.set_viewport_size({"width": 375, "height": 800})
    journey.goto("/dev/shell")
    assert _loc(journey, shell.nav_phone).is_visible()
    assert _loc(journey, shell.nav_desktop).is_visible() is False
    for label in _NAV:
        assert _loc(journey, shell.tab_link(label)).is_visible(), label


@pytest.mark.parametrize("label", ["ledger", "plan", "accounts"])
def test_rail_link_navigates(journey: Journey, label: str) -> None:
    journey.goto("/dev/shell")
    _loc(journey, shell.nav_link(label)).click()
    journey.page.wait_for_url(_url_matches(journey, label))


def test_go_to_shortcut_navigates(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("g")
    journey.page.keyboard.press("l")
    journey.page.wait_for_url(_url_matches(journey, "ledger"))


@pytest.mark.parametrize(
    ("second", "label"), [("t", "today"), ("l", "ledger"), ("p", "plan"), ("a", "accounts")]
)
def test_go_to_shortcut_reaches_each_destination(journey: Journey, second: str, label: str) -> None:
    start = "/accounts" if label == "today" else "/dev/shell"
    journey.goto(start)
    journey.page.keyboard.press("g")
    journey.page.keyboard.press(second)
    journey.page.wait_for_url(_url_matches(journey, label))


def test_go_to_settings_shortcut(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the handoff settings link carries no shortcut")
    journey.goto("/dev/shell")
    journey.page.keyboard.press("g")
    journey.page.keyboard.press("s")
    journey.page.wait_for_url(re.compile(r"/settings$"))


def test_n_opens_new_entry_dialog_in_place(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the dialog comes from the server")
    journey.goto("/ledger")
    assert journey.page.evaluate("typeof window.htmx") == "object"
    journey.page.keyboard.press("n")
    _loc(journey, entries.dialog).wait_for(state="visible")
    assert journey.page.url.endswith("/ledger")
    journey.page.keyboard.press("Escape")
    assert (
        _loc(journey, entries.dialog).count() == 0 or not _loc(journey, entries.dialog).is_visible()
    )


def test_n_is_ignored_while_typing_in_a_field(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the ledger filter bar is the app template")
    journey.goto("/ledger")
    _loc(journey, ledger_map.filter_search).focus()
    journey.page.keyboard.type("nn")
    assert _loc(journey, ledger_map.filter_search).input_value() == "nn"
    assert _loc(journey, entries.dialog).count() == 0


def test_bracket_keys_cycle_plan_tabs(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: tab hrefs differ in the handoff")
    journey.goto("/plan?tab=budget")
    journey.page.keyboard.press("]")
    journey.page.wait_for_url(re.compile(r"/plan\?tab=year$"))
    assert _loc(journey, plan_map.plan_tab("year")).get_attribute("aria-current") == "page"
    journey.page.keyboard.press("[")
    journey.page.wait_for_url(re.compile(r"/plan\?tab=budget$"))
    journey.page.keyboard.press("[")
    journey.page.wait_for_url(re.compile(r"/plan\?tab=analytics$"))


def test_bracket_keys_cycle_settings_tabs(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: tab hrefs differ in the handoff")
    journey.goto("/settings?tab=categories")
    journey.page.keyboard.press("]")
    journey.page.wait_for_url(re.compile(r"/settings\?tab=fx$"))
    assert (
        _loc(journey, settings_map.settings_tab("Currency & FX")).get_attribute("aria-current")
        == "page"
    )
    journey.page.keyboard.press("[")
    journey.page.wait_for_url(re.compile(r"/settings\?tab=categories$"))


def test_arrow_keys_move_the_plan_period(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the period nav is the app template")
    journey.goto("/plan?tab=budget")
    before = _loc(journey, plan_map.period_label).inner_text()
    next_href = _loc(journey, plan_map.period_next).get_attribute("href")
    prev_href = _loc(journey, plan_map.period_prev).get_attribute("href")
    assert next_href != prev_href
    journey.page.keyboard.press("ArrowRight")
    journey.page.wait_for_url(re.compile(re.escape(str(next_href)) + r"$"))
    assert _loc(journey, plan_map.period_label).inner_text() != before
    moved_url = journey.page.url
    journey.page.keyboard.press("ArrowLeft")
    journey.page.wait_for_url(lambda url: url != moved_url)
    assert _loc(journey, plan_map.period_label).inner_text() == before


def test_meta_k_opens_palette(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("Meta+k")
    assert _loc(journey, shell.palette_dialog).is_visible()
    assert _loc(journey, shell.palette_input).evaluate("el => el === document.activeElement")
    journey.page.keyboard.press("Escape")
    assert _loc(journey, shell.palette_dialog).is_visible() is False


def test_palette_opens_filters_and_goes(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("Control+k")
    assert _loc(journey, shell.palette_dialog).is_visible()
    assert _loc(journey, shell.palette_input).evaluate("el => el === document.activeElement")
    assert _loc(journey, shell.palette_options).count() == 7
    _loc(journey, shell.palette_input).fill("ledg")
    assert _loc(journey, shell.palette_options).count() == 1
    assert _loc(journey, shell.palette_option("Go to Ledger")).is_visible()
    journey.page.keyboard.press("Enter")
    journey.page.wait_for_url(_url_matches(journey, "ledger"))


def test_palette_lists_today_with_its_keys(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("Control+k")
    today = _loc(journey, shell.palette_option("Go to Today"))
    assert today.inner_text().split() == ["Go", "to", "Today", *_today_keys(journey).split()]


def test_palette_escape_closes(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("Control+k")
    journey.page.keyboard.press("Escape")
    assert _loc(journey, shell.palette_dialog).is_visible() is False


def test_question_mark_opens_shortcuts_and_escape_closes(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("?")
    assert _loc(journey, shell.shortcuts_dialog).is_visible()
    journey.page.keyboard.press("Escape")
    assert _loc(journey, shell.shortcuts_dialog).is_visible() is False


def test_slash_focuses_ledger_search_and_typing_fills_it(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the ledger filter bar is the app template")
    journey.goto("/ledger")
    search = _loc(journey, ledger_map.filter_search)
    journey.page.keyboard.press("/")
    assert search.evaluate("el => el === document.activeElement")
    journey.page.keyboard.type("rent")
    assert search.input_value() == "rent"
    assert search.evaluate("el => el.type") == "search"


def test_slash_without_search_field_does_nothing(journey: Journey) -> None:
    journey.goto("/dev/shell")
    journey.page.keyboard.press("/")
    assert journey.page.evaluate("document.activeElement === document.body")


def test_help_menu_opens_shortcuts_and_close_button(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the help menu is the feedback feature (T-FB20)")
    journey.goto("/dev/shell")
    _loc(journey, shell.help_button).click()
    _loc(journey, shell.help_menu_shortcuts).click()
    assert _loc(journey, shell.shortcuts_dialog).is_visible()
    _loc(journey, shell.shortcuts_close).click()
    assert _loc(journey, shell.shortcuts_dialog).is_visible() is False


def test_help_menu_rows_arrows_and_escape_returns_focus(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the help menu is the feedback feature (T-FB20)")
    journey.goto("/dev/shell")
    page: Any = journey.page
    button = _loc(journey, shell.help_button)
    button.click()
    texts = [" ".join(t.split()) for t in _loc(journey, shell.help_menu_rows).all_inner_texts()]
    assert texts == [
        "take the guide",
        "keyboard shortcuts ?",
        "send feedback f",
        "your reports",
        "settings g s",
        "sign out",
    ]
    assert button.get_attribute("aria-expanded") == "true"
    assert _loc(journey, shell.help_menu_take_guide).evaluate("el => el === document.activeElement")
    page.keyboard.press("ArrowDown")
    assert _loc(journey, shell.help_menu_shortcuts).evaluate("el => el === document.activeElement")
    page.keyboard.press("ArrowDown")
    assert _loc(journey, shell.help_menu_feedback).evaluate("el => el === document.activeElement")
    page.keyboard.press("ArrowDown")
    assert _loc(journey, shell.help_menu_reports).evaluate("el => el === document.activeElement")
    assert _loc(journey, shell.help_menu_reports).get_attribute("href") == "/settings/feedback"
    page.keyboard.press("Escape")
    assert _loc(journey, shell.help_menu).is_visible() is False
    assert button.evaluate("el => el === document.activeElement")
    assert button.get_attribute("aria-expanded") == "false"


def test_help_menu_send_feedback_opens_dialog(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the help menu is the feedback feature (T-FB20)")
    journey.goto("/dev/shell")
    _loc(journey, shell.help_button).click()
    _loc(journey, shell.help_menu_feedback).click()
    assert _loc(journey, shell.feedback_dialog).is_visible()
    assert _loc(journey, shell.help_menu).is_visible() is False


def test_f_opens_feedback_but_not_in_search_or_over_a_dialog(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the f shortcut is the feedback feature (T-FB20)")
    page: Any = journey.page
    journey.goto("/ledger")
    page.keyboard.press("/")
    page.keyboard.type("fff")
    assert _loc(journey, ledger_map.filter_search).input_value() == "fff"
    assert _loc(journey, shell.feedback_dialog).is_visible() is False
    journey.goto("/dev/shell")
    page.keyboard.press("?")
    assert _loc(journey, shell.shortcuts_dialog).is_visible()
    page.keyboard.press("f")
    assert _loc(journey, shell.feedback_dialog).is_visible() is False
    page.keyboard.press("Escape")
    page.keyboard.press("f")
    assert _loc(journey, shell.feedback_dialog).is_visible()


def test_phone_help_sheet_swaps_to_feedback_and_closes_with_focus_return(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the help sheet is the feedback feature (T-FB20)")
    page: Any = journey.page
    page.set_viewport_size({"width": 375, "height": 800})
    journey.goto("/dev/shell")
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
    button = _loc(journey, shell.help_button)
    button.click()
    assert _loc(journey, shell.help_sheet).is_visible()
    assert _loc(journey, shell.help_sheet_rows).count() == 6
    assert _loc(journey, shell.help_sheet_caption).inner_text() == "MENU"
    _loc(journey, shell.help_sheet_close).click()
    assert _loc(journey, shell.help_sheet).is_visible() is False
    assert button.evaluate("el => el === document.activeElement")
    button.click()
    page.keyboard.press("Escape")
    assert _loc(journey, shell.help_sheet).is_visible() is False
    button.click()
    _loc(journey, shell.help_sheet_feedback).click()
    assert _loc(journey, shell.help_sheet).is_visible() is False
    assert _loc(journey, shell.feedback_dialog).is_visible()


def test_theme_switch_sets_and_persists_theme(journey: Journey) -> None:
    journey.goto("/dev/shell?view=theme")
    page: Any = journey.page
    _loc(journey, shell.theme_option("dark")).click()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert _loc(journey, shell.theme_option("dark")).get_attribute("aria-pressed") == "true"
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert _loc(journey, shell.theme_option("dark")).get_attribute("aria-pressed") == "true"
    _loc(journey, shell.theme_option("light")).click()
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    assert page.evaluate("window.localStorage.getItem('rd-theme')") == "light"


@pytest.mark.parametrize("width", [320, 375, 390, 1024, 1440])
def test_header_is_one_row_and_the_brand_is_never_covered(journey: Journey, width: int) -> None:
    """T-MT82: one header row; no action overlaps the brand."""
    if journey.target == "mockup":
        pytest.skip("app-only: the one-menu header is the starter follow-up (T-MT82)")
    page: Any = journey.page
    page.set_viewport_size({"width": width, "height": 800})
    journey.goto("/today")
    boxes = page.evaluate(
        """() => {
          const rect = (el) => {
            const r = el.getBoundingClientRect();
            return [r.left, r.top, r.right, r.bottom];
          };
          const brand = rect(document.querySelector('.rd-brand'));
          const actions = [...document.querySelectorAll('.rd-topbar__actions > *')]
            .filter((el) => el.getClientRects().length).map(rect);
          return { brand, actions };
        }"""
    )
    left, top, right, bottom = boxes["brand"]
    assert boxes["actions"], "the header has actions"
    for a_left, a_top, a_right, a_bottom in boxes["actions"]:
        overlap = a_left < right and a_right > left and a_top < bottom and a_bottom > top
        assert not overlap, (width, boxes)
    if width >= 375:
        tops = {round(t) for _, t, _, _ in boxes["actions"]}
        assert max(tops) - min(tops) <= 12, (width, "actions on more than one row", boxes)
        assert boxes["actions"][-1][1] < bottom and boxes["actions"][-1][3] > top, (width, boxes)
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


def test_menu_sign_out_posts_logout_and_lands_on_login(journey: Journey) -> None:
    if journey.target == "mockup":
        pytest.skip("app-only: the one-menu header is the starter follow-up (T-MT82)")
    journey.goto("/today")
    _loc(journey, shell.help_button).click()
    _loc(journey, shell.sign_out).click()
    journey.page.wait_for_url(re.compile(r"/auth/login"))
