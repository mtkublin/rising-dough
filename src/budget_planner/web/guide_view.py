"""The guide card as a view model (ADR-0192, requirements §19 GU1.x).

One pure builder: user's guide state + facts + current path + starter view in, one frozen
`GuideCard` out (or `None` when no card shows). No I/O, no clock, no money: the router renders
the card; the copy lives in `guide_copy`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from budget_planner.domain import guide, money, periods
from budget_planner.web import (
    guide_copy as copy,
    guide_copy_overlay as overlay_copy,
    guide_copy_steps as steps_copy,
)
from budget_planner.web.guide_card import (
    GUIDE_URL,
    CardAction,
    CardDisclosure,
    CardPin,
    CardTask,
    GuideCard,
    GuideStarter,
    SummaryRow,
    Variant,
)
from budget_planner.web.guide_menu_view import (
    ChapterRow,
    GuideMenu,
    PreferencesGuide,
    menu_view,
    preferences_view,
    tour_id,
)
from budget_planner.web.view_models import day_month, month_name

# the card's model lives in `guide_card`; the callers keep importing it from here
__all__ = [
    "GUIDE_URL",
    "PIN_NEEDS",
    "CardAction",
    "CardDisclosure",
    "CardPin",
    "CardTask",
    "ChapterRow",
    "GuideCard",
    "GuideMenu",
    "GuideStarter",
    "PreferencesGuide",
    "SummaryRow",
    "TodaySlots",
    "card_view",
    "finish_card",
    "menu_view",
    "overlay_tour_card",
    "page_tour_card",
    "preferences_view",
    "today_slots",
    "tour_id",
]

_RUNNING: Final = ("in_progress", "chapter_done")


def _post(
    verb: str, label: str, *, primary: bool = False, fields: tuple[tuple[str, str], ...] = ()
) -> CardAction:
    return CardAction(label, "post", f"{GUIDE_URL}/{verb}", primary, fields)


def _find_step(key: str) -> guide.Step:
    return next(s for s in guide.STEPS if s.key == guide.resolve_step(key))


def _on_path(step: guide.Step, path: str) -> bool:
    return path == step.route or path in steps_copy.EXTRA_PATHS.get(step.key, ())


_TWO: Final = 2  # a transfer has two ends; a formula reads another rule

# A pin's `needs` fact (guide_copy.PinCopy.needs): the point shows only while it holds, so no
# point targets an element the page does not draw (spec guide-rework D12).
PIN_NEEDS: Final[Mapping[str, Callable[[guide.GuideFacts], bool]]] = MappingProxyType(
    {
        "page": lambda _f: True,  # the page always draws it (the budget hero, the forecast)
        "transfer": lambda f: f.transit_entries >= 1,
        "anchor_choice": lambda f: f.anchor_choice is not None,
        "rule": lambda f: f.active_recurring_income + f.recurring_expense_rules >= 1,
        "pay_rule": lambda f: f.active_recurring_income >= 1,
        "bill_rule": lambda f: f.recurring_expense_rules >= 1,
        "two_rules": lambda f: f.active_recurring_income + f.recurring_expense_rules >= _TWO,
        "goal": lambda f: f.goals >= 1,
        "set_aside": lambda f: f.goal_allocations > 0,
        "over_allocated": lambda f: f.over_allocated_accounts > 0,
    }
)


def _pin_shown(p: copy.PinCopy, starter: GuideStarter, facts: guide.GuideFacts | None) -> bool:
    if p.starter_only and not starter.show:
        return False
    return facts is None or not p.needs or PIN_NEEDS[p.needs](facts)


def _pins(
    pins: tuple[copy.PinCopy, ...],
    starter: GuideStarter,
    facts: guide.GuideFacts | None = None,
    fill: Mapping[str, str] | None = None,
) -> tuple[CardPin, ...]:
    """Starter-only pins drop out while the starter is hidden, and with `facts` a pin whose
    `needs` fact is false; the rest are renumbered. `fill` fills the `{slot}`s of lead and text."""
    kept = [p for p in pins if _pin_shown(p, starter, facts)]
    slots = {"{name}": starter.name, **{f"{{{k}}}": v for k, v in (fill or {}).items()}}
    first = kept[0].number if kept else 0
    return tuple(
        CardPin(
            first + i,
            p.target,
            _fill(p.lead, slots),
            _fill(p.text, slots),
            p.slot or p.number,
        )
        for i, p in enumerate(kept)
    )


def _fill(line: str, slots: Mapping[str, str]) -> str:
    for slot, value in slots.items():
        line = line.replace(slot, value)
    return line


def _goal_tasks(facts: guide.GuideFacts | None, currency: str) -> tuple[CardTask, ...]:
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


def _tasks(
    step: str,
    starter: GuideStarter,
    *,
    done: bool,
    facts: guide.GuideFacts | None = None,
    currency: str = "",
    ticked: tuple[str, ...] = (),
) -> tuple[CardTask, ...]:
    """Step 1's tasks: theme (ticked by its record-only POST) and, with the starter, its name."""
    if step == "goal":
        return _goal_tasks(facts, currency)
    if step == "one_month":  # the one optional task of step 12 shows as a single row (v5)
        changed = facts is not None and facts.budget_overrides > 0
        return (CardTask(steps_copy.TASK_ONE_MONTH, steps_copy.TASK_OPTIONAL, changed),)
    if step != "make_it_yours" or not starter.show:
        return ()  # a single task is not a list: tasks show with 2 or more
    named = done or starter.name_set
    return (
        CardTask(
            copy.TASK_THEME,
            copy.TASK_THEME_HINT,
            done or copy.TASK_KEY_THEME in ticked,
            copy.TASK_KEY_THEME,
        ),
        CardTask(
            copy.TASK_NAME.format(name=starter.name),
            starter.name if named else copy.TASK_NAME_HINT,
            named,
        ),
    )


