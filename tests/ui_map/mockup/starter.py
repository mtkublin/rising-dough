"""Starter surfaces against the handoff markup (``docs/design/goals-starter/pages/``; T-GS25).

Same names as ``tests.ui_map.starter``. Handoff differences, by name: the badge, the check-in,
undo and welcome actions are links (the app's are buttons); the drawer lists carry no accessible
name (three ``ul`` in the order feeds, getting set up, milestones); the badge has no id; the
preferences card comes from ``tests.ui_map.mockup.settings``.
"""

from __future__ import annotations

from tests.ui_map import starter as _app
from tests.ui_map.locator import Locator, role
from tests.ui_map.mockup import settings as _settings

# --- Preferences starter card (owned by settings, T-GS19b; one locator, one owner) ---
starter_form = _settings.starter_form
starter_group = _settings.starter_group
starter_name = _settings.starter_name
starter_name_error = _settings.starter_name_error
starter_option = _settings.starter_option
starter_status = _settings.starter_status

# --- header badge and drawer ---
badge = role("link", "Levi is rising. Open starter", exact=True)
badge_slot = _app.badge_slot  # the handoff has no refetching wrapper; the app id stands
drawer = role("dialog", "Rising nicely")  # the handoff drawer is named by its state line
drawer_close = role("link", "Close", exact=True).inside(drawer)
# The handoff lists have no accessible name: all three are plain lists inside the drawer.
feeds_list = role("list").inside(drawer)
setup_list = role("list").inside(drawer)
achievements_list = role("list").inside(drawer)
feeds_empty_link = _app.feeds_empty_link  # the goals-starter drawer always lists feeds
toast = role("status", "Levi's fed")  # the handoff toast text; the page has another status
toast_milestones = role("link", "milestones", exact=True).inside(toast)


def rows(scope: Locator) -> Locator:
    return _app.rows(scope)


# --- Today card ---
card_name = _app.card_name
log_something = _app.log_something  # no handoff page shows the dormant control


def state_line(state: str, *, name: str = "Levi") -> Locator:
    return _app.state_line(state, name=name)


check_in = role("link", "[ nothing to log today ]", exact=True)
earlier_day = _app.earlier_day  # drawn as an inert button on today.html
checked_in = _app.checked_in
undo = role("link", "Undo today's check-in", exact=True)


def undo_earlier(weekday: str) -> Locator:
    return role("link", f"Undo {weekday}'s check-in", exact=True)


# --- welcome dialog ---
welcome_loader = _app.welcome_loader  # the app's Today loader; the handoff pages have none
welcome_dialog = role(
    "dialog", "something new in the jar", exact=True
)  # the handoff names it by its band
welcome_title = _app.welcome_title
say_hi = role("link", "[ say hi ]", exact=True).inside(welcome_dialog)
hide_it = role("link", "hide it", exact=True).inside(welcome_dialog)
