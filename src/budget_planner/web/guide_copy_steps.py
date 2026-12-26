"""Guide card copy of the v2 step cards (#778, wording v5): plain lines only.

Split out of `guide_copy` (file size, G25): the pins and `STEP_COPY` stay there; the lines here
are picked and filled by `guide_view`. No logic here.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

LABEL_NEXT_TO: Final = "next: {page}"  # the forward button when the next step is on another page
# the one-word page names the forward buttons use (wording v5 {page_short}), by step route
PAGE_SHORT: Final[Mapping[str, str]] = MappingProxyType(
    {
        "/accounts": "Accounts",
        "/settings?tab=categories": "Categories",
        "/ledger": "Ledger",
        "/ledger?view=upcoming": "Upcoming",
        "/plan/rules": "Rules",
        "/plan?tab=budget": "Budget",
        "/plan?tab=goals": "Goals",
        "/plan?tab=forecast": "Forecast",
        "/today": "Today",
    }
)
# the long names the off-path line uses ({step_page}), by step route
PAGE_LONG: Final[Mapping[str, str]] = MappingProxyType(
    {
        "/settings?tab=categories": "Settings \u203a categories",
        "/ledger?view=upcoming": "Ledger \u203a upcoming",
        "/plan/rules": "Plan \u203a rules",
        "/plan?tab=budget": "Plan \u203a budget",
        "/plan?tab=goals": "Plan \u203a goals",
        "/plan?tab=forecast": "Plan \u203a forecast",
    }
)

# Step 5, moving money (wording v5): unavailable below two accounts in one currency
TRANSFER_UNAVAILABLE: Final = "Moving money needs two accounts in the same currency."
TRANSFER_ONE_ACCOUNT: Final = "You have one account."
TRANSFER_CURRENCIES: Final = "Your accounts use different currencies."
LABEL_ADD_ACCOUNT: Final = "add an account"
ADD_ACCOUNT_URL: Final = "/accounts"
ADD_ACCOUNT_DIALOG: Final = "/accounts/new"  # `add an account` opens the new-account dialog (#777)

# Step 7, when your period starts (wording v5, spec guide-rework D9)
ANCHOR_BODY: Final = (
    "A period is how long a budget lasts. Payday is a date of {category} income. Start periods "
    "on payday, and this one would run {start} \u2013 {end}."
)
ANCHOR_BODY_BEFORE: Final = (
    "A period is how long a budget lasts. Payday is a date of {category} income. Start periods "
    "on payday, and this one would run from the 1st until your first payday: "
    "{start} \u2013 {end}."
)
ANCHOR_PAYDAY_LEAD: Final = "On payday:"
ANCHOR_PAYDAY_NEXT: Final = ", then {start} \u2013 {end}"
ANCHOR_CALENDAR_LEAD: Final = "Calendar months:"
ANCHOR_HOW_SUMMARY: Final = "how it works"
ANCHOR_HOW: Final = (
    "The income anchor is the income category whose paydays start your periods. A period starts "
    "on your latest {category} payday on or before today, received or still scheduled, and ends "
    "the day before the next one. Before your first payday, it starts on the 1st of the month. "
    "With no later payday scheduled, it runs one month. A period takes the name of the month "
    "that holds most of its days."
)
ANCHOR_SOME_INCOME: Final = "income"  # the how-it-works {category} until the preview arrives
LABEL_ANCHOR: Final = "start on payday"
LABEL_CALENDAR: Final = "keep calendar months"
ANCHOR_DONE: Final = (
    "Your periods now start on payday. This one is {month}: {start} \u2013 {end}, {left}."
)
ANCHOR_DONE_BEFORE: Final = (
    "From now on, each period runs payday to payday. Until your first payday on {payday}, this "
    "one runs {start} \u2013 {end}."
)
ANCHOR_DONE_BEFORE_UNDATED: Final = (
    "From now on, each period runs payday to payday. Until your first payday, this one runs "
    "{start} \u2013 {end}."
)
ANCHOR_DONE_CALENDAR: Final = (
    "Your periods run by calendar month: {start} \u2013 {end}. To start them on payday later, "
    "go to Settings \u203a Categories, under income anchor."
)
ANCHOR_DONE_PLAIN: Final = "Your periods now start on payday."
ANCHOR_DONE_CALENDAR_PLAIN: Final = (
    "Your periods run by calendar month. To start them on payday later, go to "
    "Settings \u203a Categories, under income anchor."
)
TASK_ONE_MONTH: Final = "change one month"
OPTIONAL_TOP: Final = " \u00b7 optional"  # steps 5 and 14 (wording v5 top line)
GOAL_HOW_FAR: Final = "How far you are toward {target}."
GOAL_HOW_FAR_PLAIN: Final = "How far you are."
ANCHOR_MISSING: Final = (
    "This step needs an income with a date. Add your pay now and the guide brings you back here."
)
LABEL_ADD_PAY: Final = "add your pay"
ADD_PAY_URL: Final = "/add?when=repeats"
# Step 10, rules: no rule yet
RULES_MISSING: Final = "Nothing repeats yet. Add your pay or a bill first."
LABEL_ADD_RULE: Final = "add a rule"

# Step 12, just this month: once a period is changed (a single task is not a list)
ONE_MONTH_DONE_OVERRIDE: Final = (
    "Your change is in. Plan \u203a Year marks this month only with \u2022 and every month of "
    "that name with \u21bb."
)

# Facts the v5 cards name (#799): the user's own values fill the slots
TRANSFER_DONE: Final = (
    "{amount} moved from {account} to {account_2}. Both balances changed; your budget didn't."
)
TRANSFER_POINT: Final = (
    "One row, from {account} to {account_2}. It never counts as income or spending."
)
PAY_DONE: Final = "{rule} repeats {cadence}. Its next date, {next_date}, is in Upcoming."
BILL_DONE: Final = "{rule} repeats {cadence}. It's due next on {next_date}, in Upcoming."
RULES_BODY: Final = "Everything that repeats lives here, starting with {rule}."
RULES_NEXT_POINT: Final = "{rule}'s next date. It stays in Upcoming until you promote it."
RULES_MENU_POINT: Final = (
    "Edit or delete {rule}. To skip one month or change one month's amount, pick view in upcoming."
)
BUDGET_BODY: Final = (
    "A budget is how much you plan to spend on a category each period. Press set budget on "
    "{expense_category}. A rough guess is fine."
)
BUDGET_DONE: Final = "{expense_category} has {amount} each period."
ONE_MONTH_DONE_NAMED: Final = (
    "{expense_category} has {amount} for {month} only. Plan \u203a Year marks it \u2022."
)
# The rest of the v5 lines (#811); each names a value of the user's own
ACCOUNT_DONE: Final = (
    "{account} is in, with {amount}. Have savings or cash too? Add them now; later you'll move "
    "money between two accounts."
)
ACCOUNT_DONE_MORE: Final = (
    "{account} and {count} more are in. Later you'll move money between your accounts."
)
ACCOUNTS_BODY: Final = "{n} things to know on this page."
ACCOUNTS_BODY_ONE: Final = "1 thing to know on this page."
ACCOUNTS_BALANCE_POINT: Final = (
    "What {account} holds now: the amount you typed, changed by every entry since."
)
ACCOUNTS_NET_WORTH_POINT: Final = "Everything you own minus what you owe, in {currency}."
ACCOUNTS_NET_WORTH_FIGURE: Final = (
    "Everything you own minus what you owe. Your net worth is {net_worth}."
)
ACCOUNTS_NET_WORTH_CONVERTED: Final = (
    "Everything you own minus what you owe. Your net worth is {net_worth}, with other "
    "currencies converted to {base_currency}."
)
BILL_POINT: Final = "Due {next_date}. Once its category has a budget, it counts as committed."
CATEGORIES_DONE: Final = "You have {income} and {expense}. The page has three groups:"
INCOME_COUNT_ONE: Final = "1 income category"
INCOME_COUNT: Final = "{n} income categories"
EXPENSE_COUNT_ONE: Final = "1 expense category"
EXPENSE_COUNT: Final = "{n} expense categories"
ENTRY_DONE: Final = "{entry} is in Actual, Ledger's list of what happened."
ENTRY_DONE_EXPENSE: Final = f"{ENTRY_DONE} Once you set a budget, it counts as spent."
PAY_DONE_LATER: Final = (
    "{rule} repeats {cadence}. Its next date, {next_date}, is in a later period: step ahead in "
    "Upcoming to see it."
)
BILL_DONE_LATER: Final = (
    "{rule} repeats {cadence}. It's due next on {next_date}, in a later period: step ahead in "
    "Upcoming to see it."
)
PLANNED_DONE: Final = "{planned} is due {due_date}. Nothing has moved yet: it waits in Upcoming."
PLANNED_DONE_TODAY: Final = "{planned} is due today. Nothing has moved yet: it waits in Upcoming."
PLANNED_DONE_LATER: Final = (
    "{planned} is due {due_date}, in a later period. Nothing has moved yet: step ahead in "
    "Upcoming to see it."
)
PLANNED_DONE_OVERDUE: Final = (
    "{planned} was due {due_date}. Nothing has moved yet: it waits in Upcoming, overdue."
)
PLANNED_PROMOTE_POINT: Final = (
    "{due} When it really happens, press it. You confirm the amount and date, and it becomes a "
    "happened entry."
)
DUE_IN_ONE: Final = "Due in 1 day."
DUE_IN: Final = "Due in {days} days."
DUE_TODAY: Final = "Due today."
OVERDUE_ONE: Final = "Overdue 1 day."
OVERDUE: Final = "Overdue {days} days."
PLANNED_DONE_PROMOTED: Final = "It's a happened entry now, in Actual."  # after the promote task
BUDGET_PERIOD_POINT: Final = (
    "{month}: {start} \u2013 {end}. It takes the name of the month that holds most of its days."
)
BUDGET_PERIOD_CALENDAR: Final = "{month}: {start} \u2013 {end}, a calendar month."
BUDGET_SCOPE_POINT: Final = (
    "Edit budget changes the amount or its scope: every month, every {month}, or this month only."
)
ONE_MONTH_BODY: Final = (
    "Open {expense_category}'s \u22ee menu, pick edit budget, then a scope: every month "
    "(default), every {month}, or this month only. Every {month} covers {month} each year."
)
YEAR_UNBUDGETED_ONE: Final = "1 expense category without a budget."
YEAR_UNBUDGETED: Final = "{n} expense categories without a budget."
ANCHOR_POINT_SET: Final = (
    "The paydays of {income_category} start your periods. Before the first payday, a period "
    "starts on the 1st."
)
ANCHOR_POINT_NOT_SET: Final = (
    "Not set: your periods are calendar months. Choose {income_category} here to start them on "
    "payday."
)
TODAY_PER_DAY_PAYDAY: Final = (
    "What's left in your budget, split over the days until payday: {days_left}."
)
TODAY_PER_DAY_CALENDAR: Final = (
    "What's left in your budget, split over the days until the period ends: {days_left}."
)
TODAY_BAR_POINT: Final = "Where you are in this period, from {start} to {end}."
TODAY_AFFORD_NONE_ASIDE: Final = "Type an amount for your new per-day figure."

DAYS_LEFT_ONE: Final = "1 day left"
DAYS_LEFT: Final = "{days} days left"

GOAL_FED_ALLOCATED: Final = " \u00b7 Set aside"  # joins the goal fed line once money is set aside
TASK_GOAL_CREATE: Final = "create a goal"
TASK_GOAL_ALLOCATE: Final = "set money aside"
TASK_OPTIONAL: Final = "optional"
TASK_PROMOTE: Final = "promote it"  # step 9's one optional task
TASK_KEY_PROMOTE: Final = "promote"  # recorded through `POST /guide/task`
GOAL_DONE_ALLOCATED: Final = (
    "{amount} in {account} is set aside for {goal}. Accounts shows it as set aside; the rest "
    "is free."
)

FINISH_LINE: Final = "guide \u00b7 done"
FINISH_TITLE: Final = "You're set up."
FINISH_BODY: Final = "From here on, log what you spend and check Today before you buy."
FINISH_ACCOUNT: Final = "your first account"
FINISH_ACCOUNT_MORE: Final = "{account} and {count} more"
FINISH_CATEGORIES: Final = "categories"
FINISH_CATEGORIES_ONE: Final = "1 category"
FINISH_CATEGORIES_COUNT: Final = "{count} categories"  # 2 or more
FINISH_BUDGET: Final = "a budget"
FINISH_BUDGET_AMOUNT: Final = "a {amount} budget"
FINISH_GOAL: Final = "a goal"
# the ledger row names the parts you did, in this order (wording v5)
FINISH_LEDGER_ENTRY: Final = "an entry"
FINISH_LEDGER_TRANSFER: Final = "a transfer"
FINISH_LEDGER_PAY: Final = "your pay"
FINISH_LEDGER_BILL: Final = "a bill"
FINISH_LEDGER: Final = "an entry, a transfer, your pay, a bill"  # none done yet
FINISH_PLANNED: Final = "a planned item"

# A skipped step shown again (wording v5): `do it now` posts TASK_KEY_REDO for the step
SKIPPED_TITLE: Final = "You skipped this step."
SKIPPED_BODY: Final = "Do it now, or go on."
LABEL_DO_NOW: Final = "do it now"
TASK_KEY_REDO: Final = "redo"

# Step 4 on a phone (below 48rem only, its own line under the body)
ENTRY_PHONE_LINE: Final = "On a phone, new entry is the + at the bottom."

# Shared card states and the help menu rows (#342)
RESUMED_NOTE: Final = "Picked up where you left off."
UNAVAILABLE_BODY: Final = "This step can't be done here. Skip it and go on."
ALREADY_DONE_ONE: Final = "You already have {existing}. Add another, or go on."
ALREADY_DONE: Final = "Your data already covers this step. Go on, or add more."
CHAPTER_DONE_TITLE: Final = "{chapter}: done."
CHAPTER_DONE_BODY: Final = "Next: {next_chapter}."
CHAPTER_LINE: Final = "chapter {number} of {total}"
MENU_TOUR: Final = "tour this page"
MENU_TAKE: Final = "take the guide"
MENU_TAKE_N: Final = "resume the guide · step {n} of {total}"
MENU_TAKE_AGAIN: Final = "take the guide again"

# Pages other than the step's route where the step's card is on path.
EXTRA_PATHS: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {"ripple": ("/plan?tab=budget",)}
)


# The card follows the user (#777, spec guide-rework D6): arrival header, off-path action,
# the prerequisite of step 6 and the resume button (wording v5)
NOW_ON: Final = "now on {page}"
LABEL_CONTINUE: Final = "continue: {page}"
LABEL_RESUME_TO: Final = "resume: {page}"
PAY_MISSING: Final = "Your pay needs an income category. Add one first."
LABEL_ADD_INCOME_CATEGORY: Final = "add a category"
CATEGORIES_URL: Final = "/settings?tab=categories"
OFF_PATH_BODY: Final = "You're on {page}. This step is on {step_page}."
OFF_PATH_HERE: Final = "another page"  # a page without a short name
