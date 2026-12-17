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
            "Levi, up close",
            (
                PinCopy(
                    1,
                    "mood",
                    "Levi's mood.",
                    "Rises when you keep the app up to date, sinks when it's left alone. "
                    "Never because of how much you spend.",
                ),
                PinCopy(2, "recent-feeds", "Recent feeds.", "What fed Levi lately."),
                PinCopy(
                    3,
                    "setup",
                    "Getting set up.",
                    "First steps in the app; the open one says where to do it.",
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
                    "Close matches by date and amount come first. Linking marks this month "
                    "paid; nothing is counted twice.",
                ),
                PinCopy(3, "promote", "Promote instead", "if it isn't in the ledger yet."),
            ),
        ),
        "new-entry": PageTourCopy(
            "overlay_new_entry",
            "One button for all of it",
            (
                PinCopy(
                    1,
                    "kind",
                    "Kind.",
                    "Happened is money that moved. Planned is a one-off still to come. "
                    "Repeats is a rule, like rent.",
                ),
                PinCopy(
                    2,
                    "direction",
                    "Direction.",
                    "The category sets it: expense, income, or a transfer between your accounts.",
                ),
                PinCopy(
                    3,
                    "amount",
                    "The amount.",
                    "Type it plain; the sign follows the direction. Press N anywhere to open this.",
                ),
            ),
        ),
        "feedback": PageTourCopy(
            "overlay_feedback",
            "Tell us what broke",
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
                    "A picture of the page, with amounts, names and notes masked, so we can "
                    "see what you saw. Replies show under Settings \u203a feedback.",
                ),
            ),
        ),
    }
)
OVERLAY_TOP_LINES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "starter-drawer": "your starter",
        "paid-by": "paid by existing",
        "new-entry": "new entry",
        "feedback": "send feedback",
    }
)
