"""Cases of the accepted-UI snapshot suite (T-UR98, ADR-0154 section 1-2).

One table, no copy of the reference mapping: page routes come from ``reference_map.PAGE_ROUTES`` /
``SURFACE_ROUTES``, dialog routes from ``handoff_openers.OPENERS`` and
``reference_map.OVERLAY_DIALOGS``,
click states from ``handoff_clicks.CLICK_RECIPES``. Data: the handoff base seed at the frozen date.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from playwright.sync_api import Page

from tests.visual.feedback_states import (
    attach_ticked_dialog,
    help_menu_open,
    help_sheet_open,
)
from tests.visual.goals_states import open_first_loaf
from tests.visual.handoff import THEMES, VIEWPORTS
from tests.visual.handoff_clicks import Recipe
from tests.visual.reference_map import (
    ANONYMOUS_PAGES,
    EXTENSION_ROUTES,
    GOAL_ALLOCATE,
    GOAL_ENVELOPE,
    GOAL_NET_WORTH,
    GOALS_TAB,
    LEDGER_BOARD,
    OVERLAY_DIALOGS,
    PAGE_ROUTES,
    SURFACE_ROUTES,
)


@dataclass(frozen=True)
class SnapshotCase:
    """One screenshot target: a page route, optionally with a dialog or click state on top."""

    name: str
    route: str
    anonymous: bool = False
    dialog_page: str | None = None  # handoff overlay page whose opener/recipe is applied
    # Feedback states (T-FB27) have no handoff overlay page: their own opener, sink and viewports.
    dialog_url: str | None = None  # a dialog route fetched into #modal-root
    recipe: Recipe | None = None  # the clicks a user makes on the loaded page
    reports: bool | None = None  # the recording sink holds the seeded reports (True) or none
    viewports: tuple[str, ...] | None = None  # None = every viewport
    modifiers: tuple[str, ...] = ()  # handoff seed modifiers: its own DB and server (T-GS24)


_PREFIX: Final = "pages/overlays/"


def _page(name: str, handoff_page: str) -> SnapshotCase:
    return SnapshotCase(name, PAGE_ROUTES[handoff_page], anonymous=handoff_page in ANONYMOUS_PAGES)


def _dialog(name: str, overlay: str, base: str) -> SnapshotCase:
    return SnapshotCase(name, base, dialog_page=f"{_PREFIX}{overlay}.html")


PAGES: Final = (
    SnapshotCase("today", SURFACE_ROUTES["today"]),
    SnapshotCase("ledger", LEDGER_BOARD),
    SnapshotCase("ledger-upcoming", EXTENSION_ROUTES["pages/ledger/upcoming.html"]),
    SnapshotCase("ledger-upcoming-next", EXTENSION_ROUTES["pages/ledger/upcoming--next.html"]),
    SnapshotCase("plan-rules", EXTENSION_ROUTES["pages/plan/rules.html"]),
    _page("ledger-deleted", "pages/ledger/recently-deleted.html"),
    SnapshotCase("plan-budget", "/plan?tab=budget&year=2026&month=10"),
    _page("plan-year", "pages/plan/year.html"),
    _page("plan-forecast", "pages/plan/forecast.html"),
    _page("plan-analytics", "pages/plan/analytics.html"),
    SnapshotCase("accounts", SURFACE_ROUTES["accounts"]),
    _page("settings-prefs", "pages/settings/preferences.html"),
    SnapshotCase("settings-categories", "/settings?tab=categories"),
    _page("settings-fx", "pages/settings/currency-fx.html"),
    _page("settings-security", "pages/settings/security.html"),
    _page("settings-users", "pages/settings/users.html"),
    _page("login", "pages/auth/login.html"),
    _page("invite", "pages/auth/invite.html"),
    _page("invite-invalid", "pages/auth/invite--invalid.html"),
    SnapshotCase("error-404", SURFACE_ROUTES["errors"]),
    _page("error-422", "pages/errors/422.html"),
)
DIALOGS: Final = (
    _dialog("add-happened", "new-entry--happened", "/today"),
    _dialog("add-planned", "new-entry--planned", "/today"),
    _dialog("add-repeats", "new-entry--repeats-fixed", "/today"),
    _dialog("edit-transaction", "edit-transaction", LEDGER_BOARD),
    _dialog("new-account", "new-account", "/accounts"),
    _dialog("reconcile", "reconcile", "/accounts"),
    _dialog("set-budget", "override--budget-month", "/plan?tab=budget&year=2026&month=10"),
    _dialog("override", "override--occurrence", "/ledger?view=upcoming"),
    _dialog("new-category", "new-category", "/settings?tab=categories"),
    _dialog("palette", "command-palette", "/today"),
)
GOALS: Final = (
    SnapshotCase("plan-goals", GOALS_TAB),
    SnapshotCase("plan-goals-empty", GOALS_TAB, modifiers=("goals-empty",)),
    SnapshotCase("plan-goals-shelf", GOALS_TAB, recipe=open_first_loaf),
    SnapshotCase("goal-detail-envelope", GOAL_ENVELOPE),
    SnapshotCase("goal-detail-networth", GOAL_NET_WORTH),
    SnapshotCase("goal-allocate", GOALS_TAB, dialog_url=GOAL_ALLOCATE),
    SnapshotCase(
        "accounts-over-allocated", SURFACE_ROUTES["accounts"], modifiers=("over-allocated",)
    ),
)
_REPORTS: Final = "/settings/feedback"
FEEDBACK: Final = (
    SnapshotCase("feedback-dialog", "/today", recipe=attach_ticked_dialog),
    SnapshotCase("help-menu", "/today", recipe=help_menu_open, viewports=("1440",)),
    SnapshotCase("help-sheet", "/today", recipe=help_sheet_open, viewports=("375",)),
    SnapshotCase("settings-feedback", _REPORTS, reports=True),
    SnapshotCase("settings-feedback-empty", _REPORTS, reports=False),
    # Report 3 of ``seeded_reports``: in progress, with a note from the team.
    SnapshotCase("feedback-report", _REPORTS, dialog_url=f"{_REPORTS}/3", reports=True),
)
STARTER: Final = (
    SnapshotCase("today-starter-dormant", SURFACE_ROUTES["today"], modifiers=("starter-dormant",)),
    SnapshotCase("starter-drawer", "/today", dialog_url="/starter"),
    SnapshotCase(
        "settings-preferences-starter",
        PAGE_ROUTES["pages/settings/preferences.html"],
        modifiers=("starter-named",),
    ),
)
_GUIDE_TIMEOUT_MS: Final = 15000


def _say_hi(page: Page) -> None:
    """Meet Levi answered with ``[ say hi ]``: the guide welcome follows it (T-UG15).

    The case's server lives for the whole module and the answer is stored, so from the second
    shot on Today opens the guide welcome directly: click only when Meet Levi is up.
    """
    page.wait_for_selector(
        "#starter-welcome[open], #guide-welcome[open]", timeout=_GUIDE_TIMEOUT_MS
    )
    if page.query_selector("#starter-welcome[open]") is not None:
        page.click("#starter-welcome button:has-text('say hi')")
    page.wait_for_selector("#guide-welcome[open]", timeout=_GUIDE_TIMEOUT_MS)
    page.mouse.move(0, 0)


def _tour_this_page(page: Page) -> None:
    """Header ``?`` then "tour this page": the page tour card (menu from 768 px, a sheet below)."""
    page.click("button[data-js='help-menu']")
    page.click("[data-guide-tour]:visible")
    page.wait_for_selector(".rd-guide-card", timeout=_GUIDE_TIMEOUT_MS)
    page.mouse.move(0, 0)


def _dialog_with_card(page: Page) -> None:
    """The new-entry dialog open over the running guide: the card moves aside or becomes a pill."""
    page.evaluate(
        "url => window.htmx.ajax('GET', url, {target: '#modal-root', swap: 'innerHTML'})",
        OVERLAY_DIALOGS["pages/overlays/new-entry--happened.html"],
    )
    page.wait_for_selector("body[data-guide-dialog='open']", timeout=_GUIDE_TIMEOUT_MS)
    page.mouse.move(0, 0)


# Seed modifiers `guide-*` (handoff_seed): the guide row of the owner in a named state.
GUIDE: Final = (
    SnapshotCase("guide-card-fed", "/accounts", modifiers=("guide-account",)),
    SnapshotCase("guide-spotlight", "/today", modifiers=("guide-today",)),
    SnapshotCase(
        "guide-pill-dialog", "/ledger", modifiers=("guide-entry",), recipe=_dialog_with_card
    ),
    SnapshotCase("guide-welcome", "/today", modifiers=("guide-welcome",), recipe=_say_hi),
    SnapshotCase(
        "guide-preferences",
        PAGE_ROUTES["pages/settings/preferences.html"],
        modifiers=("guide-paused",),
    ),
    SnapshotCase("guide-tour-security", "/settings/security", recipe=_tour_this_page),
)
CASES: Final = {case.name: case for case in (*PAGES, *DIALOGS, *FEEDBACK, *GOALS, *STARTER, *GUIDE)}
THEME_NAMES: Final = THEMES
VIEWPORT_NAMES: Final = tuple(VIEWPORTS)
CASE_VIEWPORTS: Final = tuple(
    (case.name, viewport)
    for case in CASES.values()
    for viewport in (case.viewports or VIEWPORT_NAMES)
)


def dialog_route(case: SnapshotCase) -> str | None:
    """Static dialog route (new-entry tabs); id-bound ones come from ``handoff_openers``."""
    if case.dialog_url is not None:
        return case.dialog_url
    return OVERLAY_DIALOGS.get(case.dialog_page or "")
