"""Guide entry surfaces on Today (T-UG15, ADR-0192; boards docs/design/guide/pages/entry/).

The welcome loader (Today), the welcome dialog, the `later` and `paused` notice (one slot) and
the stop-confirm dialog. Buttons are named by their copy-deck labels.
"""

from __future__ import annotations

import re

from tests.ui_map.locator import Locator, by_id, label, role

welcome_loader = by_id("guide-welcome-loader")  # Today: hidden hx-get, 204 until the welcome is due
welcome_dialog = by_id("guide-welcome")
welcome_title = role(
    "heading", "Welcome.", level=2, exact=True
)  # the plain variant (starter hidden)
welcome_title_starter = role("heading", "Hi, I\u2019m Levi.", level=2, exact=True)  # default name


def welcome_title_named(name: str) -> Locator:
    """The starter welcome's title for a stored starter name ("Hi, I\u2019m {name}.")."""
    return role("heading", f"Hi, I\u2019m {name}.", level=2, exact=True)


welcome_name_field = label("Your starter\u2019s name \u00b7 optional", exact=True).inside(
    welcome_dialog
)
welcome_name_error = by_id("welcome-starter-name-error")
welcome_hide = role("button", "hide Levi", exact=True).inside(welcome_dialog)
welcome_chapters = role("listitem").inside(welcome_dialog)
welcome_levi_art = role("img", "Levi the starter, bubbly", exact=True).inside(welcome_dialog)
start_button = role("button", "start the guide", exact=True).inside(welcome_dialog)
later_button = role("button", "later", exact=True).inside(welcome_dialog)

notice_slot = by_id("guide-notice-slot")
notice_status = role("status").inside(notice_slot)
notice_start: Locator = role("button", "start the guide", exact=True).inside(notice_slot)
notice_not_now: Locator = role("button", "not now", exact=True).inside(notice_slot)
notice_resume: Locator = role("button", re.compile(r"^resume(: .+)?$")).inside(notice_slot)
notice_stop: Locator = role("button", "stop", exact=True).inside(notice_slot)

stop_dialog = by_id("dlg-guide-stop")
stop_title = role("heading", "Stop the guide?", level=2, exact=True).inside(stop_dialog)
keep_it = role("button", "keep going", exact=True).inside(stop_dialog)
stop_it = role("button", "stop the guide", exact=True).inside(stop_dialog)
notice_reoffer_take: Locator = role("button", "show what's new", exact=True).inside(notice_slot)