def _step_body(step: str, starter: GuideStarter) -> str:
    if step == "make_it_yours" and starter.show:
        return copy.STEP1_BODY_STARTER.format(name=starter.name)
    if step == "make_it_yours":
        return copy.STEP1_BODY_HIDDEN.format(name=starter.name)
    return copy.STEP_COPY[step].body


def _fed_line(step: str, starter: GuideStarter, facts: guide.GuideFacts) -> str | None:
    fed = copy.STEP_COPY[step].fed
    if fed is None or not starter.show:
        return None
    if step == "goal" and facts.goal_allocations > 0:
        fed += steps_copy.GOAL_FED_ALLOCATED
    return copy.FED_LINE.format(fed=fed, name=starter.name)


# the tours that tick by reading (v2, #775); ripple ticks when the forecast opens
_READ_ONLY_TOURS = frozenset({"accounts_tour", "rules", "one_month"})


def _next_label(state: guide.GuideState, key: str) -> str:
    """`next`, or `next: Ledger` when the next step of the scope is on another page (D6)."""
    keys = [s.key for s in guide.scope_steps(state.scope)]
    index = keys.index(key) if key in keys else len(keys)
    if index + 1 >= len(keys):
        return copy.LABEL_NEXT
    here, there = _find_step(key).route, _find_step(keys[index + 1]).route
    page = steps_copy.PAGE_SHORT.get(there)
    return steps_copy.LABEL_NEXT_TO.format(page=page) if there != here and page else copy.LABEL_NEXT


def _next(state: guide.GuideState, key: str, *, primary: bool = True) -> CardAction:
    return _post("next", _next_label(state, key), primary=primary)


def _primary(state: guide.GuideState, key: str) -> CardAction | None:
    """The action that moves on by itself; steps waiting for the user's own action have none."""
    if key in _READ_ONLY_TOURS:
        return _next(state, key)
    if key == "today":
        return _post("finish", copy.LABEL_FINISH, primary=True)
    return None


def _nav(state: guide.GuideState, key: str) -> tuple[CardAction, ...]:
    first = guide.scope_steps(state.scope)[0].key == key
    back = () if first else (_post("back", copy.LABEL_BACK),)
    return (*back, _post("skip", copy.LABEL_SKIP))


