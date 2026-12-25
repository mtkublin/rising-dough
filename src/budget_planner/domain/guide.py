"""User guide: step catalogue, version and the guide state machine (ADR-0192, requirements §19).

Pure layer (ADR-0021, G22): no I/O, no clock, no randomness. Every transition returns a new
frozen `GuideState`. Completion rules over user data (`GuideFacts`) live with the service
(ADR-0192 decision 2); this module only holds the catalogue and the transitions.

Callers use the transitions module-qualified (`guide.next`, `guide.skip`, ...): `next` shadows
the builtin, so never `from ... import next`.

`GuideStatus` holds exactly the five values the `guide_state.status` CHECK accepts (migration
0024). `chapter_done` is a transient display result, never persisted: at the end of a chapter
run the transition returns status `paused` with `chapter_end=True` and `current_step` on the
next chapter's first step (scope reset to the whole guide), so the service persists `paused`
and `resume` continues at the next chapter. `display_status` maps that to `chapter_done`.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from typing import Final, Literal

from budget_planner.domain import periods

# Bump when a step catalogue entry changes (ADR-0192 decision 3).
# Version bumps start after v3.9.0 ships.
GUIDE_VERSION: Final = 1
# Hash of the step catalogue and the tour pins (G41, test_guide_catalogue_hash.py).
# A change to either fails that test until both this and GUIDE_VERSION are bumped together.
GUIDE_CATALOGUE_HASH: Final = "688f4697eec94ba4"  # pragma: allowlist secret
# (step key, GUIDE_VERSION in which its catalogue entry last changed); a bump adds the steps it
# changed here. The re-offer (UG7) runs only the steps changed after the user's version.
STEP_CHANGED_IN: Final[tuple[tuple[str, int], ...]] = ()

GuideStatus = Literal["not_started", "in_progress", "paused", "dismissed", "finished"]
DisplayStatus = GuideStatus | Literal["chapter_done"]
# `unavailable` is persisted by the guide_steps CHECK; the service (#334) derives it, the
# transitions here never produce it.
StepStatus = Literal["todo", "done", "skipped", "unavailable"]
StepKind = Literal["do", "tour", "do_tour", "explicit"]
TourKind = Literal["page", "overlay"]


@dataclass(frozen=True)
class Chapter:
    number: int
    name: str


@dataclass(frozen=True)
class Step:
    key: str
    chapter: int
    route: str
    kind: StepKind
    ring: str | None = None  # `data-guide-ring` target the card points at


CHAPTERS: Final[tuple[Chapter, ...]] = (
    Chapter(1, "make it yours"),
    Chapter(2, "where the money is"),
    Chapter(3, "give it a shape"),
    Chapter(4, "log what happens"),
    Chapter(5, "see the ripple"),
    Chapter(6, "your daily page"),
)

STEPS: Final[tuple[Step, ...]] = (
    Step("make_it_yours", 1, "/settings?tab=prefs", "explicit", ring="theme"),
    Step("account", 2, "/accounts", "do", ring="new-account"),
    Step("accounts_tour", 2, "/accounts", "tour"),
    Step("categories", 3, "/settings?tab=categories", "do_tour", ring="new-category"),
    Step("salary", 3, "/ledger?view=upcoming", "do", ring="new-entry"),
    Step("budget", 3, "/plan?tab=budget", "do_tour", ring="budget"),
    Step("entry", 4, "/ledger", "do_tour", ring="new-entry"),
    Step("planned", 4, "/ledger?view=upcoming", "do_tour", ring="new-entry"),
    Step("recurring", 4, "/plan/rules", "do_tour", ring="new-rule"),
    Step("ripple", 5, "/plan?tab=budget", "tour", ring="tab:forecast"),
    Step("goal", 5, "/plan?tab=goals", "do", ring="new-goal"),
    Step("today", 6, "/today", "tour"),
)

STEP_KEYS: Final[tuple[str, ...]] = tuple(s.key for s in STEPS)

# Stored step keys that a release renamed (old key, new key). The 3.10.0 rework renames
# `salary` to `pay` and `recurring` to `bill`; an old key whose new key is in the catalogue
# resumes there. Removed keys (`make_it_yours`, folded into the welcome) are in REMOVED_STEPS.
STEP_RENAMES: Final[tuple[tuple[str, str], ...]] = (("salary", "pay"), ("recurring", "bill"))
REMOVED_STEPS: Final[tuple[str, ...]] = ("make_it_yours",)


@dataclass(frozen=True)
class Pin:
    target: str  # `data-guide-pin` value
    line: str


@dataclass(frozen=True)
class Tour:
    """A page or overlay tour (ADR-0192 decision 4). `tour_id` is route+tab/view or overlay id."""

    tour_id: str
    kind: TourKind
    pins: tuple[Pin, ...]
    admin_only: bool = False
    needs_starter: bool = False


# Entries are added with the tour items (#350-#353, #599).
TOURS: Final[tuple[Tour, ...]] = ()

# The four overlays with a tour (#599); a pin's `line` names the slot, the card copy is in
# `web.guide_copy_overlay.OVERLAY_TOURS`. The starter drawer is not offered while it is hidden.
GUIDE_OVERLAYS: Final[tuple[Tour, ...]] = (
    Tour(
        "starter-drawer",
        "overlay",
        (
            Pin("1", "mood"),
            Pin("2", "recent feeds"),
            Pin("3", "getting set up"),
            Pin("4", "milestones"),
        ),
        needs_starter=True,
    ),
    Tour("paid-by", "overlay", (Pin("1", "find"), Pin("2", "pick"), Pin("3", "promote"))),
    Tour("new-entry", "overlay", (Pin("1", "kind"), Pin("2", "direction"), Pin("3", "amount"))),
    Tour("feedback", "overlay", (Pin("1", "type"), Pin("2", "where"), Pin("3", "attach"))),
)


@dataclass(frozen=True)
class GuideState:
    status: GuideStatus = "not_started"
    current_step: str | None = None
    scope: int | None = None  # None = whole guide, else a chapter number
    steps: tuple[tuple[str, StepStatus], ...] = ()
    version: int = GUIDE_VERSION
    reoffer_dismissed_version: int = 0
    chapter_end: bool = False  # transient, not persisted: a chapter run just ended


AnchorChoice = Literal["set", "calendar"]


@dataclass(frozen=True)
class GuideFacts:
    """Counts and flags over one user's data (ADR-0192 decision 2), built by `guide_facts`."""

    accounts: int = 0  # active accounts
    own_categories: int = 0  # live, non-system categories
    active_recurring_income: int = 0  # active income recurring rules
    income_anchor_set: bool = False
    budget_this_period: int = 0  # saved category budgets
    actual_entries: int = 0  # entries other than reconciliations (planned rows excluded)
    planned_entries: int = 0
    recurring_expenses: int = 0  # active expense recurring rules
    goals: int = 0  # live goals
    salary_category_id: int = 0  # category of the first active income rule; 0 without one
    salary_day: int = 0  # that rule's day of the month; 0 when it has none
    budget_category_id: int = 0  # first own expense category without a budget; 0 without one
    budget_total_minor: int = 0  # sum of the saved default budgets
    goal_name: str = ""  # first live goal; empty without one
    allocated_minor: int = 0  # money set aside for goals, net of releases
    allocated_account: str = ""  # the account holding the most of it; empty without any
    # v2 facts (#771): additive, the 3.9.0 rules above keep working until the catalogue switch
    own_income_categories: int = 0  # live, non-system income categories
    own_expense_categories: int = 0  # live, non-system expense categories
    transit_entries: int = 0  # entries in the Transit system category (transfers)
    recurring_expense_rules: int = 0  # active expense recurring rules (bills)
    anchor_choice: AnchorChoice | None = None  # "set" (anchor), "calendar" (chosen), else None
    budget_overrides: int = 0  # live recurring and one-off budget overrides
    goal_allocations: int = 0  # (goal, account) pairs with money net set aside
    # newest live row per kind, the ids the tour points ring; 0 without one
    focus_account_id: int = 0
    focus_entry_id: int = 0  # newest actual entry, transfers and reconciliations excluded
    focus_transfer_id: int = 0
    focus_planned_id: int = 0
    focus_pay_rule_id: int = 0  # first active income rule
    focus_bill_rule_id: int = 0  # first active expense rule
    focus_budget_category_id: int = 0  # category of the newest saved default budget


