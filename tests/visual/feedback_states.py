"""Feedback states of the snapshot suite (T-FB27, ADR-0154): the clicks a user makes.

The dialog is opened with its key (``f``), the menu and the sheet with the header ``?`` the way
``help-menu.js`` wires them (a menu from 768 px, a sheet below). The page is already loaded.
"""

from __future__ import annotations

from typing import Final

from playwright.sync_api import Page

_TIMEOUT_MS: Final = 15000
_HELP_BUTTON: Final = "button[data-js='help-menu']"


def attach_ticked_dialog(page: Page) -> None:
    """The feedback dialog open with "attach this page" ticked; its masking hint is always shown."""
    page.keyboard.press("f")
    page.wait_for_selector("#feedback[open]", timeout=_TIMEOUT_MS)
    page.check("#fb-attach")
    page.mouse.move(0, 0)  # no hover edge on the box under the pointer


def help_menu_open(page: Page) -> None:
    """The header ``?`` menu (desktop): shortcuts, send feedback, your reports."""
    page.click(_HELP_BUTTON)
    page.wait_for_selector("#help-menu:not([hidden])", timeout=_TIMEOUT_MS)
    page.mouse.move(0, 0)


def help_sheet_open(page: Page) -> None:
    """The ``?`` on a phone opens the help sheet with the same rows."""
    page.click(_HELP_BUTTON)
    page.wait_for_selector("#help-sheet[open]", timeout=_TIMEOUT_MS)
    page.mouse.move(0, 0)