_OPTIONAL_STEPS: Final = frozenset({"transfer", "goal"})  # v5: their top line adds "optional"


def _top_line(state: guide.GuideState, key: str) -> str:
    top = guide.top_line(state)
    return f"{top}{steps_copy.OPTIONAL_TOP}" if key in _OPTIONAL_STEPS else top


def _chapter_done(step: guide.Step) -> GuideCard:
    finished = guide.CHAPTERS[step.chapter - 2]
    upcoming = guide.CHAPTERS[step.chapter - 1]
    return GuideCard(
        "chapter_done",
        step.key,
        steps_copy.CHAPTER_LINE.format(number=finished.number, total=len(guide.CHAPTERS)),
        steps_copy.CHAPTER_DONE_TITLE.format(chapter=finished.name),
        steps_copy.CHAPTER_DONE_BODY.format(next_chapter=upcoming.name),
        (),
        (),
        (_post("resume", copy.LABEL_KEEP_GOING, primary=True), _post("pause", copy.LABEL_PAUSE)),
        None,
        None,
    )


def _already_done(existing: str, key: str) -> str:
    if key == "account" and existing:
        return steps_copy.ALREADY_DONE_ONE.format(existing=existing)
    return steps_copy.ALREADY_DONE


def _window_days(window: periods.PeriodWindow) -> tuple[str, str]:
    """A window's first and last day as the card writes them (`1 dec`, `27 dec`)."""
    return day_month(window.start), day_month(window.last_day)


def _days_left(days: int) -> str:
    return steps_copy.DAYS_LEFT_ONE if days == 1 else steps_copy.DAYS_LEFT.format(days=days)


def _period_month(window: periods.PeriodWindow) -> str:
    return month_name(periods.window_label_month(window)[1])


def _anchor_window(facts: guide.GuideFacts, preview: guide.AnchorPreview) -> periods.PeriodWindow:
    """The window the user's choice gives: payday to payday under the anchor, else the month."""
    return preview.payday if facts.anchor_choice == "set" else preview.calendar


def _anchor_done(facts: guide.GuideFacts, preview: guide.AnchorPreview | None) -> str:
    """The anchor step's done body: the real window of the choice and where to change it."""
    if preview is None:  # the stored choice alone, until the card has the windows
        if facts.anchor_choice == "set":
            return f"{steps_copy.ANCHOR_DONE_PLAIN} {copy.ANCHOR_CHANGE}"
        return steps_copy.ANCHOR_DONE_CALENDAR_PLAIN
    if facts.anchor_choice != "set":
        start, end = _window_days(preview.calendar)
        return steps_copy.ANCHOR_DONE_CALENDAR.format(start=start, end=end)
    start, end = _window_days(preview.payday)
    if preview.starts_on_payday:
        line = steps_copy.ANCHOR_DONE.format(
            month=_period_month(preview.payday),
            start=start,
            end=end,
            left=_days_left(preview.days_left),
        )
    elif preview.next_payday is not None:
        line = steps_copy.ANCHOR_DONE_BEFORE.format(
            payday=day_month(preview.next_payday), start=start, end=end
        )
    else:
        line = steps_copy.ANCHOR_DONE_BEFORE_UNDATED.format(start=start, end=end)
    return f"{line} {copy.ANCHOR_CHANGE}"


def _anchor_pins(
    facts: guide.GuideFacts, preview: guide.AnchorPreview | None, starter: GuideStarter
) -> tuple[CardPin, ...]:
    if preview is None:
        return ()
    window = _anchor_window(facts, preview)
    start, end = _window_days(window)
    fill = {"month": _period_month(window), "start": start, "end": end}
    return _pins(copy.STEP_COPY["anchor"].done_pins, starter, facts, fill)


