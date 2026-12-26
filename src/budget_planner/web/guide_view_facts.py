"""The v5 card lines that name the user's own values (#799, #811), split from guide_view.

Pure: facts in, text out. Money goes through `domain.money`, dates through `view_models`; a line
whose fact is missing returns `None` and the caller keeps the step's placeholder-free text.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import date

from budget_planner.domain import guide, money
from budget_planner.web import guide_copy_steps as steps_copy
from budget_planner.web.guide_card import CardPin
from budget_planner.web.view_models import day_month, month_name


def _with_code(minor: int, currency: str) -> str:
    return f"{money.format_figure(minor, currency)} {currency}"


def _later(facts: guide.GuideFacts, day: date) -> bool:
    """`day` falls after the current period, so the period's own list does not show it."""
    return facts.period is not None and day > facts.period.last_day


def _month(facts: guide.GuideFacts) -> str:
    """The lowercase name of the month the period carries, as the scope labels write it."""
    return month_name(facts.period.month).lower() if facts.period else ""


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
    """Step 6 (pay) and step 8 (bill) done body: the rule, its cadence and next date; a date in
    a later period says so, since the current period's list does not show it."""
    rule = facts.pay_rule if key == "pay" else facts.bill_rule
    if rule is None:
        return None
    pay = key == "pay"
    if _later(facts, rule.next_due):
        line = steps_copy.PAY_DONE_LATER if pay else steps_copy.BILL_DONE_LATER
    else:
        line = steps_copy.PAY_DONE if pay else steps_copy.BILL_DONE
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


def one_month_body(facts: guide.GuideFacts) -> str | None:
    """Step 12 body: the budgeted category's menu and the month the period carries."""
    saved = facts.budget_set
    if saved is None or facts.period is None:
        return None
    return steps_copy.ONE_MONTH_BODY.format(expense_category=saved.category, month=_month(facts))


Lines = tuple[str, tuple[CardPin, ...]]  # a card's body and points


def _one_or_n(n: int, one: str, many: str) -> str:
    return one if n == 1 else many.format(n=n)


def account_done(facts: guide.GuideFacts) -> str | None:
    """Step 1 done body: the first account and its opening balance; more accounts say so."""
    first = facts.account
    if first is None:
        return None
    if facts.accounts > 1:
        return steps_copy.ACCOUNT_DONE_MORE.format(account=first.name, count=facts.accounts - 1)
    return steps_copy.ACCOUNT_DONE.format(
        account=first.name, amount=_with_code(first.amount_minor, first.currency)
    )


def categories_done(facts: guide.GuideFacts) -> str | None:
    """Step 3 done body: the own categories per direction."""
    if facts.own_income_categories == 0 or facts.own_expense_categories == 0:
        return None
    return steps_copy.CATEGORIES_DONE.format(
        income=_one_or_n(
            facts.own_income_categories, steps_copy.INCOME_COUNT_ONE, steps_copy.INCOME_COUNT
        ),
        expense=_one_or_n(
            facts.own_expense_categories, steps_copy.EXPENSE_COUNT_ONE, steps_copy.EXPENSE_COUNT
        ),
    )


def entry_done(facts: guide.GuideFacts) -> str | None:
    """Step 4 done body: the newest entry; an expense without a budget says it counts as spent
    once one is set."""
    entry = facts.entry
    if entry is None:
        return None
    counted = entry.expense and not entry.budgeted
    line = steps_copy.ENTRY_DONE_EXPENSE if counted else steps_copy.ENTRY_DONE
    return line.format(entry=entry.name)


def _due_text(days: int) -> str:
    if days == 0:
        return steps_copy.DUE_TODAY
    if days > 0:
        return steps_copy.DUE_IN_ONE if days == 1 else steps_copy.DUE_IN.format(days=days)
    return steps_copy.OVERDUE_ONE if days == -1 else steps_copy.OVERDUE.format(days=-days)


