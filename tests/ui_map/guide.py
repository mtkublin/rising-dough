"""The guide card and its page marks (T-UG25, ADR-0192, ADR-0106 section 2).

Boards: docs/design/guide/.

One owner for the card locators: the card (`aside` named Guide inside `#guide-card`), its top line
and pill, its action buttons, the starter's fed line, and the page marks (the ringed control and the
numbered tour slots). The entry surfaces (welcome dialog, notice slot, stop confirm) live in
``tests.ui_map.guide_entry`` and are re-exported here by role. No CSS class locators.

The top line (``4 of 15 · log what happened``) has no role of its own: the minimised pill carries
it as its accessible name (``Guide, 4 of 15 · ...``), and ``get_by_label`` reads that name whether
or not the pill is drawn (it shows only while a dialog is open below 1200 px), so
``card_top_line`` and ``pill`` are that one element. The ringed control is named by the card's
``data-guide-ring`` key; a test names the control itself by its own role (``ring_target`` holds
the key).
"""

from __future__ import annotations

import re

from tests.ui_map import guide_entry
from tests.ui_map.locator import Locator, by_id, by_testid, label, role

_card_root = by_id("guide-card")

card = role("complementary", "Guide", exact=True).inside(_card_root)  # `data-guide-step` rides here
pill = label("Guide, ").inside(_card_root)
card_top_line = pill  # the top line is the pill's name: "Guide, 3 of 15 · give it a shape"
ring_target = _card_root  # holds `data-guide-ring`: the key of the control the card points at
where = by_testid("guide-where")  # the arrival header: "now on Categories" (#777)
pill_text = by_testid("guide-pill-text")  # the paused run's pill: "guide · 11 of 15 · resume"
window = by_testid("guide-window")  # step 7's window box: "On payday: ..." and the calendar line
fed_line = by_testid("guide-fed")  # the starter-only line "First entry · Levi is fed"

# Entry surfaces, by role and accessible name (see guide_entry).
welcome = guide_entry.welcome_dialog
notice = role("status").inside(guide_entry.notice_slot)


def card_action(name: str) -> Locator:
    """A button of the card (`next`, `skip`, `back`, `pause`, `finish`, ...)."""
    return role("button", name, exact=True).inside(card)


# the forward button: `next`, or `next: Ledger` when the next step is on another page (#778, D6)
NEXT_NAME = re.compile(r"^next(: .+)?$")


def next_action() -> Locator:
    """The card's forward button, whatever page it names."""
    return role("button", NEXT_NAME).inside(card)


card_close = role("button", "close", exact=True).inside(card)  # the overlay tour card's close


def card_link(name: str) -> Locator:
    """A link of the card (`continue: Budget`, `done`)."""
    return role("link", name, exact=True).inside(card)


def pin(n: int) -> Locator:
    """The spotlight hole the page draws for tour slot ``n`` (the numbered pin of the card)."""
    return by_testid(f"guide-hole-{n}")
