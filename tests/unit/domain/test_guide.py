"""Guide step catalogue, version and state machine (ADR-0192, #332)."""

from __future__ import annotations

from datetime import date

import pytest

from budget_planner.domain import guide
from budget_planner.domain.guide import GuideState

PERSISTED = {"not_started", "in_progress", "paused", "dismissed", "finished"}

KEYS = (
    "make_it_yours",
    "account",
    "accounts_tour",
    "categories",
    "salary",
    "budget",
    "entry",
    "planned",
    "recurring",
    "ripple",
    "goal",
    "today",
)


def test_version_and_step_keys() -> None:
    assert guide.GUIDE_VERSION == 1
    assert guide.STEP_KEYS == KEYS


def test_chapters_and_step_chapters() -> None:
    assert [(c.number, c.name) for c in guide.CHAPTERS] == [
        (1, "make it yours"),
        (2, "where the money is"),
        (3, "give it a shape"),
        (4, "log what happens"),
        (5, "see the ripple"),
        (6, "your daily page"),
    ]
    assert [s.chapter for s in guide.STEPS] == [1, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 6]


def test_routes_and_rings() -> None:
    assert [s.route for s in guide.STEPS] == [
        "/settings?tab=prefs",
        "/accounts",
        "/accounts",
        "/settings?tab=categories",
        "/ledger?view=upcoming",
        "/plan?tab=budget",
        "/ledger",
        "/ledger?view=upcoming",
        "/plan/rules",
        "/plan?tab=budget",
        "/plan?tab=goals",
        "/today",
    ]
    rings = {s.key: s.ring for s in guide.STEPS if s.ring}
    assert rings == {
        "account": "new-account",
        "categories": "new-category",
        "make_it_yours": "theme",
        "salary": "new-entry",
        "budget": "budget",
        "entry": "new-entry",
        "planned": "new-entry",
        "recurring": "new-rule",
        "ripple": "tab:forecast",
        "goal": "new-goal",
    }


def test_start_with_first_seven_done_opens_on_planned() -> None:
    state = guide.start(None, KEYS[:7])
    assert state.status == "in_progress"
    assert state.current_step == "planned"
    assert state.scope is None
    assert state.steps == tuple((k, "done") for k in KEYS[:7])


def test_start_opens_on_first_open_not_last_done() -> None:
    state = guide.start(None, ["account", "salary"])
    assert state.current_step == "make_it_yours"


def test_start_chapter_scope_opens_on_chapter_first_open_step() -> None:
    state = guide.start(3, ["categories"])
    assert state.current_step == "salary"
    assert state.scope == 3


def test_start_with_everything_done_ends_the_run() -> None:
    assert guide.start(None, KEYS).status == "finished"
    chapter = guide.start(2, ["account", "accounts_tour"])
    assert (chapter.status, chapter.current_step, chapter.scope) == ("paused", "categories", None)
    assert guide.display_status(chapter) == "chapter_done"


def test_start_rejects_unknown_input() -> None:
    with pytest.raises(ValueError, match="unknown guide step"):
        guide.start(None, ["nope"])
    with pytest.raises(ValueError, match="unknown guide chapter"):
        guide.start(9, [])


def test_start_records_version() -> None:
    assert guide.start(None, [], version=3).version == 3


def test_back_on_step_one_stays() -> None:
    state = guide.start(None, [])
    assert guide.back(state) == state


def test_back_moves_to_previous_step_in_scope() -> None:
    state = guide.next(guide.start(None, []))
    assert state.current_step == "account"
    assert guide.back(state).current_step == "make_it_yours"


def test_back_at_chapter_first_step_stays() -> None:
    state = guide.start(3, [])
    assert guide.back(state) == state


def test_next_marks_done_and_moves_on() -> None:
    state = guide.next(guide.start(None, []))
    assert state.current_step == "account"
    assert guide.step_status(state, "make_it_yours") == "done"


def test_skip_marks_skipped_and_moves_on() -> None:
    state = guide.skip(guide.start(None, ["make_it_yours"]))
    assert state.current_step == "accounts_tour"
    assert guide.step_status(state, "account") == "skipped"
    assert guide.step_status(state, "make_it_yours") == "done"


def test_skip_never_undoes_a_done_step() -> None:
    state = guide.mark_done(guide.start(None, []), "make_it_yours")
    state = guide.skip(state)
    assert guide.step_status(state, "make_it_yours") == "done"


