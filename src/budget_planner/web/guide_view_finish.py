"""The finish card (UG1): what the run set up, ticked from the user data (split from guide_view)."""

from __future__ import annotations

from budget_planner.domain import guide, money
from budget_planner.web import guide_copy as copy, guide_copy_steps as steps_copy
from budget_planner.web.guide_card import CardAction, GuideCard, GuideStarter, SummaryRow, find_step


def _plan_line(facts: guide.GuideFacts, currency: str) -> SummaryRow:
    parts = [
        steps_copy.FINISH_PLAN_CATEGORIES.format(count=facts.own_categories)
        if facts.own_categories
        else "",
        steps_copy.FINISH_PLAN_SALARY if facts.active_recurring_income else "",
        steps_copy.FINISH_PLAN_BUDGET.format(
            amount=money.format_figure(facts.budget_total_minor, currency)
        )
        if facts.budget_this_period
        else "",
    ]
    shown = [p for p in parts if p]
    return SummaryRow(
        len(shown) == len(parts),
        ", ".join(shown) or steps_copy.FINISH_PLAN,
        "plan",
        find_step("budget").route,
    )


def _ledger_line(facts: guide.GuideFacts) -> SummaryRow:
    parts = [
        steps_copy.FINISH_LEDGER_ENTRY if facts.actual_entries else "",
        steps_copy.FINISH_LEDGER_PLANNED if facts.planned_entries else "",
        steps_copy.FINISH_LEDGER_RULE if facts.recurring_expenses else "",
    ]
    shown = [p for p in parts if p]
    return SummaryRow(
        len(shown) == len(parts),
        ", ".join(shown) or steps_copy.FINISH_LEDGER,
        "ledger",
        find_step("entry").route,
    )


def finish_card(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    starter: GuideStarter,
    *,
    account: str,
    currency: str,
) -> GuideCard:
    """The summary after `finish` (UG1): what the run set up, ticked from the user's data.

    Version 2 has no theme row: the theme and the starter's name moved into the welcome (#775).
    """
    del state, starter  # kept for the callers; the rows read the user's data only
    rows = (
        SummaryRow(
            facts.accounts >= 1,
            account or steps_copy.FINISH_ACCOUNT,
            "accounts",
            find_step("account").route,
        ),
        _plan_line(facts, currency),
        _ledger_line(facts),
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
        pausable=False,
        summary=rows,
    )
