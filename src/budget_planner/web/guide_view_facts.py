"""The v5 card lines that name the user's own values (#799), split from guide_view (file size).

Pure: facts in, text out. Money goes through `domain.money`, dates through `view_models`; a line
whose fact is missing returns `None` and the caller keeps the step's placeholder-free text.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from budget_planner.domain import guide, money
from budget_planner.web import guide_copy_steps as steps_copy
from budget_planner.web.guide_card import CardPin
from budget_planner.web.view_models import day_month, month_name


def _with_code(minor: int, currency: str) -> str:
    return f"{money.format_figure(minor, currency)} {currency}"


def transfer_done(facts: guide.GuideFacts) -> tuple[str, Mapping[str, str]] | None:
    """Step 5 done body and its point's text (by target), naming the amount and both accounts."""
    moved = facts.transfer
    if moved is None:
        return None
    fill = {"account": moved.source, "account_2": moved.destination}
    amount = _with_code(moved.amount_minor, moved.currency)
    point = steps_copy.TRANSFER_POINT.format(**fill)
    return steps_copy.TRANSFER_DONE.format(amount=amount, **fill), {"transfer": point}


def rule_done(key: str, facts: guide.GuideFacts) -> str | None:
    """Step 6 (pay) and step 8 (bill) done body: the rule, its cadence and next date."""
    rule = facts.pay_rule if key == "pay" else facts.bill_rule
    if rule is None:
        return None
    line = steps_copy.PAY_DONE if key == "pay" else steps_copy.BILL_DONE
    return line.format(rule=rule.name, cadence=rule.cadence, next_date=day_month(rule.next_due))


def rules_body(facts: guide.GuideFacts) -> str | None:
    """Step 10 body: starts with the pay rule, else the bill."""
    rule = facts.pay_rule or facts.bill_rule
    return steps_copy.RULES_BODY.format(rule=rule.name) if rule else None


def rules_texts(facts: guide.GuideFacts) -> Mapping[str, str]:
    """Step 10's next-date and menu points by target, naming the pay and the bill."""
    out = {}
    if facts.pay_rule:
        out["next"] = steps_copy.RULES_NEXT_POINT.format(rule=facts.pay_rule.name)
    if facts.bill_rule:
        out["menu"] = steps_copy.RULES_MENU_POINT.format(rule=facts.bill_rule.name)
    return out


def retext(pins: tuple[CardPin, ...], texts: Mapping[str, str]) -> tuple[CardPin, ...]:
    """`pins` with the text of those named in `texts` (by target) replaced."""
    return tuple(replace(p, text=texts[p.target]) if p.target in texts else p for p in pins)


def budget_body(facts: guide.GuideFacts) -> str | None:
    """Step 11 body: the category the ring is on."""
    name = facts.budget_category_name
    return steps_copy.BUDGET_BODY.format(expense_category=name) if name else None


def budget_done(facts: guide.GuideFacts, currency: str) -> str | None:
    """Step 11 done body: the category and its amount."""
    saved = facts.budget_set
    if saved is None:
        return None
    return steps_copy.BUDGET_DONE.format(
        expense_category=saved.category, amount=_with_code(saved.amount_minor, currency)
    )


def one_month_done(facts: guide.GuideFacts, currency: str) -> str | None:
    """Step 12 done body once one period has its own amount."""
    change = facts.month_change
    if change is None:
        return None
    return steps_copy.ONE_MONTH_DONE_NAMED.format(
        expense_category=change.category,
        amount=_with_code(change.amount_minor, currency),
        month=month_name(change.month).lower(),
    )


Lines = tuple[str, tuple[CardPin, ...]]  # a card's body and points


def _body_done(key: str, facts: guide.GuideFacts, currency: str) -> str | None:
    """The done body of a step that names one fact; `None` without it or for another step."""
    if key == "one_month" and facts.budget_overrides > 0:
        return one_month_done(facts, currency) or steps_copy.ONE_MONTH_DONE_OVERRIDE
    if key in ("pay", "bill"):
        return rule_done(key, facts)
    return budget_done(facts, currency) if key == "budget" else None


def done_lines(
    key: str, facts: guide.GuideFacts, currency: str, ticked: tuple[str, ...], lines: Lines
) -> Lines:
    """The done card's body and points of `key`, with the user's own values where the step has
    them; `lines` (the step's placeholder-free text) stays when a fact is missing."""
    body, pins = lines
    if key == "transfer" and (moved := transfer_done(facts)) is not None:
        return moved[0], retext(pins, moved[1])
    if key == "planned" and steps_copy.TASK_KEY_PROMOTE in ticked:
        return steps_copy.PLANNED_DONE_PROMOTED, pins
    return _body_done(key, facts, currency) or body, pins


def plain_lines(key: str, facts: guide.GuideFacts, lines: Lines) -> Lines:
    """The waiting card's body and points of step 10 (rules) and 11 (budget) naming the user's
    own rule and category."""
    body, pins = lines
    if key == "rules":
        return rules_body(facts) or body, retext(pins, rules_texts(facts))
    if key == "budget":
        return budget_body(facts) or body, pins
    return body, pins