def _anchor_card(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    top: str,
    preview: guide.AnchorPreview | None,
    *,
    variant: Variant,
) -> GuideCard:
    """Step 7 waiting for the choice: the payday window, the calendar month and the two choices;
    without an income rule, the prerequisite card that sends the user to add their pay. Without
    the preview (a caller that does not pass it yet) the card keeps the step's own body."""
    if preview is None and not PIN_NEEDS["pay_rule"](facts):
        return _prerequisite(
            state, "anchor", top, steps_copy.ANCHOR_MISSING, steps_copy.LABEL_ADD_PAY
        )
    body, hint = _anchor_offer_lines(preview)
    category = preview.category if preview else steps_copy.ANCHOR_SOME_INCOME
    offer = (
        _post("anchor-skip", steps_copy.LABEL_CALENDAR),
        _post(
            "anchor",
            steps_copy.LABEL_ANCHOR,
            primary=True,
            fields=(("category_id", str(facts.salary_category_id)),),
        ),
    )
    return GuideCard(
        variant,
        "anchor",
        top,
        copy.STEP_COPY["anchor"].title,
        body,
        (),
        (),
        _nav(state, "anchor"),
        None,
        None,
        hint=hint,
        offer=offer,
        disclosure=CardDisclosure(
            steps_copy.ANCHOR_HOW_SUMMARY, steps_copy.ANCHOR_HOW.format(category=category)
        ),
    )


def _anchor_offer_lines(preview: guide.AnchorPreview | None) -> tuple[str, str]:
    """The anchor step's body and calendar line; without the preview, the step's own body."""
    if preview is None:
        return copy.STEP_COPY["anchor"].body, ""
    start, end = _window_days(preview.payday)
    body = steps_copy.ANCHOR_BODY if preview.starts_on_payday else steps_copy.ANCHOR_BODY_BEFORE
    month_start, month_end = _window_days(preview.calendar)
    line = steps_copy.ANCHOR_CALENDAR_LINE.format(start=month_start, end=month_end)
    return body.format(category=preview.category, start=start, end=end), line


def _transfer_blocked(
    state: guide.GuideState, facts: guide.GuideFacts, top: str
) -> GuideCard | None:
    """Step 5 needs two accounts in one currency: below that, unavailable, with a way to add one."""
    if facts.same_currency_accounts >= _TWO or guide.is_done("transfer", facts):
        return None
    reason = {0: "", 1: f" {steps_copy.TRANSFER_ONE_ACCOUNT}"}.get(
        facts.accounts, f" {steps_copy.TRANSFER_CURRENCIES}"
    )
    add = CardAction(steps_copy.LABEL_ADD_ACCOUNT, "link", steps_copy.ADD_ACCOUNT_URL, True)
    return GuideCard(
        "unavailable",
        "transfer",
        top,
        copy.STEP_COPY["transfer"].title,
        f"{steps_copy.TRANSFER_UNAVAILABLE}{reason}",
        (),
        (),
        (add, *_nav(state, "transfer")),
        None,
        None,
    )


def _rules_missing(state: guide.GuideState, facts: guide.GuideFacts, top: str) -> GuideCard | None:
    """Step 10 with nothing repeating: the prerequisite card, `add a rule` opens new entry."""
    if PIN_NEEDS["rule"](facts):
        return None
    return _prerequisite(state, "rules", top, steps_copy.RULES_MISSING, steps_copy.LABEL_ADD_RULE)


def _prerequisite(state: guide.GuideState, key: str, top: str, body: str, add: str) -> GuideCard:
    """A step whose input is missing (spec D12): `add {x}` opens new entry on repeats."""
    action = CardAction(add, "link", steps_copy.ADD_PAY_URL, True)
    title = copy.STEP_COPY[key].title
    return GuideCard(
        "prerequisite", key, top, title, body, (), (), (action, *_nav(state, key)), None, None
    )


def _goal_done(facts: guide.GuideFacts, currency: str) -> tuple[str, dict[str, str]]:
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