def planned_done(facts: guide.GuideFacts) -> str | None:
    """Step 9 done body: the newest planned item and its due date; overdue, due today and a
    later period each read their own way."""
    item = facts.planned
    if item is None:
        return None
    if item.days_away < 0:
        line = steps_copy.PLANNED_DONE_OVERDUE
    elif item.days_away == 0:
        line = steps_copy.PLANNED_DONE_TODAY
    elif _later(facts, item.due):
        line = steps_copy.PLANNED_DONE_LATER
    else:
        line = steps_copy.PLANNED_DONE
    return line.format(planned=item.name, due_date=day_month(item.due))


def _body_done(key: str, facts: guide.GuideFacts, currency: str) -> str | None:
    """The done body of a step that names one fact; `None` without it or for another step."""
    if key == "one_month" and facts.budget_overrides > 0:
        return one_month_done(facts, currency) or steps_copy.ONE_MONTH_DONE_OVERRIDE
    if key in ("pay", "bill"):
        return rule_done(key, facts)
    if key == "budget":
        return budget_done(facts, currency)
    named = {
        "account": account_done,
        "categories": categories_done,
        "entry": entry_done,
        "planned": planned_done,
    }
    return named[key](facts) if key in named else None


def _period_point(facts: guide.GuideFacts) -> str | None:
    period = facts.period
    if period is None:
        return None
    anchored = facts.income_anchor_set
    line = steps_copy.BUDGET_PERIOD_POINT if anchored else steps_copy.BUDGET_PERIOD_CALENDAR
    return line.format(
        month=month_name(period.month),
        start=day_month(period.start),
        end=day_month(period.last_day),
    )


def _today_texts(facts: guide.GuideFacts) -> Mapping[str, str]:
    """The Today points that name the period and what is set aside (step 15)."""
    out: dict[str, str] = {}
    if (period := facts.period) is not None:
        left = period.days_left
        days = steps_copy.DAYS_LEFT_ONE if left == 1 else steps_copy.DAYS_LEFT.format(days=left)
        anchored = facts.income_anchor_set
        line = steps_copy.TODAY_PER_DAY_PAYDAY if anchored else steps_copy.TODAY_PER_DAY_CALENDAR
        out["per-day"] = line.format(days_left=days)
        out["period-bar"] = steps_copy.TODAY_BAR_POINT.format(
            start=day_month(period.start), end=day_month(period.last_day)
        )
    if facts.allocated_minor == 0:
        out["afford"] = steps_copy.TODAY_AFFORD_NONE_ASIDE
    return out


def _year_texts(facts: guide.GuideFacts) -> Mapping[str, str]:
    n = facts.unbudgeted_categories
    if facts.own_expense_categories == 0 or n == 0:
        return {}  # nothing to count: the point keeps its general line, or is dropped (tour_pins)
    return {"unbudgeted": _one_or_n(n, steps_copy.YEAR_UNBUDGETED_ONE, steps_copy.YEAR_UNBUDGETED)}


def _anchor_text(facts: guide.GuideFacts) -> Mapping[str, str]:
    if not facts.income_category:
        return {}
    set_up = facts.income_anchor_set
    line = steps_copy.ANCHOR_POINT_SET if set_up else steps_copy.ANCHOR_POINT_NOT_SET
    return {"anchor": line.format(income_category=facts.income_category)}


def _budget_texts(facts: guide.GuideFacts) -> Mapping[str, str]:
    point = _period_point(facts)
    if point is None:
        return {}
    return {
        "period": point,
        "override": steps_copy.BUDGET_SCOPE_POINT.format(month=_month(facts)),
    }


