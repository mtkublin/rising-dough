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
ANCHOR_OFFER_DAY: Final = (
    "Salary repeats on the {day}, so it's in Upcoming now. Your periods still run by calendar "
    "month. Start them on payday instead?"
)
ANCHOR_THEN: Final = "Then the first is {window}."
ANCHOR_SET_DAY: Final = "Your periods now start on the {day}."
ANCHOR_FIRST: Final = "The first is {month}: {window}."
PERIOD_WINDOW: Final = "{start} \u2192 {end}, {left}"
DAYS_LEFT_ONE: Final = "1 day left"
DAYS_LEFT: Final = "{days} days left"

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
            cancelled=(
                "No category yet. The dialog's closed, nothing was saved. "
                "Press + new category when you're ready."
            ),
        ),
        "salary": StepCopy(
            "Tell it when you're paid",
            "Everything that moves money goes in through [ new entry ]. Press it now; "
            "the next card says which kind to pick. Your salary comes first because it sets your "
            "budget month: one payday to the next.",
            ANCHOR_SET,
            fed="On repeat",
            dialog=(
                "This is [ new entry ], the way anything gets in. It has three kinds: happened, "
                "planned and repeats. You'll use all three. Add your salary as a repeating "
                "income. Salary is the income anchor, so your budget month runs from one payday "
                "to the next."
            ),
            cancelled=(
                "No salary yet. The dialog's closed, nothing was saved. "
                "Press [ new entry ] when you're ready."
            ),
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
            cancelled=(
                "No budget yet. The dialog's closed, nothing was saved. "
                "Press set budget when you're ready."
            ),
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
