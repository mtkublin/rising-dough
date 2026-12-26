"""Overlay tour copy (#599), split from `guide_copy` to keep both files under the size limit."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from budget_planner.web.guide_copy import PageTourCopy, PinCopy

# The overlay tours (#599, boards tour-starter-drawer, tour-paid-by, tour-new-entry and
# tour-feedback-dialog): the card's title and numbered lines, keyed by overlay id.
OVERLAY_TOURS: Final[Mapping[str, PageTourCopy]] = MappingProxyType(
    {
        "starter-drawer": PageTourCopy(
            "overlay_starter_drawer",
            "{name}, up close",
            (
                PinCopy(
                    1,
                    "mood",
                    "{name}'s mood.",
                    "Rises when you keep the app up to date, sinks when it's left alone. "
                    "Never because of how much you spend.",
                ),
                PinCopy(2, "recent-feeds", "Recent feeds.", "What fed {name} lately."),
                PinCopy(
                    3,
                    "setup",
                    "Getting set up.",
                    "First things to do in the app. The guide walks you through them.",
                ),
                PinCopy(
                    4, "milestones", "Milestones.", "Bigger moments, like the first goal you reach."
                ),
            ),
        ),
        "paid-by": PageTourCopy(
            "overlay_paid_by",
            "Already paid it?",
            (
                PinCopy(1, "find", "Find it.", "Search the entries you already logged."),
                PinCopy(
                    2,
                    "pick",
                    "Pick one.",
                    "Entries closest in amount, then date, come first. Linking marks this item "
                    "paid, so nothing counts twice.",
                ),
                PinCopy(
                    3, "promote", "Not logged yet?", "Close this and promote the item instead."
                ),
            ),
        ),
        "new-entry": PageTourCopy(
            "overlay_new_entry",
            "One dialog for every entry",
            (
                PinCopy(
                    1,
                    "kind",
                    "Kind.",
                    "Happened is money that already moved. Planned is a one-off still to come. "
                    "Repeats saves a rule, like rent.",
                ),
                PinCopy(
                    2,
                    "direction",
                    "Direction.",
                    "The category sets it: expense, income, or Transit for a transfer between your "
                    "accounts.",
                ),
                PinCopy(
                    3,
                    "amount",
                    "The amount.",
                    "Type it as a plain number; the category decides in or out. Press N on any "
                    "page to open this dialog.",
                ),
            ),
        ),
        "feedback": PageTourCopy(
            "overlay_feedback",
            "Tell us what you found",
            (
                PinCopy(1, "type", "Type.", "A bug, or a feature you'd like."),
                PinCopy(
                    2,
                    "where",
                    "Where.",
                    "Filled in with the page you came from; change it if needed.",
                ),
                PinCopy(
                    3,
                    "attach",
                    "Attach this page.",
                    "A picture of the page with amounts, names and notes masked. Replies show in "
                    "Settings \u203a Feedback.",
                ),
            ),
        ),
    }
)
OVERLAY_TOP_LINES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "starter-drawer": "tour · your starter",
        "paid-by": "tour · paid by existing",
        "new-entry": "tour · new entry",
        "feedback": "tour · send feedback",
    }
)
