"""The finish card (UG1): what the run set up, ticked from the user data (split from guide_view)."""

from __future__ import annotations

from budget_planner.domain import guide, money
from budget_planner.web import guide_copy as copy, guide_copy_steps as steps_copy
from budget_planner.web.guide_card import CardAction, GuideCard, GuideStarter, SummaryRow, find_step


def _account_row(facts: guide.GuideFacts, account: str) -> SummaryRow:
    text = account or steps_copy.FINISH_ACCOUNT
    if account and facts.accounts > 1:
        text = steps_copy.FINISH_ACCOUNT_MORE.format(account=account, count=facts.accounts - 1)
    return SummaryRow(facts.accounts >= 1, text, "accounts", find_step("account").route)


def _categories_row(facts: guide.GuideFacts) -> SummaryRow:
    text = steps_copy.FINISH_CATEGORIES
    if facts.own_categories == 1:
        text = steps_copy.FINISH_CATEGORIES_ONE
    elif facts.own_categories > 1:
        text = steps_copy.FINISH_CATEGORIES_COUNT.format(count=facts.own_categories)
    return SummaryRow(facts.own_categories >= 1, text, "settings", find_step("categories").route)


def _ledger_row(facts: guide.GuideFacts) -> SummaryRow:
    """The parts of the ledger chapters you did, one row; the planned item has its own."""
    parts = (
        (facts.actual_entries, steps_copy.FINISH_LEDGER_ENTRY),
        (facts.transit_entries, steps_copy.FINISH_LEDGER_TRANSFER),
        (facts.active_recurring_income, steps_copy.FINISH_LEDGER_PAY),
        (facts.recurring_expense_rules, steps_copy.FINISH_LEDGER_BILL),
    )
    shown = [text for count, text in parts if count > 0]
    return SummaryRow(
        bool(shown),
        ", ".join(shown) or steps_copy.FINISH_LEDGER,
        "ledger",
        find_step("entry").route,
    )


def _budget_row(facts: guide.GuideFacts, currency: str) -> SummaryRow:
    text = (
        steps_copy.FINISH_BUDGET_AMOUNT.format(
            amount=money.format_figure(facts.budget_total_minor, currency)
        )
        if facts.budget_this_period
        else steps_copy.FINISH_BUDGET
    )
    return SummaryRow(facts.budget_this_period >= 1, text, "plan", find_step("budget").route)


def finish_card(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    starter: GuideStarter,
    *,
    account: str,
    currency: str,
    has_passkey: bool = True,
) -> GuideCard:
    """The summary after `finish` (UG1): what the run set up, ticked from the user's data.

    Rows split by part (wording v5): the account, the categories, the ledger parts you did, the
    planned item, the budget and the goal. Without a passkey, the hint sits under the rows.
    Version 2 has no theme row: the theme and the starter's name moved into the welcome (#775).
    """
    del state, starter  # kept for the callers; the rows read the user's data only
    rows = (
        _account_row(facts, account),
        _categories_row(facts),
        _ledger_row(facts),
        SummaryRow(
            facts.planned_entries >= 1,
            steps_copy.FINISH_PLANNED,
            "ledger",
            find_step("planned").route,
        ),
        _budget_row(facts, currency),
        SummaryRow(
            facts.goals >= 1,
            facts.goal_name or steps_copy.FINISH_GOAL,
            "goals",
            find_step("goal").route,
        ),
    )
    return GuideCard(
        "finish",
        "today",
        steps_copy.FINISH_LINE,
        steps_copy.FINISH_TITLE,
        steps_copy.FINISH_BODY,
        (),
        (),
        (CardAction(copy.LABEL_DONE, "link", find_step("today").route, True),),
        None,
        None,
        hint="" if has_passkey else copy.STEP1_PASSKEY_HINT,
        pausable=False,
        summary=rows,
    )