def _accounts_texts(facts: guide.GuideFacts, currency: str) -> Mapping[str, str]:
    out = {}
    if facts.accounts == 1 and facts.account:  # with one account the ringed row is that one
        out["balance"] = steps_copy.ACCOUNTS_BALANCE_POINT.format(account=facts.account.name)
    worth = facts.net_worth
    if worth is not None:
        line = (
            steps_copy.ACCOUNTS_NET_WORTH_CONVERTED
            if worth.foreign
            else steps_copy.ACCOUNTS_NET_WORTH_FIGURE
        )
        out["net-worth"] = line.format(
            net_worth=_with_code(worth.amount_minor, worth.currency), base_currency=worth.currency
        )
    elif currency:
        out["net-worth"] = steps_copy.ACCOUNTS_NET_WORTH_POINT.format(currency=currency)
    return out


def _bill_texts(facts: guide.GuideFacts) -> Mapping[str, str]:
    """Step 8's point on the bill's Upcoming row: the date it falls due."""
    rule = facts.bill_rule
    if rule is None:
        return {}
    return {"bill": steps_copy.BILL_POINT.format(next_date=day_month(rule.next_due))}


def _planned_texts(facts: guide.GuideFacts) -> Mapping[str, str]:
    if facts.planned is None or _later(facts, facts.planned.due):
        return {}  # a later-period item is not the row the ring lights: no Due clause
    due = _due_text(facts.planned.days_away)
    return {"promote": steps_copy.PLANNED_PROMOTE_POINT.format(due=due)}


def point_texts(key: str, facts: guide.GuideFacts, currency: str) -> Mapping[str, str]:
    """The points of step or tour `key` that name the user's own values, by target."""
    by_step = {
        "today": _today_texts,
        "plan_year": _year_texts,
        "categories": _anchor_text,
        "budget": _budget_texts,
        "planned": _planned_texts,
        "bill": _bill_texts,
    }
    if key == "accounts_tour":
        return _accounts_texts(facts, currency)
    return by_step[key](facts) if key in by_step else {}


def done_lines(
    key: str, facts: guide.GuideFacts, currency: str, ticked: tuple[str, ...], lines: Lines
) -> Lines:
    """The done card's body and points of `key`, with the user's own values where the step has
    them; `lines` (the step's placeholder-free text) stays when a fact is missing."""
    body, pins = lines
    if key == "transfer" and (moved := transfer_done(facts)) is not None:
        return moved[0], retext(pins, moved[1])
    if key == "planned" and steps_copy.TASK_KEY_PROMOTE in ticked:
        return steps_copy.PLANNED_DONE_PROMOTED, ()  # the row left Upcoming: nothing to light
    return _body_done(key, facts, currency) or body, retext(pins, point_texts(key, facts, currency))


def plain_lines(key: str, facts: guide.GuideFacts, currency: str, lines: Lines) -> Lines:
    """The waiting card's body and points naming the user's own values: steps 2 (its count),
    10 (rules), 11 (budget), 12 (the menu path) and 15 (today)."""
    body, pins = lines
    if key == "rules":
        return rules_body(facts) or body, retext(pins, rules_texts(facts))
    if key == "budget":
        return budget_body(facts) or body, retext(pins, point_texts(key, facts, currency))
    if key == "accounts_tour":
        text = _one_or_n(len(pins), steps_copy.ACCOUNTS_BODY_ONE, steps_copy.ACCOUNTS_BODY)
        return text, retext(pins, point_texts(key, facts, currency))
    if key == "one_month":
        return one_month_body(facts) or body, pins
    return body, retext(pins, point_texts(key, facts, currency))


def tour_pins(
    key: str, facts: guide.GuideFacts, currency: str, pins: tuple[CardPin, ...]
) -> tuple[CardPin, ...]:
    """A page tour's points of step or tour `key`, naming the user's own values."""
    kept = pins
    if key == "plan_year" and facts.own_expense_categories > 0 and facts.unbudgeted_categories == 0:
        kept = tuple(p for p in pins if p.target != "unbudgeted")  # every category has a budget
    return retext(kept, point_texts(key, facts, currency))