@dataclass(frozen=True)
class AnchorPeriod:
    """The pay period the step 5 done card names: its payday and `[start, end)`, `today` inside."""

    day: int
    start: date
    end: date
    days_left: int


# The `GuideFacts` count each data-derived step needs to be at least 1.
_RULE_FACTS: Final[tuple[tuple[str, str], ...]] = (
    ("account", "accounts"),
    ("categories", "own_categories"),
    ("salary", "active_recurring_income"),
    ("budget", "budget_this_period"),
    ("entry", "actual_entries"),
    ("planned", "planned_entries"),
    ("recurring", "recurring_expenses"),
    ("goal", "goals"),
)


def is_done(step: str, facts: GuideFacts) -> bool:
    """Whether the user's data satisfies the step's rule (tour and explicit steps never do).

    A salary rule ticks the step whether or not the income anchor is set (UG3).
    """
    _catalogue_step(step)
    for key, fact in _RULE_FACTS:
        if key == step:
            return int(getattr(facts, fact)) >= 1
    return False


def payday_window(today: date, day: int) -> AnchorPeriod:
    """The period the income anchor on `day` of the month would give: payday to payday."""
    this_month = periods.clamp_day(today.year, today.month, day)
    year, month = periods.shift_month(today.year, today.month, 0 if today >= this_month else -1)
    start = periods.clamp_day(year, month, day)
    next_year, next_month = periods.shift_month(year, month, 1)
    end = periods.clamp_day(next_year, next_month, day)
    return AnchorPeriod(day, start, end, periods.days_remaining(today, end))


