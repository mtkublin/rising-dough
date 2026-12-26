"""The goal step's tasks and done body (split from guide_view, file size G25)."""

from __future__ import annotations

from budget_planner.domain import guide, money
from budget_planner.web import guide_copy as copy, guide_copy_steps as steps_copy
from budget_planner.web.guide_card import CardTask


def goal_tasks(facts: guide.GuideFacts | None, currency: str) -> tuple[CardTask, ...]:
    """The goal step's two optional tasks; ticked from the goal and the money set aside."""
    if facts is None:
        return (
            CardTask(steps_copy.TASK_GOAL_CREATE, "", False),  # v5: only task 2 is optional
            CardTask(steps_copy.TASK_GOAL_ALLOCATE, steps_copy.TASK_OPTIONAL, False),
        )
    made = facts.goals >= 1
    aside = facts.goal_allocations > 0
    return (
        CardTask(steps_copy.TASK_GOAL_CREATE, facts.goal_name if made else "", made),
        CardTask(
            steps_copy.TASK_GOAL_ALLOCATE,
            money.format_figure(facts.allocated_minor, currency)
            if aside
            else steps_copy.TASK_OPTIONAL,
            aside,
        ),
    )


def goal_done(facts: guide.GuideFacts, currency: str) -> tuple[str, dict[str, str]]:
    """The goal step's done body and its pin slots; money set aside only once a pair holds it."""
    amount = money.format_figure(facts.allocated_minor, currency)
    how_far = (
        steps_copy.GOAL_HOW_FAR.format(
            target=money.format_figure(facts.goal_target_minor, facts.goal_currency)
            + f" {facts.goal_currency}"
        )
        if facts.goal_target_minor > 0
        else steps_copy.GOAL_HOW_FAR_PLAIN
    )
    fill = {"goal": facts.goal_name, "amount": amount, "how_far": how_far}
    if facts.goal_allocations > 0:
        body = steps_copy.GOAL_DONE_ALLOCATED.format(
            amount=amount, account=facts.allocated_account, goal=facts.goal_name
        )
        return body, fill
    return copy.STEP_COPY["goal"].done_body.format(goal=facts.goal_name), fill
