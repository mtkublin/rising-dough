"""Guide card copy (ADR-0192, requirements §19): every line the card shows, as data.

Version 2 (#785): the lines equal the approved wording v5 (spec guide-rework-copy). A line whose
v5 text names a fact the view does not fill yet ({account}, {month}, ...: #799) keeps its
placeholder-free form. No logic here: `guide_view` picks and fills the lines.
Lines that name the starter take a `{name}` slot and are only used while the starter is shown,
so a hidden starter never reaches a dough word.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from budget_planner.web.guide_copy_tours import (
    GOAL_DETAIL_PINS,
    LEDGER_DELETED_PINS,
    LEDGER_UPCOMING_PINS,
    PLAN_ANALYTICS_PINS,
    PLAN_GOALS_PINS,
    PLAN_YEAR_PINS,
    SETTINGS_FEEDBACK_PINS,
    SETTINGS_FX_PINS,
    SETTINGS_PREFS_PINS,
    SETTINGS_SECURITY_PINS,
    SETTINGS_USERS_PINS,
)
from budget_planner.web.guide_copy_types import PageTourCopy, PinCopy, StepCopy

__all__ = ["PageTourCopy", "PinCopy", "StepCopy"]  # the dataclasses live in guide_copy_types


LABEL_CONTINUE: Final = "continue"  # off-path action without a short page name (#777)
LABEL_BACK: Final = "back"
LABEL_SKIP: Final = "skip"
LABEL_NEXT: Final = "next"
LABEL_PAUSE: Final = "pause"
LABEL_FINISH: Final = "finish"

DIALOG_CANCELLED: Final = "The dialog's closed, nothing was saved."
# a step's line after its dialog closed unsaved (wording v5, shared form)
CLOSED_UNSAVED: Final = "Closed without saving. Press {control} when you're ready."
SAVE_FAILED: Final = "Not saved: the app couldn't reach the server. Try again; the step stays open."
# Step -> the control the ring moves to while its dialog is open (`data-guide-target`).
DIALOG_RING: Final[Mapping[str, str]] = MappingProxyType(
    {
        "pay": "kind-repeats",
        "bill": "kind-repeats",
        "entry": "kind-happened",
        "planned": "kind-planned",
        "transfer": "kind-happened category-field",  # a happened entry in the Transit category
    }
)
FED_LINE: Final = "{fed} · {name} is fed"

TASK_KEY_THEME: Final = "theme"  # the task key `POST /guide/task` records
TASK_THEME: Final = "pick a theme"
TASK_NAME: Final = "name {name}"
TASK_NAME_HINT: Final = "optional"
TASK_THEME_HINT: Final = "system now"  # theme-switch.js writes the picked theme over it once ticked
STEP1_PASSKEY_HINT: Final = (
    "Signing in on your phone too? Add a passkey in Settings \u203a Security and skip the password."
)
STEP1_BODY_STARTER: Final = (
    "Pick how it looks; the page changes as you choose. Then {name}'s name: keep it, "
    "or give your starter one of your own."
)
STEP1_BODY_HIDDEN: Final = (
    "Pick how it looks; the page changes as you choose. "
    "{name} stays hidden; you can bring him back below."
)

ANCHOR_CHANGE: Final = "Change it in Settings \u203a Categories, under income anchor."
ANCHOR_PIN: Final = PinCopy(
    1,
    "period",
    "This period.",
    "Upcoming shows {month}, {start} \u2013 {end}. Step through periods with the arrows.",
    needs="anchor_choice",
)

_ACCOUNTS_TOUR: Final = (
    PinCopy(
        1,
        "balance",
        "Balance.",
        "What this account holds now: the amount you typed, changed by every entry since.",
    ),
    PinCopy(
        2,
        "set-aside",
        "Set aside · free.",
        "Money set aside for goals stays in the account. Free is the rest.",
        needs="set_aside",
    ),
    PinCopy(
        3,
        "over",
        "Over.",
        "Your goals hold more than this account has. Release some from a goal, or reconcile "
        "if the balance is wrong.",
        needs="over_held",
    ),
    PinCopy(
        4,
        "reconcile",
        "Reconcile.",
        "Out of step with your bank? Type the balance your bank shows today. The app books "
        "the difference as one Reconciliation entry.",
        phone_lead="Reconcile",
        phone_text="is in the account\u2019s \u22ee menu.",
    ),
    PinCopy(
        5,
        "menu",
        "The \u22ee menu.",
        "Edit the account, or delete one that's empty: zero balance, nothing logged, planned "
        "or repeating.",
    ),
    PinCopy(6, "net-worth", "Net worth.", "Everything you own minus what you owe."),
)

_TODAY_PINS: Final = (
    PinCopy(
        1,
        "per-day",
        "Per day.",
        "What's left in your budget, split over the days until payday.",
    ),
    PinCopy(2, "period-bar", "The period bar.", "Where you are in this period."),
    PinCopy(
        3,
        "afford",
        "Can I afford it?",
        "Type an amount for your new per-day figure. It warns you if it would use money set "
        "aside for a goal.",
    ),
    PinCopy(
        4,
        "starter",
        "{name}.",
        "Fed when you log, set money aside and reconcile. Nothing to log today? Press nothing "
        "to log today and the day still counts.",
        starter_only=True,
    ),
    PinCopy(5, "goals", "Goals.", "Your top three, and how far each one has come."),
    PinCopy(
        6,
        "upcoming",
        "Upcoming.",
        "Your pay, bills and planned items in the next 30 days. Switch to 7 days or all.",
    ),
)

_RIPPLE_PINS: Final = (
    PinCopy(1, "spent", "Spent.", "Money spent this period in budgeted categories.", needs="page"),
    PinCopy(
        2,
        "committed",
        "Committed.",
        "Bills and planned items due this period, or overdue, that you haven't promoted. They "
        "lower what's left now.",
        needs="page",
    ),
    PinCopy(
        3,
        "left",
        "Left.",
        "Budget minus spent and committed. Today splits it over the days left.",
        needs="page",
    ),
)
_FORECAST_PINS: Final = (
    PinCopy(
        1,
        "projection",
        "The projection",
        "assumes your bills and planned items happen, and every budget is spent in full.",
        needs="page",
    ),
    PinCopy(
        2,
        "tooth",
        "Each tooth",
        "runs from one pay to the next: spending pulls the line down, income lifts it.",
        needs="page",
    ),
)

_CATEGORY_ANCHOR_PIN: Final = (
    PinCopy(
        4,
        "anchor",
        "Income anchor.",
        "The paydays of one income category start your periods. Before the first payday, a "
        "period starts on the 1st.",
    ),
)

_CATEGORY_PINS: Final = (
    PinCopy(1, "expense", "Expense.", "What you spend on. Budgets are set on these."),
    PinCopy(
        2,
        "income",
        "Income.",
        "Money coming in. One of these can start your periods; the guide asks you soon.",
    ),
    PinCopy(
        3,
        "system",
        "System.",
        "Two fixed categories: Transit for money moved between your accounts, Reconciliation "
        "for balance corrections. You can't rename or delete them.",
    ),
)

_BUDGET_PIN: Final = PinCopy(
    1, "period", "The period.", "It takes the name of the month that holds most of its days."
)
_BUDGET_DONE_PINS: Final = (
    _BUDGET_PIN,
    PinCopy(
        2,
        "bar",
        "The bar.",
        "\u2588 is spent, \u2591 is the rest of the budget. Committed shows in the hero above "
        "and lowers what's left.",
    ),
    PinCopy(
        3,
        "override",
        "The \u22ee menu.",
        "Edit budget changes the amount or its scope: every month, every month of that name, or "
        "this month only.",
    ),
)

_LEDGER_PINS: Final = (
    PinCopy(
        1,
        "tabs",
        "Actual and Upcoming.",
        "Actual is what happened. Upcoming is what's still to come; that's the next chapter.",
    ),
    PinCopy(2, "row", "Your entry.", "It's in Actual. Edit or delete it from its \u22ee menu."),
    PinCopy(
        3,
        "menu",
        "The \u22ee menu.",
        "If you delete an entry, it waits 90 days in Recently deleted, where you can restore it.",
    ),
)

# The Upcoming rows carry the page tour's slots 3 (promote) and 4 (the row menu): the step's
# two lines keep those numbers, so a line and its pin read the same.
_PLANNED_DONE_PINS: Final = (
    PinCopy(
        3,
        "promote",
        "Promote.",
        "When it really happens, press it. You confirm the amount and date, and it becomes a "
        "happened entry.",
        phone_lead="Promote",
        phone_text="is in the row\u2019s \u22ee menu.",
        needs="planned_row",
    ),
    PinCopy(
        4,
        "menu",
        "The \u22ee menu.",
        "Already logged the payment? Paid by existing links to it, so nothing counts twice. "
        "Edit and delete are here too.",
        needs="planned_row",
    ),
)

# Step 8's one point lights the bill's own Upcoming row (slot 7, #813); the date fills in.
_BILL_DONE_PINS: Final = (
    PinCopy(
        1,
        "bill",
        "Your bill.",
        "Due on its next date. Once its category has a budget, it counts as committed.",
        needs="bill_row",
        slot=7,
    ),
)

_RULES_PINS: Final = (
    PinCopy(
        1,
        "per-month",
        "Per month.",
        "What your rules add up to in a month. Quarterly and yearly ones are spread across the "
        "months.",
        needs="rule",
    ),
    PinCopy(
        2,
        "next",
        "Next.",
        "Your pay's next date. It stays in Upcoming until you promote it.",
        needs="pay_rule",
    ),
    PinCopy(  # slot 3: the row's formula and overrides toggle (rules-row.html)
        3,
        "formula",
        "\u0192 formula.",
        "A rule can take a percentage of other rules' amounts, like tax on your pay.",
        needs="two_rules",
    ),
    PinCopy(  # slot 4: the row's \u22ee menu
        4,
        "menu",
        "The \u22ee menu.",
        "Edit or delete your bill. To skip one month or change one month's amount, pick view in "
        "upcoming.",
        needs="bill_rule",
    ),
)

_TRANSFER_DONE_PINS: Final = (
    PinCopy(
        1,
        "transfer",
        "Your transfer.",
        "One row, between your two accounts. It never counts as income or spending.",
        needs="transfer",
        slot=4,  # the newest transfer row's amount (transaction-row.html)
    ),
)

_GOAL_DONE_PINS: Final = (
    PinCopy(1, "goal", "{goal}.", "{how_far} Open it for history and pace.", needs="goal", slot=2),
    PinCopy(
        2,
        "set-aside",
        "Set aside.",
        "{amount} so far. Release frees it again.",
        needs="set_aside",
        slot=6,
    ),
)

STEP_COPY: Final[Mapping[str, StepCopy]] = MappingProxyType(
    {
        "account": StepCopy(
            "Your first account",
            "An account is where money sits: a bank account, savings, cash or a credit card. "
            "Press new account and start with the one you pay from most.",
            "Your first account is in. Its balance is your net worth for now.",
            fed="Jar on the counter",
            dialog=(
                "Type the balance your bank shows for this account today as the opening balance. "
                "Name it the way your bank does. A credit card? Set \u201ccounts as\u201d to "
                "liability."
            ),
            cancelled=CLOSED_UNSAVED.format(control="new account"),
        ),
        "accounts_tour": StepCopy(
            "Reading your accounts",
            "A few things to know on this page.",
            "That's Accounts. Next: your categories, in Settings.",
            pins=_ACCOUNTS_TOUR,
        ),
        "categories": StepCopy(
            "Your categories",
            "Categories are what you earn from and spend on. Press starter categories to start "
            "from a list, or add your own. You need at least one income and one expense category.",
            "Your categories are in. The page has three groups:",
            fed="Own flavour",
            done_pins=_CATEGORY_PINS,
            cancelled=CLOSED_UNSAVED.format(control="new category"),
        ),
        "budget": StepCopy(
            "Set a budget",
            "A budget is how much you plan to spend on a category each period. Press set "
            "budget on one of your expense categories. A rough guess is fine.",
            "Your budget is set.",
            fed="Budget set",
            pins=(_BUDGET_PIN,),
            done_pins=_BUDGET_DONE_PINS,
            dialog=(
                "Keep every month (default) and save. It repeats each period until you change it."
            ),
            cancelled=CLOSED_UNSAVED.format(control="set budget"),
        ),
        "one_month": StepCopy(
            "Just this month",
            "Some periods differ. In a line's \u22ee menu, pick edit budget, then a scope: "
            "every month (default), every month of that name, or this month only. The narrower "
            "one wins.",
            "Your budget repeats every period. Change a single period any time from the \u22ee "
            "menu.",
        ),
        "entry": StepCopy(
            "Something that happened",
            "Log something that already happened: groceries, a coffee, money that came in. "
            "Everything goes in through new entry. Press it; it opens on happened.",
            "Your first entry is in, in Actual: Ledger's list of what happened.",
            fed="First entry",
            done_pins=_LEDGER_PINS,
            dialog=(
                "Type the amount as a plain number. An expense category means money out, an "
                "income category money in. The date is today unless you change it."
            ),
            cancelled=CLOSED_UNSAVED.format(control="new entry"),
        ),
        "transfer": StepCopy(
            "Moving money",
            "Move money between your own accounts, like into savings? Press new entry, keep "
            "happened, and pick the Transit category and the account it goes to. A transfer "
            "isn't income or spending.",
            "Your transfer is in. Both balances changed; your budget didn't.",
            done_pins=_TRANSFER_DONE_PINS,
            dialog=(
                "With Transit picked, choose the destination account. Both accounts must use "
                "the same currency."
            ),
            cancelled=CLOSED_UNSAVED.format(control="new entry"),
        ),
        "pay": StepCopy(
            "Your pay",
            "Now the money that comes in regularly. Press new entry and pick repeats. Choose "
            "an income category, the amount, the start date and how often.",
            "Your pay repeats. Its next date is in Upcoming.",
            fed="On repeat",
            dialog=(
                "Pick an income category, the amount, the start date and the cadence: monthly, "
                "quarterly or yearly. Repeats saves a rule, and each next date shows in Upcoming."
            ),
            cancelled=CLOSED_UNSAVED.format(control="new entry"),
        ),
        "anchor": StepCopy(
            "When your period starts",
            "A period is how long a budget lasts. Payday is a date of your pay's income "
            "category. Start your periods on payday, or keep calendar months.",
            "Your periods are set. " + ANCHOR_CHANGE,
            done_pins=(ANCHOR_PIN,),
        ),
        "bill": StepCopy(
            "A regular bill",
            "Now a bill that repeats: rent, a phone plan, a subscription. Press new entry, "
            "pick repeats, and choose an expense category.",
            "Your bill repeats. It shows in Upcoming each time it comes due.",
            done_pins=_BILL_DONE_PINS,
            dialog=(
                "Pick an expense category. Fixed value is the same amount each time; formula "
                "\u0192 takes a percentage of other rules' amounts, for things like tax."
            ),
            cancelled=CLOSED_UNSAVED.format(control="new entry"),
        ),
        "planned": StepCopy(
            "Something planned",
            "Something coming up once, like a dinner or a gift? Press new entry and pick "
            "planned. Give it a due date later this period.",
            "Your planned item is in Upcoming. Nothing has moved yet.",
            fed="Planned ahead",
            done_pins=_PLANNED_DONE_PINS,
            dialog=(
                "The due date is set a few days ahead; change it if you like. Planned is a "
                "one-off that hasn't happened yet."
            ),
            cancelled=CLOSED_UNSAVED.format(control="new entry"),
        ),
        "rules": StepCopy(
            "Your rules",
            "Everything that repeats lives here, including your pay and your bill.",
            "That's Rules. Next: your budget.",
            pins=_RULES_PINS,
        ),
        "ripple": StepCopy(
            "The ripple",
            "Here's what your entries did to this period. Then open the forecast tab to see "
            "where your balance is heading.",
            "That's the ripple. On Budget, Spent, Committed and Left show what your entries did "
            "to this period. Next: a goal, if you're saving for one.",
            pins=_RIPPLE_PINS,
            done_pins=_FORECAST_PINS,
        ),
        "goal": StepCopy(
            "A goal",
            "Saving for something? A goal holds a target and an optional date. Press new goal. "
            "Not saving yet? Skip it.",
            "{goal} is set. To set money aside, open its \u22ee menu and pick set aside. The "
            "money stays in the account. Can I afford it? on Today warns before you spend it.",
            fed="Something to rise for",
            done_pins=_GOAL_DONE_PINS,
            cancelled=CLOSED_UNSAVED.format(control="new goal"),
        ),
        "today": StepCopy(
            "Your daily page",
            "Check this page before you spend. Here's what's on it:",
            "",
            pins=_TODAY_PINS,
        ),
    }
)

# The page tours (#342, board help-guide-entry); the menu rows are in guide_copy_steps.
PAGE_TOUR_LINE: Final = "tour \N{MIDDLE DOT} {where}"  # the tour boards header
PAGE_TOUR_ARROW: Final = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
LABEL_DONE: Final = "done"
LABEL_GOT_IT: Final = "got it"
LABEL_CLOSE: Final = "close"  # the overlay tour card's close control
OVERLAY_STEP_PREFIX: Final = "overlay_"
PLAN_TOUR_DEFAULT: Final = "/plan?tab=budget"


GOAL_TOUR_ID: Final = "/goals/{goal_id}"


# Tour id (route plus tab or view) -> the step tour it replays (#342).
PAGE_TOURS: Final[Mapping[str, PageTourCopy]] = MappingProxyType(
    {
        "/today": PageTourCopy(
            "today", "Your daily page", body="What you can spend today, and what's coming."
        ),
        "/ledger": PageTourCopy(
            "entry", "What happened", body="Everything you've logged, newest first."
        ),
        "/plan/rules": PageTourCopy(
            "rules",
            "What repeats",
            body="Your pay, bills and everything else that repeats.",
        ),
        PLAN_TOUR_DEFAULT: PageTourCopy(
            "budget",
            "How this period is going",
            body="Your budget for this period.",
        ),
        "/plan?tab=forecast": PageTourCopy(
            "ripple",
            "Where your balance is heading",
            _FORECAST_PINS,
            "Your balance, period by period, if things go as planned.",
        ),
        "/accounts": PageTourCopy(
            "accounts_tour", "What you own and owe", body="Where your money sits."
        ),
        "/plan?tab=year": PageTourCopy(
            "plan_year",
            "The whole year's budget",
            PLAN_YEAR_PINS,
            "Every month of the year, by category.",
        ),
        "/plan?tab=analytics": PageTourCopy(
            "plan_analytics",
            "Where it went",
            PLAN_ANALYTICS_PINS,
            "Where your money went, by category and over time.",
        ),
        "/plan?tab=goals": PageTourCopy(
            "plan_goals",
            "What you're saving for",
            PLAN_GOALS_PINS,
            "Your goals and the money set aside for them.",
        ),
        GOAL_TOUR_ID: PageTourCopy(
            "goal_detail",
            "One goal up close",
            GOAL_DETAIL_PINS,
            "How far, where, and how fast.",
        ),
        "/ledger?view=upcoming": PageTourCopy(
            "ledger_upcoming",
            "What's still to come",
            LEDGER_UPCOMING_PINS,
            "Planned items and the next dates of your rules.",
        ),
        "/ledger/recently-deleted": PageTourCopy(
            "ledger_deleted",
            "Deleted, not gone",
            LEDGER_DELETED_PINS,
            "What you deleted in the last 90 days: entries, planned items, rules and "
            "categories. Ended rules stay listed.",
        ),
        "/settings?tab=categories": PageTourCopy(
            "categories",
            "What you earn and spend on",
            (*_CATEGORY_PINS, *_CATEGORY_ANCHOR_PIN),
            "Your categories, grouped by type.",
        ),
        "/settings?tab=prefs": PageTourCopy(
            "settings_prefs",
            "Your preferences",
            SETTINGS_PREFS_PINS,
            "How the app looks, your starter, and the guide.",
        ),
        "/settings?tab=fx": PageTourCopy(
            "settings_fx",
            "Other currencies",
            SETTINGS_FX_PINS,
            "Exchange rates for accounts in another currency.",
        ),
        "/settings/security": PageTourCopy(
            "settings_security",
            "Signing in safely",
            SETTINGS_SECURITY_PINS,
            "Your password, passkeys and signed-in devices.",
        ),
        "/settings/users": PageTourCopy(
            "settings_users",
            "Who else uses it",
            SETTINGS_USERS_PINS,
            "The people who use this app, and their roles.",
            admin_only=True,
        ),
        "/settings/feedback": PageTourCopy(
            "settings_feedback",
            "Your reports",
            SETTINGS_FEEDBACK_PINS,
            "What you've sent us, and our replies.",
        ),
    }
)

# Tour id -> the `where` of the tour card's header.
PAGE_TOUR_WHERE: Final[Mapping[str, str]] = MappingProxyType(
    {
        "/today": "today",
        "/ledger": "ledger",
        "/plan/rules": f"plan{PAGE_TOUR_ARROW}rules",
        PLAN_TOUR_DEFAULT: f"plan{PAGE_TOUR_ARROW}budget",
        "/plan?tab=forecast": f"plan{PAGE_TOUR_ARROW}forecast",
        "/accounts": "accounts",
        "/plan?tab=year": f"plan{PAGE_TOUR_ARROW}year",
        "/plan?tab=analytics": f"plan{PAGE_TOUR_ARROW}analytics",
        "/plan?tab=goals": f"plan{PAGE_TOUR_ARROW}goals",
        GOAL_TOUR_ID: "goal",
        "/ledger?view=upcoming": f"ledger{PAGE_TOUR_ARROW}upcoming",
        "/ledger/recently-deleted": f"ledger{PAGE_TOUR_ARROW}recently deleted",
        "/settings?tab=categories": f"settings{PAGE_TOUR_ARROW}categories",
        "/settings?tab=prefs": f"settings{PAGE_TOUR_ARROW}preferences",
        "/settings?tab=fx": f"settings{PAGE_TOUR_ARROW}currency & fx",
        "/settings/security": f"settings{PAGE_TOUR_ARROW}security",
        "/settings/users": f"settings{PAGE_TOUR_ARROW}users",
        "/settings/feedback": f"settings{PAGE_TOUR_ARROW}feedback",
    }
)

# Settings > preferences: the pages each chapter covers (board settings-preferences-guide).
CHAPTER_WHERE: Final[Mapping[int, str]] = MappingProxyType(
    {
        1: "accounts",
        2: "categories",
        3: "ledger",
        4: "ledger \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} upcoming",
        5: "rules \N{MIDDLE DOT} budget \N{MIDDLE DOT} forecast",
        6: "goals · today",
    }
)

# Entry points (COPY-DECK `entry.*`; the welcome band label is the board's).
WELCOME_BAND: Final = "welcome"
WELCOME_TITLE: Final = "Welcome."
WELCOME_TITLE_STARTER: Final = "Hi, I\u2019m {name}."
WELCOME_SUB_PLAIN: Final = (
    "This app shows where your money is, what\u2019s coming, and how much you can spend each "
    "day. It knows only what you type in; nothing connects to your bank."
)
WELCOME_CHAPTERS_LEAD: Final = (
    "The guide sets it up with your own accounts and numbers, in six short chapters:"
)
WELCOME_CHAPTERS: Final = (
    "where the money is",
    "give it a shape",
    "log what happened",
    "what\u2019s coming",
    "plan the period",
    "goals and your day",
)
WELCOME_PROMISE: Final = "Skip any step. Pause any time, and resume from the \u22ee menu."
WELCOME_YOURS: Final = "Make it yours"
WELCOME_THEME: Final = "theme"
WELCOME_THEME_NOTE: Final = "The page changes as you pick."
WELCOME_NAME_LABEL: Final = "Your starter\u2019s name \u00b7 optional"
WELCOME_HIDE: Final = "hide {name}"
WELCOME_SUB: Final = (
    "Rising Dough shows where your money is, what's coming, and how much you can spend each "
    "day. It knows only what you type in; nothing connects to your bank."
)
WELCOME_LEVI: Final = (
    "I'm a sourdough starter. I rise when you keep your money up to date and nap when you don't."
)
WELCOME_START: Final = "start the guide"
WELCOME_LATER: Final = "later"
NOTICE_LATER: Final = "The guide is ready when you are. You can also start it from the \u22ee menu."
NOTICE_START: Final = "start the guide"
NOTICE_NOT_NOW: Final = "not now"
NOTICE_REOFFER: Final = "The guide has {count} new {stops} since you took it: {names}."
NOTICE_REOFFER_TAKE: Final = "show what's new"
NUMBER_WORDS: Final = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
)
NOTICE_PAUSED: Final = "Guide paused at step {number} of {total}: {step}."
NOTICE_RESUME: Final = "resume"
NOTICE_STOP: Final = "stop"
PAGE_TOUR_FIRST_VISIT: Final = (
    " \N{MIDDLE DOT} first visit"  # the top line of a tour that opened itself
)
LABEL_TOURS_OFF: Final = "don\N{RIGHT SINGLE QUOTATION MARK}t open tours by themselves"
TOURS_OFF_FLASH: Final = (
    "Tours won\N{RIGHT SINGLE QUOTATION MARK}t open by themselves. Turn them back on in Settings "
    "\N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} Guide."
)
PREFS_TOURS_LABEL: Final = "page tours on first visit"
PREFS_TOURS_NOTE: Final = "Each page explains itself the first time you open it."
PREFS_TOURS_SEEN: Final = "tours seen \N{MIDDLE DOT} {seen} of {total}"
PREFS_TOURS_RESET: Final = "reset tours"
PREFS_TOURS_RESET_DONE: Final = "Tours reset. Each one opens again on your next visit."
PREFS_START: Final = "start"  # Settings > preferences, a guide never started
PREFS_START_OVER: Final = "start over"  # ... once a run exists
STOP_TITLE: Final = "Stop the guide?"
STOP_BODY: Final = (
    "Everything you set up stays. The notice on Today goes away. Start again any time from "
    "Settings \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} Preferences or the \u22ee menu."
)
STOP_KEEP: Final = "keep going"
STOP_CONFIRM: Final = "stop the guide"
