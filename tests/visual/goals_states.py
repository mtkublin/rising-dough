"""Goals state of the snapshot suite (T-GS24): the click a user makes on the bakery shelf."""

from __future__ import annotations

from typing import Final

from playwright.sync_api import Page

_TIMEOUT_MS: Final = 15000
_LOAF: Final = ".rd-shelf__loaf"


def open_first_loaf(page: Page) -> None:
    """The first loaf of the shelf opened: its tip shows the goal and the day it was reached."""
    page.click(_LOAF)
    page.wait_for_selector(f"{_LOAF}[aria-expanded='true']", timeout=_TIMEOUT_MS)
    page.mouse.move(0, 0)
