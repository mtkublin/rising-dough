"""Starter surfaces (T-GS25, ADR-0106 section 2; package docs/design/goals-starter/).

One owner for the starter locators: the header badge and drawer (T-GS15b, S1.8), the Today card
and its check-in line (S1.3, spec starter-checkin-undo), the milestone toast, the welcome dialog
and the Preferences starter card. The preferences locators live in ``tests.ui_map.settings``
(T-GS19b) and are re-exported here. The badge is ``#starter-badge`` (its ``span.rd-starter--badge``
carries ``data-state`` and, while a feed is unseen, ``data-fed``); milestone toasts are ``status``
elements. The drawer is the ``#starter-drawer`` dialog with two milestone lists and the feeds list.
``tests.ui_map.mockup.starter`` resolves the same names over the handoff pages.
"""

from __future__ import annotations

from tests.ui_map import settings as _settings
from tests.ui_map.locator import Locator, by_id, role

# --- Preferences starter card (owned by settings, T-GS19b; one locator, one owner) ---
starter_form = _settings.starter_form
starter_group = _settings.starter_group
starter_name = _settings.starter_name
starter_name_error = _settings.starter_name_error
starter_option = _settings.starter_option
starter_status = _settings.starter_status

# --- header badge and drawer ---
badge = by_id("starter-badge")
badge_slot = by_id(
    "starter-badge-slot"
)  # the refetching wrapper; stays, empty, while the starter is hidden
drawer = by_id("starter-drawer")
drawer_close = role("button", "Close", exact=True).inside(drawer)
feeds_list = role("list", "Recent feeds", exact=True).inside(drawer)
feeds_empty_link = role("link", "log something →", exact=True).inside(drawer)
setup_list = role("list", "Getting set up", exact=True).inside(drawer)
achievements_list = role("list", "Milestones", exact=True).inside(drawer)
toast = role("status")
toast_milestones = role("link", "milestones", exact=True).inside(toast)


def rows(scope: Locator) -> Locator:
    """The list items of a drawer list."""
    return role("listitem").inside(scope)


# --- Today card ---
card_name = role("heading", "Levi", level=2, exact=True)


def state_line(state: str, *, name: str = "Levi") -> Locator:
    """The card's state: the art names it ("Levi the starter, rising")."""
    return role("img", f"{name} the starter, {state}", exact=True)


check_in = role("button", "[ nothing to log today ]", exact=True)
earlier_day = role("button", "nothing on")
log_something = role("link", "[ log something ]", exact=True)  # dormant: opens the new-entry dialog
checked_in = role("status", "✓ today's covered", exact=True)
undo = role("button", "Undo today's check-in", exact=True)


def undo_earlier(weekday: str) -> Locator:
    """Undo of an earlier day's check-in ("Undo monday's check-in")."""
    return role("button", f"Undo {weekday}'s check-in", exact=True)


# --- welcome dialog (Today state) ---
welcome_loader = by_id("starter-welcome-loader")  # Today: the hidden hx-get that opens it once
welcome_dialog = role("dialog", "Meet Levi.", exact=True)  # named by its heading
welcome_title = role("heading", "Meet Levi.", level=2, exact=True)
say_hi = role("button", "[ say hi ]", exact=True).inside(welcome_dialog)
hide_it = role("button", "hide it", exact=True).inside(welcome_dialog)