def derived_done_steps(facts: GuideFacts) -> tuple[str, ...]:
    """Every step whose rule holds, in catalogue order."""
    return tuple(k for k in STEP_KEYS if is_done(k, facts))


def _catalogue_step(key: str) -> Step:
    for step in STEPS:
        if step.key == key:
            return step
    raise ValueError(f"unknown guide step: {key}")


def resolve_step(key: str, scope: int | None = None) -> str:
    """A stored step key mapped to a step the catalogue has.

    A key in the catalogue stays; a renamed key moves to its surviving new key; a removed or
    unknown key falls to the first step in the run's scope. Pure: the caller keeps the row.
    """
    if key in STEP_KEYS:
        return key
    renamed = dict(STEP_RENAMES).get(key)
    if renamed is not None and renamed in STEP_KEYS:
        return renamed
    return scope_steps(scope)[0].key


def scope_steps(scope: int | None) -> tuple[Step, ...]:
    """Steps of the scope in catalogue order: all of them, or one chapter's."""
    if scope is None:
        return STEPS
    return tuple(s for s in STEPS if s.chapter == scope)


def step_status(state: GuideState, key: str) -> StepStatus:
    for k, status in state.steps:
        if k == key:
            return status
    return "todo"


def _chapter(number: int) -> Chapter:
    for chapter in CHAPTERS:
        if chapter.number == number:
            return chapter
    raise ValueError(f"unknown guide chapter: {number}")


def _with_step(state: GuideState, key: str, status: StepStatus) -> GuideState:
    kept = tuple((k, s) for k, s in state.steps if k != key)
    ordered = dict((*kept, (key, status)))
    return replace(state, steps=tuple((k, ordered[k]) for k in STEP_KEYS if k in ordered))


def start(
    scope: int | None,
    done_steps: Iterable[str],
    version: int = GUIDE_VERSION,
) -> GuideState:
    """Begin a run: open on the scope's first step that is not done; none open ends the run."""
    done = frozenset(done_steps)
    for key in done:
        _catalogue_step(key)  # unknown keys are a caller bug
    in_scope = scope_steps(scope)
    if not in_scope:
        raise ValueError(f"unknown guide chapter: {scope}")
    steps: tuple[tuple[str, StepStatus], ...] = tuple((k, "done") for k in STEP_KEYS if k in done)
    open_steps = [s for s in in_scope if s.key not in done]
    first_open = open_steps[0] if open_steps else None
    if first_open is None:
        return _end_of_scope(GuideState("in_progress", None, scope, steps, version))
    return GuideState("in_progress", first_open.key, scope, steps, version)