def _done_card(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    key: str,
    top: str,
    starter: GuideStarter,
    *,
    anchor: guide.AnchorPreview | None,
    currency: str,
) -> GuideCard:
    text = copy.STEP_COPY[key]
    body = text.done_body
    pins = _pins(text.done_pins, starter, facts)
    if key == "anchor":
        body, pins = _anchor_done(facts, anchor), _anchor_pins(facts, anchor, starter)
    elif key == "goal":
        body, fill = _goal_done(facts, currency)
        pins = _pins(text.done_pins, starter, facts, fill)
    elif key == "one_month" and facts.budget_overrides > 0:
        body = steps_copy.ONE_MONTH_DONE_OVERRIDE
    fed_line = _fed_line(key, starter, facts)
    return GuideCard(
        "done",
        key,
        top,
        text.title,
        body,
        _tasks(key, starter, done=True, facts=facts, currency=currency),
        pins,
        (*_nav(state, key), _next(state, key)),
        None,
        fed_line,
        fed_state=starter.state if fed_line else "",
    )


def _interrupt(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    step: guide.Step,
    path: str,
    starter: GuideStarter,
    *,
    existing: str,
    anchor: guide.AnchorPreview | None,
) -> GuideCard | None:
    """Unavailable, already-done (from data) and off-path cards; `None` for the plain step."""
    key = step.key
    title = copy.STEP_COPY[key].title
    top = _top_line(state, key)
    nav = _nav(state, key)
    if guide.step_status(state, key) == "unavailable":
        return GuideCard(
            "unavailable", key, top, title, steps_copy.UNAVAILABLE_BODY, (), (), nav, None, None
        )
    if key == "transfer" and (blocked := _transfer_blocked(state, facts, top)) is not None:
        return blocked
    if key == "anchor" and guide.is_done(key, facts):
        # the choice just made (or made before) reads as done: its period-specific done text
        return _done_card(state, facts, key, top, starter, anchor=anchor, currency="")
    if guide.is_done(key, facts):
        actions = (*nav, _next(state, key))
        return GuideCard(
            "already_done",
            key,
            top,
            title,
            _already_done(existing, key),
            (),
            (),
            actions,
            None,
            None,
        )
    if _on_path(step, path):
        return None
    actions = (
        CardAction(copy.TAKE_ME_BACK, "link", step.route, True),
        _post("pause", copy.LABEL_PAUSE),
    )
    return GuideCard(
        "off_path", key, top, title, _step_body(key, starter), (), (), actions, None, None
    )


def _ring(step: guide.Step, facts: guide.GuideFacts) -> str | None:
    """The ring key the card names; the budget step rings its first open category's control."""
    if step.key == "budget":
        return f"budget:{facts.budget_category_id}" if facts.budget_category_id else None
    return step.ring


def _plain_card(
    state: guide.GuideState,
    step: guide.Step,
    top: str,
    starter: GuideStarter,
    facts: guide.GuideFacts,
    *,
    resumed: bool,
    currency: str,
    ticked: tuple[str, ...] = (),
    anchor: guide.AnchorPreview | None = None,
) -> GuideCard:
    """The step on its own page, waiting for the user."""
    key = step.key
    text = copy.STEP_COPY[key]
    nav = _nav(state, key)
    primary = _primary(state, key)
    variant: Variant = "resumed" if resumed else ("tour" if step.kind == "tour" else "do")
    if key == "anchor":
        return _anchor_card(state, facts, top, anchor, variant=variant)
    if key == "rules" and (missing := _rules_missing(state, facts, top)) is not None:
        return missing
    return GuideCard(
        variant,
        key,
        top,
        text.title,
        _step_body(key, starter),
        _tasks(key, starter, done=False, facts=facts, currency=currency, ticked=ticked),
        _pins(text.pins, starter, facts),
        (*nav, primary) if primary else nav,
        _ring(step, facts),
        None,
        copy.STEP1_PASSKEY_HINT if key == "make_it_yours" and starter.show else "",
        steps_copy.RESUMED_NOTE if resumed else "",
    )


