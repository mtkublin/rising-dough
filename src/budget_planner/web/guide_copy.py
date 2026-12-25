"""Guide card copy (ADR-0192, requirements §19): every line the card shows, as data.

Version 2 (#775): the new steps and the renamed pay and bill steps carry interim copy from the
approved wording; final card and state lines follow later. No logic here: `guide_view` picks
and fills the lines.
Lines that name the starter take a `{name}` slot and are only used while the starter is shown,
so a hidden starter never reaches a dough word.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final


@dataclass(frozen=True)
class PinCopy:
    number: int
    target: str  # `data-guide-pin` value
    lead: str
    text: str
    starter_only: bool = False
    needs: str = ""  # the `guide_view.PIN_NEEDS` fact the point shows on; empty: always shown
    slot: int = 0  # the page's `data-guide-pin` the line lights; 0: the same as `number`


@dataclass(frozen=True)
class StepCopy:
    title: str
    body: str
    done_body: str
    fed: str | None = None  # the starter milestone the step feeds
    pins: tuple[PinCopy, ...] = ()
    done_pins: tuple[PinCopy, ...] = ()  # shown once the step is done
    dialog: str = ""  # the card's line while the step's dialog is open (replaces the body)
    cancelled: str = ""  # the line after the dialog closed with nothing saved


LABEL_CONTINUE: Final = "continue"  # off-path action without a short page name (#777)
LABEL_BACK: Final = "back"
LABEL_SKIP: Final = "skip"
LABEL_NEXT: Final = "next"
LABEL_PAUSE: Final = "pause"
LABEL_FINISH: Final = "finish"

DIALOG_CANCELLED: Final = "The dialog's closed, nothing was saved."
# a step's line after its dialog closed unsaved (wording v5, shared form)
CLOSED_UNSAVED: Final = "Closed without saving. Press {control} when you're ready."
SAVE_FAILED: Final = "Not saved yet, so the step stays open. Try again when you're back online."
# Step -> the control the ring moves to while its dialog is open (`data-guide-target`).
DIALOG_RING: Final[Mapping[str, str]] = MappingProxyType(
    {
        "pay": "kind-repeats",
        "bill": "kind-repeats",
        "entry": "kind-happened",
        "planned": "kind-planned",
        "transfer": "kind-happened",  # a transfer is a happened entry in the Transit category
    }
)
FED_LINE: Final = "{fed} · {name}'s fed"

TASK_KEY_THEME: Final = "theme"  # the task key `POST /guide/task` records
TASK_THEME: Final = "pick a theme"
TASK_NAME: Final = "name {name}"
TASK_NAME_HINT: Final = "optional"
TASK_THEME_HINT: Final = "system now"  # theme-switch.js writes the picked theme over it once ticked
STEP1_PASSKEY_HINT: Final = (
    "Signing in on your phone too? A passkey in Settings \u203a security saves typing the "
    "password. Optional, any time."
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
    PinCopy(1, "balance", "Balance.", "What the account holds today."),
    PinCopy(
        2,
        "set-aside",
        "Set aside · free.",
        "Money earmarked for goals, and what's left to spend from this account.",
    ),
    PinCopy(
        3,
        "over",
        "Over.",
        "Goals hold more than the account has. Release some from a goal, or reconcile if "
        "the balance is wrong.",
    ),
    PinCopy(
        4,
        "reconcile",
        "Reconcile.",
        "Type in what your bank says; the difference becomes one adjustment.",
    ),
    PinCopy(
        5,
        "menu",
        "The menu.",
        "Edit, archive an account you closed, or delete one with no entries.",
    ),
    PinCopy(6, "net-worth", "Net worth.", "Everything you own minus what you owe."),
)

_TODAY_PINS: Final = (
    PinCopy(
        1,
        "per-day",
        "Per day.",
        "What's left in the budget, split over the days to payday. Check it before you spend.",
    ),
    PinCopy(2, "period-bar", "The period bar.", "The whole month at a glance."),
    PinCopy(
        3,
        "afford",
        "Can I afford it?",
        "Type an amount; it checks the budget and money set aside for goals.",
    ),
    PinCopy(
        4,
        "starter",
        "{name}.",
        "Fed by logging, saving and checking your accounts. Nothing to log today? Say so here "
        "and the day still counts.",
        starter_only=True,
    ),
    PinCopy(5, "goals", "Goals.", "Your top three and how far each is."),
    PinCopy(6, "upcoming", "Upcoming.", "Planned and repeating payments for the next 30 days."),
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

_CATEGORY_PINS: Final = (
    PinCopy(1, "expense", "Expense", "categories are what budgets are made of."),
    PinCopy(2, "income", "Income", "categories mark money coming in."),
    PinCopy(
        3,
        "system",
        "System",
        "categories are the app's own: Reconciliation for adjustments, Transit for "
        "moves between your accounts.",
    ),
    PinCopy(
        4,
        "anchor",
        "The income anchor",
        "decides when your periods start: on the paydays of that income. The guide asks you "
        "about it in What's coming.",
    ),
)

_BUDGET_PIN: Final = PinCopy(
    1, "period", "The period", "is named after the month most of its days fall in."
)
_BUDGET_DONE_PINS: Final = (
    _BUDGET_PIN,
    PinCopy(
        2,
        "bar",
        "The bar",
        "has ten cells. ░ is what's left; it fills with █ as you spend and ▒ as "
        "payments are promised.",
    ),
    PinCopy(
        3,
        "override",
        "Override",
        "lives in the row's \u22ee menu: change this month only, or the default from now on.",
    ),
)

_LEDGER_PINS: Final = (
    PinCopy(
        1,
        "tabs",
        "Actual",
        "is what happened. Upcoming, next to it, is what will: planned and repeating payments.",
    ),
    PinCopy(2, "row", "A row", "opens to edit when you click it."),
    PinCopy(
        3,
        "menu",
        "The menu",
        "has duplicate and delete. Deleted rows wait in recently deleted for 90 days.",
    ),
)

# The Upcoming rows carry the page tour's slots 3 (promote) and 4 (the row menu): the step's
# two lines keep those numbers, so a line and its pin read the same.
_PLANNED_DONE_PINS: Final = (
    PinCopy(
        3,
        "promote",
        "Promote.",
        "On the day, press it and the plan becomes a real entry, with the amount you actually "
        "paid.",
    ),
    PinCopy(
        4,
        "menu",
        "The menu.",
        "Already paid by card and logged? Pick paid by existing and link it to that payment "
        "instead of logging it twice. Edit and delete live here too.",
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
        "It never counts as income or spending.",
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
            "Add your first account",
            "Accounts are where your money actually sits: a bank account, savings, cash, a "
            "credit card. Start with the one you pay from most. The opening balance is what "
            "it holds today.",
            "Your first account is in. Its balance is your net worth for now.",
            fed="Jar on the counter",
            dialog="Name it the way your bank does, so it's easy to match when you reconcile.",
            cancelled=CLOSED_UNSAVED.format(control="+ new account"),
        ),
        "accounts_tour": StepCopy(
            "What Accounts shows",
            "Six things worth knowing on this page.",
            "That's Accounts.",
            pins=_ACCOUNTS_TOUR,
        ),
        "categories": StepCopy(
            "Make your own categories",
            "Categories are what you spend on and earn from. The app keeps two of its own for "
            "moving money; add the ones you actually think in. Three to five is plenty. We'll use "
            "Groceries, Rent, Eating out and Salary from here on.",
            "Your categories are in.",
            fed="Own flavour",
            done_pins=_CATEGORY_PINS,
            cancelled=CLOSED_UNSAVED.format(control="+ new category"),
        ),
        "budget": StepCopy(
            "Set a budget",
            "Give each category a monthly amount. Open the categories without a budget, press set "
            "budget on one and save it as the new default. It doesn't have to be right; you'll "
            "see by the end of the period.",
            "Your budget is set.",
            fed="Budget set",
            pins=(_BUDGET_PIN,),
            done_pins=_BUDGET_DONE_PINS,
            dialog=(
                "New default is the monthly amount from now on. This month only is for an "
                "unusual month, later."
            ),
            cancelled=CLOSED_UNSAVED.format(control="set budget"),
        ),
        "one_month": StepCopy(
            "Just this month",
            "Some periods differ. Open a budget line's \u22ee menu, pick edit budget, then a "
            "scope: every month (default) repeats each period, every month of that name covers "
            "it each year, this month only covers one period. The narrower one wins.",
            "Your budget repeats every period. Change a single period any time from the \u22ee "
            "menu.",
        ),
        "entry": StepCopy(
            "Log a payment",
            "Log something that already happened: groceries, a coffee, money that came in. "
            "Everything goes in through [ new entry ]. Press it; it opens on happened. On your "
            "phone it's the + at the bottom.",
            "Your first entry is in, in Actual: Ledger's list of what happened.",
            fed="First entry",
            done_pins=_LEDGER_PINS,
            dialog=(
                "Type the amount as a plain number. An expense category means money out, an "
                "income category money in. The date is today unless you change it."
            ),
            cancelled=CLOSED_UNSAVED.format(control="[ new entry ]"),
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
            "Now the money that comes in regularly. Press [ new entry ] and pick repeats. Choose "
            "an income category, the amount, the start date and how often.",
            "Your pay repeats. Its next date is in Upcoming.",
            fed="On repeat",
            dialog=(
                "Pick an income category, the amount, the start date and the cadence: monthly, "
                "quarterly or yearly. Repeats saves a rule, and each next date shows in Upcoming."
            ),
            cancelled=CLOSED_UNSAVED.format(control="[ new entry ]"),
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
            "Now a bill that repeats: rent, a phone plan, a subscription. Press [ new entry ], "
            "pick repeats, and choose an expense category.",
            "Your bill repeats. It shows in Upcoming each time it comes due.",
            dialog=(
                "Pick an expense category. Fixed value is the same amount each time; formula "
                "\u0192 takes a percentage of other rules' amounts, for things like tax."
            ),
            cancelled=CLOSED_UNSAVED.format(control="[ new entry ]"),
        ),
        "planned": StepCopy(
            "Plan a one-off payment",
            "Something coming up once, like a dinner or a gift? Press [ new entry ] and pick "
            "planned. Give it a due date later this period.",
            "On the day, press promote and it becomes a real entry.",
            fed="Planned ahead",
            done_pins=_PLANNED_DONE_PINS,
            dialog=(
                "Planned is for something you know is coming, once: a dinner, a dentist, a gift. "
                "It counts against the budget before it happens, so the money isn't spent twice. "
                "It waits in Upcoming until its day."
            ),
            cancelled=CLOSED_UNSAVED.format(control="[ new entry ]"),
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
            "That's the ripple. Next: a goal, if you're saving for one.",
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
            "Today, and you're done",
            "",
            "",
            pins=_TODAY_PINS,
        ),
    }
)

# The page tours (#342, board help-guide-entry); the menu rows are in guide_copy_steps.
PAGE_TOUR_LINE: Final = "tour \N{MIDDLE DOT} {where}"  # the tour boards header
PAGE_TOUR_ARROW: Final = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
PAGE_TOUR_BODY: Final = "What's on this page."
LABEL_DONE: Final = "done"
LABEL_GOT_IT: Final = "got it"
LABEL_CLOSE: Final = "close"  # the overlay tour card's close control
OVERLAY_STEP_PREFIX: Final = "overlay_"
PLAN_TOUR_DEFAULT: Final = "/plan?tab=budget"


@dataclass(frozen=True)
class PageTourCopy:
    step: str  # the step whose pin copy the page tour reuses (its own id when `pins` is set)
    title: str
    pins: tuple[PinCopy, ...] = ()  # a tour of its own, no step behind it (#350, #351)
    body: str = ""
    admin_only: bool = False  # a member gets no card, the page is not theirs (#352)


_PLAN_YEAR_PINS: Final = (
    PinCopy(1, "year", "The year.", "Step to last year or next."),
    PinCopy(
        2,
        "month",
        "A month.",
        "Click it to change one month, like more for eating out in December.",
    ),
    PinCopy(
        3,
        "marks",
        "The marks.",
        "Plain is the default; \u21bb and \u2022 are overrides you set.",
    ),
    PinCopy(4, "unbudgeted", "No budget yet.", "Categories you haven't given an amount."),
)

_PLAN_ANALYTICS_PINS: Final = (
    PinCopy(1, "range", "Range.", "One month, the year so far, or the last twelve months."),
    PinCopy(2, "category", "By category.", "What each category took, biggest first."),
    PinCopy(
        3,
        "flow",
        "In vs out.",
        "Income and spending month by month; the bright one is now.",
    ),
    PinCopy(4, "largest", "Largest items.", "The single payments that moved the month most."),
)

_PLAN_GOALS_PINS: Final = (
    PinCopy(1, "new", "New goal.", "A target, an optional date, and the accounts that hold it."),
    PinCopy(
        2,
        "goal",
        "A goal",
        "opens its detail: history, pace and where the money sits.",
    ),
    PinCopy(
        3,
        "menu",
        "The menu.",
        "Allocate sets money aside from an account; release frees it. "
        "Edit, reorder, archive or delete here too.",
    ),
    PinCopy(
        4,
        "shelf",
        "The shelf.",
        "One loaf for every goal you've reached. It stays when you archive the goal.",
    ),
    PinCopy(5, "archived", "Archived.", "Goals you put away; bring one back from its menu."),
)

_GOAL_DETAIL_PINS: Final = (
    PinCopy(1, "progress", "How far.", "Set aside so far, against the target."),
    PinCopy(
        2,
        "held",
        "Held in.",
        "Which accounts the money sits in. It stays there; the goal only earmarks it.",
    ),
    PinCopy(3, "pace", "Pace.", "What a month needs to hit the date, and how you're doing."),
    PinCopy(
        4, "history", "History.", "Every allocate and release; fix or delete one from its menu."
    ),
    PinCopy(
        5,
        "actions",
        "Allocate, release",
        "and the goal's menu: edit, archive, delete.",
    ),
)

GOAL_TOUR_ID: Final = "/goals/{goal_id}"


_LEDGER_UPCOMING_PINS: Final = (
    PinCopy(
        1,
        "period",
        "The period.",
        "Step through periods, or open the picker to pick a range or show all.",
    ),
    PinCopy(2, "overdue", "Overdue", "stays on top until you promote, link or skip it."),
    PinCopy(3, "promote", "Promote", "turns a row into a real entry dated today."),
    PinCopy(
        4,
        "menu",
        "The menu.",
        "Paid by existing links a payment you already logged. Override changes one month; "
        "skip drops it. Edit rule and open in rules go to the rule itself.",
    ),
    PinCopy(
        5, "tags", "Tags.", "\u0192 is worked out by a formula; \u21bb has an override this month."
    ),
    PinCopy(6, "type", "Type", "shows planned, repeating or overridden rows only."),
)

# The deleted page keeps rows for 90 days (ledger_data) and shows when each was deleted, so
# lines 1 and 2 follow the page, not the board's "30 days" and "days left".
_LEDGER_DELETED_PINS: Final = (
    PinCopy(1, "retention", "90 days.", "Entries you delete wait here for 90 days."),
    PinCopy(2, "deleted", "Deleted", "shows when each one was deleted."),
    PinCopy(
        3,
        "restore",
        "Restore",
        "puts the entry back where it was, with its date and account.",
    ),
)

_SETTINGS_PREFS_PINS: Final = (
    PinCopy(1, "theme", "Theme.", "System follows your device; light or dark fixes it."),
    PinCopy(
        2,
        "starter",
        "Starter.",
        "Hide the starter everywhere, or rename it. Your data stays either way.",
        starter_only=True,
    ),
    PinCopy(
        3,
        "guide",
        "Guide.",
        "Take the setup guide again or one chapter of it, and pick up where you paused.",
    ),
    PinCopy(4, "workspace", "Workspace.", "Base currency and timezone come from the server."),
)

_SETTINGS_FX_PINS: Final = (
    PinCopy(1, "rates", "Rates.", "Accounts in another currency count in PLN at these rates."),
    PinCopy(
        2,
        "as-of",
        "As of.",
        "Each entry uses the rate from its own day, so old months don't shift.",
    ),
    PinCopy(3, "refresh", "Refresh.", "Rates update when the app starts; nothing to do here."),
)

_SETTINGS_SECURITY_PINS: Final = (
    PinCopy(1, "password", "Password.", "Change it any time; other devices stay signed in."),
    PinCopy(
        2,
        "passkeys",
        "Passkeys.",
        "Sign in with your face or fingerprint instead of typing. Add one per device.",
    ),
    PinCopy(
        3,
        "sessions",
        "Sessions.",
        "Every device signed in. Sign one out if you don't recognise it.",
    ),
)

_SETTINGS_USERS_PINS: Final = (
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
        "The menu.",
        "Edit name or role, reset a password, or delete a user. Each person's money stays "
        "their own.",
    ),
)

_SETTINGS_FEEDBACK_PINS: Final = (
    PinCopy(
        1,
        "send",
        "Send feedback.",
        "A bug or an idea, with a picture of the page if you like. Also in the ? menu on "
        "every page.",
    ),
    PinCopy(2, "report", "A report", "opens to show the replies."),
    PinCopy(3, "status", "Status.", "Open, planned or fixed, kept up to date for you."),
)

# Tour id (route plus tab or view) -> the step tour it replays (#342).
PAGE_TOURS: Final[Mapping[str, PageTourCopy]] = MappingProxyType(
    {
        "/today": PageTourCopy("today", "Today"),
        "/ledger": PageTourCopy("entry", "Ledger"),
        "/plan/rules": PageTourCopy("rules", "Rules"),
        PLAN_TOUR_DEFAULT: PageTourCopy("budget", "Budget"),
        "/plan?tab=forecast": PageTourCopy("ripple", "What that changed", _FORECAST_PINS),
        "/accounts": PageTourCopy("accounts_tour", "Accounts"),
        "/plan?tab=year": PageTourCopy(
            "plan_year", "The whole year's budget", _PLAN_YEAR_PINS, PAGE_TOUR_BODY
        ),
        "/plan?tab=analytics": PageTourCopy(
            "plan_analytics", "Where it went", _PLAN_ANALYTICS_PINS, PAGE_TOUR_BODY
        ),
        "/plan?tab=goals": PageTourCopy(
            "plan_goals", "What you're saving for", _PLAN_GOALS_PINS, PAGE_TOUR_BODY
        ),
        GOAL_TOUR_ID: PageTourCopy(
            "goal_detail", "One goal up close", _GOAL_DETAIL_PINS, PAGE_TOUR_BODY
        ),
        "/ledger?view=upcoming": PageTourCopy(
            "ledger_upcoming", "What's still to come", _LEDGER_UPCOMING_PINS, PAGE_TOUR_BODY
        ),
        "/ledger/recently-deleted": PageTourCopy(
            "ledger_deleted", "Deleted, not gone", _LEDGER_DELETED_PINS, PAGE_TOUR_BODY
        ),
        "/settings?tab=categories": PageTourCopy("categories", "Categories"),
        "/settings?tab=prefs": PageTourCopy(
            "settings_prefs", "Make it yours", _SETTINGS_PREFS_PINS, PAGE_TOUR_BODY
        ),
        "/settings?tab=fx": PageTourCopy(
            "settings_fx", "Other currencies", _SETTINGS_FX_PINS, PAGE_TOUR_BODY
        ),
        "/settings/security": PageTourCopy(
            "settings_security", "Keeping it yours", _SETTINGS_SECURITY_PINS, PAGE_TOUR_BODY
        ),
        "/settings/users": PageTourCopy(
            "settings_users",
            "Who else uses it",
            _SETTINGS_USERS_PINS,
            PAGE_TOUR_BODY,
            admin_only=True,
        ),
        "/settings/feedback": PageTourCopy(
            "settings_feedback", "Your reports", _SETTINGS_FEEDBACK_PINS, PAGE_TOUR_BODY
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
        5: "plan",
        6: "goals · today",
    }
)

# Entry points (COPY-DECK `entry.*`; the welcome band label is the board's).
WELCOME_BAND: Final = "guide \N{MIDDLE DOT} welcome"
WELCOME_TITLE: Final = "Let's set things up."
WELCOME_SUB: Final = "About ten minutes, with your own money."
WELCOME_LEVI: Final = "{name} comes along and gets fed at each step."
WELCOME_START: Final = "[ start the guide ]"
WELCOME_LATER: Final = "later"
NOTICE_LATER: Final = "The guide is here when you want it. About ten minutes."
NOTICE_START: Final = "start the guide"
NOTICE_NOT_NOW: Final = "not now"
NOTICE_REOFFER: Final = (
    "The guide has {count} new {stops} since you took it: {names}. About {minutes} {unit}."
)
NOTICE_REOFFER_TAKE: Final = "show me what's new"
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
NOTICE_PAUSED: Final = "Guide paused at step {number} of {total} \N{MIDDLE DOT} {step}."
NOTICE_RESUME: Final = "resume"
NOTICE_STOP: Final = "stop"
PREFS_START: Final = "start"  # Settings > preferences, a guide never started
PREFS_START_OVER: Final = "start over"  # ... once a run exists
STOP_TITLE: Final = "Stop the guide?"
STOP_BODY: Final = (
    "What you've set up stays. The notice on Today goes away; the guide stays in "
    "Settings \N{RIGHTWARDS ARROW} preferences, at step {number}."
)
STOP_KEEP: Final = "keep it"
STOP_CONFIRM: Final = "stop the guide"
