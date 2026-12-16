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

FED_LINE: Final = "{fed} · {name}'s fed"
RESUMED_NOTE: Final = "Picked up where you left off."
UNAVAILABLE_BODY: Final = "You can't do this one here. Skip it and carry on."
ALREADY_DONE_ONE: Final = "You already have one: {existing}. Add another, or move on."
ALREADY_DONE: Final = "This is already in place from your data. Move on, or add more."
CHAPTER_DONE_TITLE: Final = "{chapter}: done."
CHAPTER_DONE_BODY: Final = "Next up is {next_chapter}. Carry on when you're ready."
CHAPTER_LINE: Final = "chapter {number} of {total}"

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
STEP1_BODY_PLAIN: Final = "Pick how it looks; the page changes as you choose."
STEP1_BODY_HIDDEN: Final = (
    "Pick how it looks; the page changes as you choose. "
    "{name} stays hidden; you can bring him back below."
)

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
NOTICE_PAUSED: Final = "Guide paused at step {number} of {total} \N{MIDDLE DOT} {step}."
NOTICE_RESUME: Final = "resume"
NOTICE_STOP: Final = "stop"
STOP_TITLE: Final = "Stop the guide?"
STOP_BODY: Final = (
    "What you've set up stays. The notice on Today goes away; the guide stays in "
    "Settings \N{RIGHTWARDS ARROW} preferences, at step {number}."
)
STOP_KEEP: Final = "keep it"
STOP_CONFIRM: Final = "stop the guide"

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
