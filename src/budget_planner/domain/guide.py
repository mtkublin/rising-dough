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
from typing import Final, Literal

# Bump when a step catalogue entry changes (ADR-0192 decision 3).
GUIDE_VERSION: Final = 1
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
    Step("make_it_yours", 1, "/settings?tab=prefs", "explicit"),
    Step("account", 2, "/accounts", "do"),
    Step("accounts_tour", 2, "/accounts", "tour"),
    Step("categories", 3, "/settings?tab=categories", "do_tour"),
    Step("salary", 3, "/ledger?view=upcoming", "do", ring="new-entry"),
    Step("budget", 3, "/plan?tab=budget", "do_tour"),
    Step("entry", 4, "/ledger", "do_tour", ring="new-entry"),
    Step("planned", 4, "/ledger?view=upcoming", "do_tour", ring="new-entry"),
    Step("recurring", 4, "/plan/rules", "do_tour", ring="new-rule"),
    Step("ripple", 5, "/plan?tab=budget", "tour"),
    Step("goal", 5, "/plan?tab=goals", "do"),
    Step("today", 6, "/today", "tour"),
)

STEP_KEYS: Final[tuple[str, ...]] = tuple(s.key for s in STEPS)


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


@dataclass(frozen=True)
class GuideState:
    status: GuideStatus = "not_started"
    current_step: str | None = None
    scope: int | None = None  # None = whole guide, else a chapter number
    steps: tuple[tuple[str, StepStatus], ...] = ()
    version: int = GUIDE_VERSION
    reoffer_dismissed_version: int = 0
    chapter_end: bool = False  # transient, not persisted: a chapter run just ended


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


def derived_done_steps(facts: GuideFacts) -> tuple[str, ...]:
    """Every step whose rule holds, in catalogue order."""
    return tuple(k for k in STEP_KEYS if is_done(k, facts))


def _catalogue_step(key: str) -> Step:
    for step in STEPS:
        if step.key == key:
            return step
    raise ValueError(f"unknown guide step: {key}")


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