def mark_done(state: GuideState, key: str) -> GuideState:
    """Record a step as done (derived from data); a done step stays done."""
    _catalogue_step(key)
    return _with_step(state, key, "done")


def _end_of_scope(state: GuideState) -> GuideState:
    """The scope has no step left: finished for the whole guide, else paused on the next chapter."""
    if state.scope is None:
        return replace(state, status="finished", current_step=None)
    last = STEP_KEYS.index(scope_steps(state.scope)[-1].key)
    if last + 1 >= len(STEP_KEYS):
        return replace(state, status="finished", current_step=None, scope=None)
    return replace(
        state, status="paused", current_step=STEP_KEYS[last + 1], scope=None, chapter_end=True
    )


def display_status(state: GuideState) -> DisplayStatus:
    return "chapter_done" if state.chapter_end else state.status


def _advance(state: GuideState, status: StepStatus) -> GuideState:
    if state.status != "in_progress" or state.current_step is None:
        return state
    current = state.current_step
    if step_status(state, current) == "done" and status == "skipped":
        status = "done"  # true-once-stays-done: skip never undoes a done step
    marked = _with_step(state, current, status)
    keys = [s.key for s in scope_steps(state.scope)]
    index = keys.index(current)
    if index + 1 < len(keys):
        return replace(marked, current_step=keys[index + 1])
    return _end_of_scope(marked)


def next(state: GuideState) -> GuideState:
    """Mark the current step done and move on; after the scope's last step the run ends."""
    return _advance(state, "done")


def skip(state: GuideState) -> GuideState:
    """Mark the current step skipped and move on."""
    return _advance(state, "skipped")


def back(state: GuideState) -> GuideState:
    """Previous step in scope; on the first step the state stays."""
    if state.status != "in_progress" or state.current_step is None:
        return state
    keys = [s.key for s in scope_steps(state.scope)]
    index = keys.index(state.current_step)
    if index == 0:
        return state
    return replace(state, current_step=keys[index - 1])


def pause(state: GuideState) -> GuideState:
    if state.status != "in_progress":
        return state
    return replace(state, status="paused")


def resume(state: GuideState) -> GuideState:
    if state.status != "paused":
        return state
    return replace(state, status="in_progress", chapter_end=False)


def stop(state: GuideState) -> GuideState:
    """Dismiss the run; nothing set up changes."""
    if state.status not in ("in_progress", "paused"):
        return state
    return replace(state, status="dismissed", current_step=None)


def finish(state: GuideState) -> GuideState:
    """End the whole run from its last step: the current step counts as done."""
    if state.status != "in_progress" or state.current_step is None:
        return state
    marked = _with_step(state, state.current_step, "done")
    return replace(marked, status="finished", current_step=None)


def top_line(state: GuideState) -> str:
    """`7/12 · log what happens`: position of the current step in its scope, and its chapter."""
    if state.current_step is None:
        return ""
    in_scope = scope_steps(state.scope)
    keys = [s.key for s in in_scope]
    step = _catalogue_step(state.current_step)
    chapter = _chapter(step.chapter)
    return f"{keys.index(step.key) + 1}/{len(keys)} · {chapter.name}"


def changed_steps(
    since: int,
    current: int,
    changed_in: tuple[tuple[str, int], ...],
) -> tuple[str, ...]:
    """Step keys whose catalogue entry changed after version `since`, up to `current`."""
    recorded = {key for key, version in changed_in if since < version <= current}
    return tuple(key for key in STEP_KEYS if key in recorded)


def reoffer_due(
    state: GuideState,
    current_version: int,
    changed_in: tuple[tuple[str, int], ...],
    *,
    started: bool,
) -> bool:
    """A run the user took (`started`), finished or stopped on an older version, with changed steps
    since, and not yet dismissed for the current version (UG7)."""
    return (
        started
        and state.status in ("finished", "dismissed")
        and state.version < current_version
        and state.reoffer_dismissed_version < current_version
        and bool(changed_steps(state.version, current_version, changed_in))
    )
