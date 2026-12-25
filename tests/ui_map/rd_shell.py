"""New (Rising Dough) app shell: skip link, rails, header, roots, dialogs, theme.

Locators for the handoff page shell (``layouts/base.html``, T-UR02). The app
and the handoff render the same markup, so ``tests.ui_map.mockup.shell``
re-exports these names and one journey runs on both targets. The old shell
(``tests.ui_map.shell``) stays for pages still on ``base.html``.
"""

from __future__ import annotations

import re

from tests.ui_map.locator import Locator, by_id, by_testid, role

skip_link = role("link", "skip to content")
main = by_id("main")
header = role("banner")
brand_link = role("link", "Rising Dough").inside(header)

# Desktop rail (>= 768 px) and phone tab bar (< 768 px): one is hidden per width.
nav_desktop = role("navigation", "Main", exact=True)
nav_phone = role("navigation", "Main, phone", exact=True)

nav_links = role("link").inside(nav_desktop)  # the four primary destinations

new_entry = role("link", "[ new entry ]").inside(header)
tabbar_new_entry = role("link", "New entry", exact=True).inside(nav_phone)
help_button = role("button", "Menu", exact=True).inside(header)  # the header ⋮ (T-FB20, T-MT82)
help_menu = by_id("help-menu")  # desktop menu under the ⋮, hidden until opened
help_menu_rows = role("menuitem").inside(help_menu)
help_menu_take_guide = role("menuitem", "take the guide").inside(help_menu)
help_menu_resume_guide = role("menuitem", re.compile(r"^resume the guide")).inside(help_menu)
help_menu_shortcuts = role("menuitem", "keyboard shortcuts").inside(help_menu)
help_menu_feedback = role("menuitem", "send feedback").inside(help_menu)
help_menu_reports = role("menuitem", "your reports").inside(help_menu)
help_sheet = by_id("help-sheet")  # phone bottom sheet with the same rows
help_sheet_rows = role("menuitem").inside(help_sheet)
help_sheet_feedback = role("menuitem", "send feedback").inside(help_sheet)
help_sheet_caption = by_id("help-h")  # the sheet caption, MENU
help_sheet_close = role("button", "Close").inside(help_sheet)
feedback_dialog = by_id("feedback")
shortcuts_button = help_button  # re-exported by ui_map.mockup.shell; the ⋮ opens the menu
help_menu_settings = role("menuitem", "settings").inside(help_menu)  # below the separator
settings_link = help_menu_settings
sign_out = role("menuitem", "sign out").inside(help_menu)  # POST /auth/logout form button
sheet_sign_out = role("menuitem", "sign out").inside(help_sheet)

# Page-level roots, present on every page.
flash_region = by_id("flash-region")
modal_root = by_id("modal-root")
drawer_root = by_id("drawer-root")
toast_root = by_id("toast-root")

# Global dialogs, rendered once, closed.
palette = by_id("palette")
palette_dialog = role("dialog", "Command palette")
palette_input = role("combobox", "Command").inside(palette)
palette_options = role("option").inside(palette)
shortcuts = by_id("shortcuts")
shortcuts_dialog = role("dialog", "keyboard shortcuts")
shortcuts_close = role("button", "Close").inside(shortcuts)

# Theme switch (Settings > Preferences in the handoff; also on the dev shell page).
theme_switch = role("group", "theme")


def nav_link(label: str) -> Locator:
    """Desktop rail link by its label (``today``, ``ledger``, ...)."""
    return role("link", label, exact=True).inside(nav_desktop)


def tab_link(label: str) -> Locator:
    """Phone tab-bar link by its label."""
    return role("link", label, exact=True).inside(nav_phone)


def palette_option(label: str) -> Locator:
    """Command-palette row by its label (``Go to Today``)."""
    return role("option", label).inside(palette)


def theme_option(value: str) -> Locator:
    """Theme button (``system``, ``light``, ``dark``)."""
    return role("button", value, exact=True).inside(theme_switch)


# Offline state (T-UR25, ADR-0134 section 4): dev-only dialog on /dev/shell plus the
# handoff's errors/offline copy shown inside the dialog when a save gets no response.
dev_dialog_open = role("button", "open dev dialog")
dev_dialog = role("dialog", "dev note")
dev_dialog_note = role("textbox", "note").inside(dev_dialog)
dev_dialog_save = role("button", "[ save note ]").inside(dev_dialog)
offline_state = role("alert").inside(dev_dialog)
offline_retry = role("button", "retry now").inside(offline_state)
flash_saved = role("status").inside(flash_region)

# Error flash shown inside an open modal dialog (T-UR02c): app-toast.js adds the region.
in_dialog_flash = by_testid("flash-in-dialog")
in_dialog_flash_box = role("alert").inside(in_dialog_flash)

# Offline card (F4, handoff errors/offline): a request outside a form shows it in <main>.
offline_card = role("alert").inside(main)
offline_card_title = role("heading", "You\u2019re offline", level=1, exact=True).inside(
    offline_card
)
offline_card_retry = role("button", "retry now").inside(offline_card)


def with_menu_open(html: str) -> str:
    """The page with the header menu un-hidden, so its rows resolve like after a click on the ⋮."""
    return re.sub(r'(id="help-menu"[^>]*?)\s+hidden', r"\1", html)
