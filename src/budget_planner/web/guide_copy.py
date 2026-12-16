"""Guide card copy (ADR-0192, requirements §19): every line the card shows, as data.

Steps 1 to 6 are the handoff package pages (`docs/design/guide/pages/steps/`, board copy);
steps 7 to 12 and the state lines (off path, chapter done, unavailable) follow the same voice
until the COPY-DECK page (#329) lands. No logic here: `guide_view` picks and fills the lines.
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


TAKE_ME_BACK: Final = "take me back"
LABEL_BACK: Final = "back"
LABEL_SKIP: Final = "skip"
LABEL_NEXT: Final = "next"
LABEL_PAUSE: Final = "pause"
LABEL_FINISH: Final = "finish"
LABEL_KEEP_THESE: Final = "keep these"
LABEL_KEEP_GOING: Final = "keep going"
LABEL_ANCHOR: Final = "use Salary to start your periods"
LABEL_NOT_NOW: Final = "not now"

DIALOG_CANCELLED: Final = "The dialog's closed, nothing was saved."
FED_LINE: Final = "{fed} · {name}'s fed"
RESUMED_NOTE: Final = "Picked up where you left off."
UNAVAILABLE_BODY: Final = "You can't do this one here. Skip it and carry on."
ALREADY_DONE_ONE: Final = "You already have one: {existing}. Add another, or move on."
ALREADY_DONE: Final = "This is already in place from your data. Move on, or add more."
CHAPTER_DONE_TITLE: Final = "{chapter}: done."
CHAPTER_DONE_BODY: Final = "Next up is {next_chapter}. Carry on when you're ready."
CHAPTER_LINE: Final = "chapter {number} of {total}"

TASK_THEME: Final = "pick a theme"
TASK_NAME: Final = "name {name}"
TASK_NAME_HINT: Final = "optional"
STEP1_PASSKEY_HINT: Final = (
    "Signing in on your phone too? A passkey in Settings \u203a security saves typing the "
    "password. Optional, any time."
)
STEP1_BODY_STARTER: Final = (
    "Pick how it looks; the page changes as you choose. Then {name}'s name: keep it, "
    "or give your starter one of your own."
)
STEP1_BODY_PLAIN: Final = "Pick how it looks; the page changes as you choose."

ANCHOR_OFFER: Final = (
    "Salary repeats, so it's in Upcoming now. Your periods still run by calendar month. "
    "Start them on payday instead?"
)
ANCHOR_SET: Final = "Salary repeats, so it's in Upcoming now. Your periods start on payday."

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
    PinCopy(1, "per-day", "Per day.", "What you can spend each day until the period ends."),
    PinCopy(2, "period-bar", "The period.", "How far through the period you are."),
    PinCopy(3, "afford", "Can I afford it?", "Type an amount to see what it does to the period."),
    PinCopy(4, "starter", "Your starter.", "It reacts to what you do here.", starter_only=True),
    PinCopy(5, "goals", "Goals.", "How far each goal has come."),
    PinCopy(6, "upcoming", "Upcoming.", "What is due next."),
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
        "decides when your month starts: on the next date of that income. That's the next step.",
    ),
)

_BUDGET_PIN: Final = PinCopy(
    1, "period", "The period", "is named after the month most of its days fall in."
)
_BUDGET_DONE_PINS: Final = (
    PinCopy(
        2,
        "bar",
        "The bar",
        "has ten cells. ░ is what's left; it fills with █ as you spend and ▒ as "
        "payments are promised.",
    ),
    PinCopy(3, "status", "Status", "says what's left, or ▲ how far over."),
)

STEP_COPY: Final[Mapping[str, StepCopy]] = MappingProxyType(
    {
        "make_it_yours": StepCopy(
            "Make it yours",
            STEP1_BODY_PLAIN,
            "Done. You can change any of it later in Settings.",
        ),
        "account": StepCopy(
            "Add your first account",
            "Accounts are where your money actually sits: a bank account, savings, cash, a "
            "credit card. Start with the one you pay from most. The opening balance is what "
            "it holds today.",
            "Your first account is in. Its balance is your net worth for now.",
            fed="Jar on the counter",
            dialog="Name it the way your bank does, so it's easy to match when you reconcile.",
            cancelled=(
                "No account yet. The dialog's closed, nothing was saved. "
                "Press + new account when you're ready."
            ),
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
        ),
        "salary": StepCopy(
            "Tell it when you're paid",
            "Everything that moves money goes in through [ new entry ], top right. Press it now; "
            "the next card says which kind to pick. Your salary comes first because it sets your "
            "budget month: one payday to the next.",
            ANCHOR_SET,
            fed="On repeat",
        ),
        "budget": StepCopy(
            "Set a budget",
            "Give each category a monthly amount. Open a row's ⋮, choose override, and save it as "
            "the new default. It doesn't have to be right; you'll see by the end of the period.",
            "Your budget is set.",
            fed="Budget set",
            pins=(_BUDGET_PIN,),
            done_pins=_BUDGET_DONE_PINS,
        ),
        "entry": StepCopy(
            "Log your first entry",
            "Press [ new entry ] and pick happened. Whatever you spent or earned today will do.",
            "Your first entry is in. It counts against this period's budget.",
            fed="First entry",
        ),
        "planned": StepCopy(
            "Plan a payment",
            "Something coming up that you know about? Press [ new entry ] and pick planned. It "
            "waits in Upcoming until you pay it.",
            "Your planned payment is in Upcoming. Promote it when it happens.",
            fed="Planned ahead",
        ),
        "recurring": StepCopy(
            "Add a repeating payment",
            "Rent, a subscription, anything that comes back. Press + new rule and pick repeats.",
            "Your rule is in. It shows in Upcoming each time it comes due.",
        ),
        "ripple": StepCopy(
            "See the ripple",
            "Spent, committed and left move together. Open the forecast tab to see where the "
            "period lands.",
            "That's the ripple.",
        ),
        "goal": StepCopy(
            "Set a goal",
            "Something to rise for: a trip, a buffer, a new laptop. Press + new goal. Fine to skip "
            "this one.",
            "Your first goal is set. Put money aside for it from any account.",
            fed="Something to rise for",
        ),
        "today": StepCopy(
            "Your daily page",
            "Today is where you start each day: what's left per day, what's due, and whether you "
            "can afford it.",
            "That's Today.",
            pins=_TODAY_PINS,
        ),
    }
)

# Pages other than the step's route where the step's card is on path.
EXTRA_PATHS: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {"ripple": ("/plan?tab=forecast",)}
)

# Help menu and shortcuts sheet rows (#342, board help-guide-entry) and the page tours.
MENU_TOUR: Final = "tour this page"
MENU_TAKE: Final = "take the guide"
MENU_TAKE_N: Final = "take the guide · {n} of {total}"
MENU_TAKE_AGAIN: Final = "take the guide again"
PAGE_TOUR_LINE: Final = "this page"
PAGE_TOUR_BODY: Final = "What's on this page."
LABEL_DONE: Final = "done"
LABEL_GOT_IT: Final = "got it"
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
        "/plan/rules": PageTourCopy("recurring", "Rules"),
        PLAN_TOUR_DEFAULT: PageTourCopy("budget", "Budget"),
        "/plan?tab=forecast": PageTourCopy("ripple", "Forecast"),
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

# Settings > preferences: the pages each chapter covers (board settings-preferences-guide).
CHAPTER_WHERE: Final[Mapping[int, str]] = MappingProxyType(
    {
        1: "settings",
        2: "accounts",
        3: "categories · salary · budget",
        4: "ledger",
        5: "plan · goals",
        6: "today",
    }
)