def test_chapter_scope_counts_position_in_scope() -> None:
    state = guide.next(guide.start(3, []))
    assert state.current_step == "salary"
    assert guide.top_line(state) == "2/3 · give it a shape"


def test_top_line_entry_scope_all() -> None:
    state = guide.start(None, KEYS[:6])
    assert state.current_step == "entry"
    assert guide.top_line(state) == "7/12 · log what happens"


def test_top_line_empty_without_current_step() -> None:
    assert guide.top_line(GuideState()) == ""


def test_chapter_done_after_chapter_last_step() -> None:
    state = guide.start(3, ["categories", "salary"])
    assert state.current_step == "budget"
    state = guide.next(state)
    assert (state.status, state.current_step, state.scope) == ("paused", "entry", None)
    assert guide.display_status(state) == "chapter_done"
    assert state.status in PERSISTED
    assert guide.step_status(state, "budget") == "done"
    resumed = guide.resume(state)
    assert (resumed.status, resumed.current_step) == ("in_progress", "entry")
    assert guide.display_status(resumed) == "in_progress"


def test_last_chapter_end_finishes() -> None:
    state = guide.next(guide.start(6, []))
    assert (state.status, state.current_step) == ("finished", None)


def test_next_after_last_step_of_whole_guide_finishes() -> None:
    state = guide.next(guide.start(None, KEYS[:11]))
    assert (state.status, state.current_step) == ("finished", None)


def test_finish_marks_current_done() -> None:
    state = guide.finish(guide.start(None, KEYS[:11]))
    assert (state.status, state.current_step) == ("finished", None)
    assert guide.step_status(state, "today") == "done"


def test_pause_and_resume() -> None:
    running = guide.start(None, [])
    paused = guide.pause(running)
    assert paused.status == "paused"
    assert paused.current_step == "make_it_yours"
    assert guide.resume(paused) == running
    assert guide.resume(running) == running
    assert guide.pause(paused) == paused


def test_stop_dismisses_and_keeps_steps() -> None:
    state = guide.stop(guide.start(None, ["account"]))
    assert (state.status, state.current_step) == ("dismissed", None)
    assert guide.step_status(state, "account") == "done"


def test_transitions_ignored_when_not_running() -> None:
    paused = guide.pause(guide.start(None, []))
    assert guide.next(paused) == paused
    assert guide.skip(paused) == paused
    assert guide.back(paused) == paused
    assert guide.finish(paused) == paused
    idle = GuideState()
    assert guide.stop(idle) == idle


def test_mark_done_is_idempotent_and_leaves_others_open() -> None:
    state = guide.mark_done(guide.start(None, []), "account")
    state = guide.mark_done(state, "account")
    assert state.steps == (("account", "done"),)
    assert guide.step_status(state, "salary") == "todo"


def test_steps_stay_in_catalogue_order() -> None:
    state = guide.mark_done(guide.start(None, ["today"]), "account")
    assert state.steps == (("account", "done"), ("today", "done"))


_CHANGED = (("goal", 2), ("budget", 2), ("today", 3))


def _due(state: GuideState, version: int, *, started: bool = True) -> bool:
    return guide.reoffer_due(state, version, _CHANGED, started=started)


def test_reoffer_due_for_finished_older_version() -> None:
    state = GuideState(status="finished", version=1)
    assert _due(state, 2) is True
    assert _due(state, 1) is False
    dismissed = GuideState(status="finished", version=1, reoffer_dismissed_version=2)
    assert _due(dismissed, 2) is False
    assert _due(dismissed, 3) is True


def test_reoffer_due_for_a_stopped_run_only_when_it_was_started() -> None:
    stopped = GuideState(status="dismissed", version=1)
    assert _due(stopped, 2) is True
    assert _due(stopped, 2, started=False) is False


def test_changed_steps_and_no_reoffer_without_changed_steps() -> None:
    assert guide.changed_steps(1, 2, _CHANGED) == ("budget", "goal")
    assert guide.changed_steps(2, 3, _CHANGED) == ("today",)
    assert guide.changed_steps(1, 2, ()) == ()
    state = GuideState(status="finished", version=1)
    assert guide.reoffer_due(state, 2, (), started=True) is False
    assert guide.reoffer_due(state, 2, (("today", 3),), started=True) is False