def card_view(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    path: str,
    starter: GuideStarter,
    *,
    existing: str = "",
    resumed: bool = False,
    period: guide.AnchorPeriod | None = None,
    anchor: guide.AnchorPreview | None = None,
    currency: str = "",
    ticked: tuple[str, ...] = (),
) -> GuideCard | None:
    """The card for `path`, or `None` when none shows (not running, paused, dismissed, finished).

    `existing` is the name of the user's first account, for the already-done line of the
    `account` step; `resumed` marks the first card after a resume; `anchor` holds the windows
    the anchor step names (`guide_facts.anchor_preview`); `period` is the 3.9.0 salary window,
    no longer drawn (the anchor moved to step 7, #778); `currency` formats the goal step's
    amounts; `ticked` are the recorded sub-tasks of the current step.
    """
    del period  # still passed by guide_page until it passes `anchor` (#777)
    key = state.current_step
    if key is None or guide.display_status(state) not in _RUNNING:
        return None
    step = _find_step(key)
    if state.chapter_end:
        return _chapter_done(step)
    top = _top_line(state, key)
    if guide.step_status(state, key) == "done":
        return _done_card(state, facts, key, top, starter, anchor=anchor, currency=currency)
    interrupt = _interrupt(state, facts, step, path, starter, existing=existing, anchor=anchor)
    if interrupt is not None:
        return interrupt
    return _plain_card(
        state,
        step,
        top,
        starter,
        facts,
        resumed=resumed,
        currency=currency,
        ticked=ticked,
        anchor=anchor,
    )


@dataclass(frozen=True)
class TodaySlots:
    """The Today page's slot numbers for the goals card and upcoming: they shift up by one
    while the starter is hidden, like the renumbered lines of the step 12 card."""

    goals: int
    upcoming: int


def today_slots(starter_shown: bool) -> TodaySlots:
    return TodaySlots(5, 6) if starter_shown else TodaySlots(4, 5)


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
        _find_step("budget").route,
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
        _find_step("entry").route,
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
            _find_step("account").route,
        ),
        _plan_line(facts, currency),
        _ledger_line(facts),
        SummaryRow(
            facts.goals >= 1,
            facts.goal_name or steps_copy.FINISH_GOAL,
            "goals",
            _find_step("goal").route,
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
        (CardAction(copy.LABEL_DONE, "link", _find_step("today").route, True),),
        None,
        None,
        pausable=False,
        summary=rows,
    )


def page_tour_card(page: str, starter: GuideStarter, url: str | None = None) -> GuideCard | None:
    """The tour card of a page (its step tour's lines, no pause, a `done` link back), or `None`.

    `page` is the tour id; `url` is the page itself when its id is a pattern (a goal's detail).
    """
    tour = copy.PAGE_TOURS.get(page)
    if tour is None:
        return None
    if tour.pins:
        pins = tour.pins
    else:
        text = copy.STEP_COPY[tour.step]
        # a point the step shows both while doing and once done is one point of the tour
        pins = tuple({p.target: p for p in (*text.pins, *text.done_pins)}.values())
    body = tour.body or _step_body(tour.step, starter)
    return GuideCard(
        "tour",
        tour.step,
        copy.PAGE_TOUR_LINE.format(where=copy.PAGE_TOUR_WHERE[page]),
        tour.title,
        body,
        (),
        _pins(pins, starter),
        (CardAction(copy.LABEL_GOT_IT, "link", url or page, True),),
        None,
        None,
        pausable=False,
    )


def overlay_tour_card(overlay: str, starter: GuideStarter) -> GuideCard | None:
    """The tour card of an overlay (#599); `None` if unknown, or the starter's while it is hidden.

    `got it` posts to `/guide/tour/seen`: the tour is remembered for this user and the card closes.
    """
    tour = overlay_copy.OVERLAY_TOURS.get(overlay)
    entry = next((t for t in guide.GUIDE_OVERLAYS if t.tour_id == overlay), None)
    if tour is None or entry is None or (entry.needs_starter and not starter.show):
        return None
    return GuideCard(
        "tour",
        tour.step,
        overlay_copy.OVERLAY_TOP_LINES[overlay],
        _fill(tour.title, {"{name}": starter.name}),
        "",
        (),
        _pins(tour.pins, starter),
        (CardAction(copy.LABEL_GOT_IT, "post", f"{GUIDE_URL}/tour/seen?overlay={overlay}"),),
        None,
        None,
        pausable=False,
    )
