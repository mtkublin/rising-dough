"""Pins of the page tours that have no guide step behind them (#342, #350, #351, #352), wording v5.

Split out of `guide_copy` (file size, G25). Plain data, no logic; `guide_copy.PAGE_TOURS` ties each
tuple to its tour. Where v5 names a fact the view does not fill yet ({month}, {goal}: #799) the
line keeps its placeholder-free form.
"""

from __future__ import annotations

from typing import Final

from budget_planner.web.guide_copy_types import PinCopy

PLAN_YEAR_PINS: Final = (
    PinCopy(1, "year", "The year.", "Step to last year or next."),
    PinCopy(
        2,
        "month",
        "A month.",
        "Click it to change that month's amount, like more for gifts in December.",
    ),
    PinCopy(
        3,
        "marks",
        "The marks.",
        "Plain is every month (default). \u21bb is every month of that name. \u2022 is this "
        "month only.",
    ),
    PinCopy(4, "unbudgeted", "No budget yet.", "Expense categories without an amount."),
)

PLAN_ANALYTICS_PINS: Final = (
    PinCopy(
        1,
        "range",
        "Range.",
        "month is the current period; year to date and 12 months follow calendar months.",
    ),
    PinCopy(2, "category", "By category.", "What each category took, biggest first."),
    PinCopy(
        3,
        "flow",
        "In vs out.",
        "Income and spending, month by month. The current month is marked.",
    ),
    PinCopy(4, "largest", "Largest items.", "The single entries that moved the period most."),
)

PLAN_GOALS_PINS: Final = (
    PinCopy(1, "new", "New goal.", "A target, an optional date, and the accounts that hold it."),
    PinCopy(
        2,
        "goal",
        "A goal.",
        "Open it for its history, pace and where the money sits.",
    ),
    PinCopy(
        3,
        "menu",
        "The \u22ee menu.",
        "Set aside moves money onto the goal from an account; release frees it. "
        "Edit, reorder, archive or delete here too.",
    ),
    PinCopy(
        4,
        "shelf",
        "The shelf.",
        "One loaf for every goal you've reached. It stays when you archive the goal.",
        starter_only=True,  # a loaf is a dough word (GU1.8)
    ),
    PinCopy(5, "archived", "Archived.", "Goals you put away; bring one back from its menu."),
)

GOAL_DETAIL_PINS: Final = (
    PinCopy(1, "progress", "How far.", "Set aside so far, against the target."),
    PinCopy(
        2,
        "held",
        "Held in.",
        "Which accounts the money sits in. It stays there; the goal only earmarks it.",
    ),
    PinCopy(3, "pace", "Pace.", "What a month needs to hit the date, and how you're doing."),
    PinCopy(
        4,
        "history",
        "History.",
        "Every time you set money aside or released it. Fix or delete one from its menu.",
    ),
    PinCopy(
        5,
        "actions",
        "Set aside, release, edit, archive.",
        "To delete a goal, use its \u22ee menu on Goals.",
    ),
)


LEDGER_UPCOMING_PINS: Final = (
    PinCopy(
        1,
        "period",
        "The period.",
        "Step through periods, or open the picker to pick a range or show all.",
    ),
    PinCopy(
        2,
        "overdue",
        "Overdue.",
        "Stays on top until you promote it, link it with paid by existing, skip it (a rule's "
        "date) or delete it (a planned item).",
    ),
    PinCopy(
        3,
        "promote",
        "Promote.",
        "Turns a row into a happened entry. The due date and amount are filled in; change "
        "them if needed.",
        phone_lead="Promote",
        phone_text="is in the row\u2019s \u22ee menu.",
    ),
    PinCopy(
        4,
        "menu",
        "The \u22ee menu.",
        "Paid by existing links an entry you already logged. Override this month changes the "
        "amount; skip this month drops it.",
    ),
    PinCopy(
        5,
        "tags",
        "Tags.",
        "\u0192: the amount comes from a formula. \u21bb: this date has an override.",
    ),
    PinCopy(
        6,
        "type",
        "Type.",
        "Filter to planned items, rules, or overridden dates.",
        phone_lead="Type",
        phone_text="is under filters.",
    ),
)

# The deleted page keeps rows for 90 days (ledger_data) and shows when each was deleted, so
# lines 1 and 2 follow the page, not the board's "30 days" and "days left".
LEDGER_DELETED_PINS: Final = (
    PinCopy(1, "retention", "90 days.", "After that, it leaves this list and can't be restored."),
    PinCopy(2, "deleted", "Deleted.", "When you deleted each one."),
    PinCopy(3, "restore", "Restore.", "Puts it back where it was."),
)

SETTINGS_PREFS_PINS: Final = (
    PinCopy(1, "theme", "Theme.", "System follows your device; light or dark fixes it."),
    PinCopy(
        2,
        "starter",
        "{name}.",
        "Rename your starter, or hide it everywhere. Your data stays either way.",
        starter_only=True,
    ),
    PinCopy(
        3,
        "guide",
        "Guide.",
        "Take the guide or one chapter again, or resume where you paused.",
    ),
    PinCopy(
        4,
        "workspace",
        "Workspace.",
        "Base currency and timezone are set for the whole app.",
    ),
)

SETTINGS_FX_PINS: Final = (
    PinCopy(
        1,
        "rates",
        "Rates.",
        "Accounts in another currency count in your base currency at these rates.",
    ),
    PinCopy(
        2,
        "as-of",
        "As of.",
        "Spending uses the rate from each entry's own day, so past periods don't shift.",
    ),
    PinCopy(3, "refresh", "Refresh.", "Rates update by themselves once a day; nothing to do here."),
)

SETTINGS_SECURITY_PINS: Final = (
    PinCopy(
        1,
        "password",
        "Password.",
        "Change it any time. Your other devices are signed out; this one stays signed in.",
    ),
    PinCopy(
        2,
        "passkeys",
        "Passkeys.",
        "Sign in with your face or fingerprint, no password. Add one on each device, like "
        "your phone.",
    ),
    PinCopy(
        3,
        "sessions",
        "Sessions.",
        "Every device signed in. Sign one out if you don't recognise it.",
    ),
)

SETTINGS_USERS_PINS: Final = (
    PinCopy(
        1,
        "add-user",
        "Add user.",
        "Makes the account now and shows a one-time password to hand over.",
    ),
    PinCopy(2, "invite", "Invite by email.", "Sends a link; they pick their own password."),
    PinCopy(3, "role", "Role.", "Admins manage users; members don't see this page."),
    PinCopy(
        4,
        "menu",
        "The \u22ee menu.",
        "Edit name or role, reset a password, or delete a user. Each person's money stays "
        "their own.",
    ),
)

SETTINGS_FEEDBACK_PINS: Final = (
    PinCopy(
        1,
        "send",
        "Send feedback.",
        "A bug or an idea, with a picture of the page if you like. Also in the \u22ee menu on "
        "every page.",
    ),
    PinCopy(2, "report", "A report.", "Open it to see the replies."),
    PinCopy(3, "status", "Status.", "Open, planned or fixed, kept up to date for you."),
)