@pytest.mark.parametrize("status", ["in_progress", "paused", "not_started", "chapter_done"])
def test_reoffer_not_due_unless_finished_or_stopped(status: guide.GuideStatus) -> None:
    assert _due(GuideState(status=status, version=1), 2) is False


def _facts(**kw: int | bool) -> guide.GuideFacts:
    return guide.GuideFacts(**kw)  # type: ignore[arg-type]  # kwargs are GuideFacts fields in each case


@pytest.mark.parametrize(
    ("step", "off", "on"),
    [
        ("account", {"accounts": 0}, {"accounts": 1}),
        ("categories", {"own_categories": 0}, {"own_categories": 1}),
        ("salary", {"active_recurring_income": 0}, {"active_recurring_income": 1}),
        ("budget", {"budget_this_period": 0}, {"budget_this_period": 1}),
        ("entry", {"actual_entries": 0, "planned_entries": 2}, {"actual_entries": 1}),
        ("planned", {"planned_entries": 0, "actual_entries": 2}, {"planned_entries": 1}),
        ("recurring", {"recurring_expenses": 0}, {"recurring_expenses": 1}),
        ("goal", {"goals": 0}, {"goals": 1}),
    ],
)
def test_is_done_table(step: str, off: dict[str, int], on: dict[str, int]) -> None:
    assert guide.is_done(step, _facts(**off)) is False
    assert guide.is_done(step, _facts(**on)) is True


def test_salary_ticks_whether_or_not_the_anchor_is_set() -> None:
    for anchored in (False, True):
        facts = _facts(active_recurring_income=1, income_anchor_set=anchored)
        assert guide.is_done("salary", facts) is True
    assert guide.is_done("salary", _facts(income_anchor_set=True)) is False


def test_no_data_trace_steps_are_never_derived() -> None:
    everything = _facts(
        accounts=3,
        own_categories=3,
        active_recurring_income=3,
        income_anchor_set=True,
        budget_this_period=3,
        actual_entries=3,
        planned_entries=3,
        recurring_expenses=3,
        goals=3,
    )
    for key in ("make_it_yours", "accounts_tour", "ripple", "today"):
        assert guide.is_done(key, everything) is False
    assert guide.derived_done_steps(everything) == (
        "account",
        "categories",
        "salary",
        "budget",
        "entry",
        "planned",
        "recurring",
        "goal",
    )
    assert guide.derived_done_steps(_facts()) == ()


def test_is_done_rejects_unknown_step() -> None:
    with pytest.raises(ValueError, match="unknown guide step"):
        guide.is_done("nope", _facts())


def test_payday_window_runs_payday_to_payday_around_today() -> None:
    window = guide.payday_window(date(2026, 11, 20), 7)
    assert (window.day, window.start, window.end, window.days_left) == (
        7,
        date(2026, 11, 7),
        date(2026, 12, 7),
        17,
    )


def test_payday_window_before_payday_opens_last_month_and_clamps_short_months() -> None:
    before = guide.payday_window(date(2026, 11, 3), 7)
    assert (before.start, before.end, before.days_left) == (
        date(2026, 10, 7),
        date(2026, 11, 7),
        4,
    )
    short = guide.payday_window(date(2026, 2, 10), 31)
    assert (short.start, short.end) == (date(2026, 1, 31), date(2026, 2, 28))


V390_KEYS = (
    "make_it_yours",
    "account",
    "accounts_tour",
    "categories",
    "salary",
    "budget",
    "entry",
    "planned",
    "recurring",
    "ripple",
    "goal",
    "today",
)


def test_resolve_step_keeps_known_maps_renamed_and_falls_to_scope_start() -> None:
    assert guide.resolve_step("budget") == "budget"
    assert guide.resolve_step("gone") == guide.STEP_KEYS[0]
    assert guide.resolve_step("gone", 4) == "entry"
    # a renamed key maps to its new key only once the catalogue has it
    assert guide.resolve_step("salary") == "salary"
    assert guide.resolve_step("recurring", 4) == "recurring"


@pytest.mark.parametrize("old", V390_KEYS)
def test_every_390_key_resolves_to_a_catalogue_step(old: str) -> None:
    assert guide.resolve_step(old) in guide.STEP_KEYS
    renames = dict(guide.STEP_RENAMES)
    assert old in guide.STEP_KEYS or old in renames or old in guide.REMOVED_STEPS
