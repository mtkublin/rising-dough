"""Starter header badge and drawer (T-GS15b, S1.8; handoff goals-starter pages/starter/drawer).

The badge is ``#starter-badge`` (its ``span.rd-starter--badge`` carries ``data-state`` and, while
a feed is unseen, ``data-fed``); milestone toasts are out-of-band ``status`` elements. The drawer
is the ``#starter-drawer`` dialog with two milestone lists and the recent feeds list.
"""

from __future__ import annotations

from tests.ui_map.locator import Locator, by_id, role

badge = by_id("starter-badge")
drawer = by_id("starter-drawer")
drawer_close = role("button", "Close", exact=True).inside(drawer)
feeds_list = role("list", "Recent feeds", exact=True).inside(drawer)
setup_list = role("list", "Getting set up", exact=True).inside(drawer)
achievements_list = role("list", "Milestones", exact=True).inside(drawer)
toast = role("status")


def rows(scope: Locator) -> Locator:
    """The list items of a drawer list."""
    return role("listitem").inside(scope)
