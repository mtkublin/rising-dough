"""Guide step catalogue, version and state machine (ADR-0192, #332; version 2: #775)."""

from __future__ import annotations

from datetime import date

import pytest

from budget_planner.domain import guide
from budget_planner.domain.guide import GuideState

PERSISTED = {"not_started", "in_progress", "paused", "dismissed", "finished"}

KEYS = (
    "account",
    "accounts_tour",
    "categories",
    "entry",
    "transfer",
    "pay",
    "anchor",
    "bill",
    "planned",
    "rules",
    "budget",
    "one_month",
    "ripple",
    "goal",
    "today",
)


def test_version_and_step_keys() -> None:
    assert guide.GUIDE_VERSION == 2
    assert guide.STEP_KEYS == KEYS
    assert len(guide.STEPS) == 15


def test_chapters_and_step_chapters() -> None:
    assert [(c.number, c.name) for c in guide.CHAPTERS] == [
        (1, "where the money is"),
        (2, "give it a shape"),
        (3, "log what happened"),
        (4, "what's coming"),
        (5, "plan the period"),
        (6, "goals and your day"),
    ]
    assert [s.chapter for s in guide.STEPS] == [1, 1, 2, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 6, 6]


def test_routes_kinds_and_rings() -> None:
    assert [(s.key, s.route, s.kind) for s in guide.STEPS] == [
        ("account", "/accounts", "do"),
        ("accounts_tour", "/accounts", "tour"),
        ("categories", "/settings?tab=categories", "do_tour"),
        ("entry", "/ledger", "do_tour"),
        ("transfer", "/ledger", "do"),
        ("pay", "/ledger?view=upcoming", "do"),
        ("anchor", "/ledger?view=upcoming", "explicit"),
        ("bill", "/ledger?view=upcoming", "do"),
        ("planned", "/ledger?view=upcoming", "do_tour"),
        ("rules", "/plan/rules", "tour"),
        ("budget", "/plan?tab=budget", "do_tour"),
        ("one_month", "/plan?tab=budget", "tour"),
        ("ripple", "/plan?tab=forecast", "tour"),
        ("goal", "/plan?tab=goals", "do"),
        ("today", "/today", "tour"),
    ]
    rings = {s.key: s.ring for s in guide.STEPS if s.ring}
    assert rings == {
        "account": "new-account",
        "categories": "new-category",
        "entry": "new-entry",
        "transfer": "new-entry",
        "pay": "new-entry",
        "bill": "new-entry",
        "planned": "new-entry",
        "budget": "budget",
        "ripple": "tab:forecast",
        "goal": "new-goal",
    }


def test_the_page_order_visits_every_page_once() -> None:
    """Order B+: Accounts, categories, Ledger, Upcoming, Rules, Budget, Forecast, Goals, Today."""
    pages: list[str] = []
    for step in guide.STEPS:
        if not pages or pages[-1] != step.route:
            pages.append(step.route)
    assert pages == [
        "/accounts",
        "/settings?tab=categories",
        "/ledger",
        "/ledger?view=upcoming",
        "/plan/rules",
        "/plan?tab=budget",
        "/plan?tab=forecast",
        "/plan?tab=goals",
        "/today",
    ]


def test_the_changed_steps_of_version_2() -> None:
    assert guide.STEP_CHANGED_IN == (
        ("categories", 2),
        ("transfer", 2),
        ("pay", 2),
        ("anchor", 2),
        ("bill", 2),
        ("rules", 2),
        ("budget", 2),
        ("one_month", 2),
    )
    assert guide.changed_steps(1, 2, guide.STEP_CHANGED_IN) == (
        "categories",
        "transfer",
        "pay",
        "anchor",
        "bill",
        "rules",
        "budget",
        "one_month",
    )
    assert guide.changed_steps(2, 2, guide.STEP_CHANGED_IN) == ()


def test_start_with_first_seven_done_opens_on_bill() -> None:
    state = guide.start(None, KEYS[:7])
    assert state.status == "in_progress"
    assert state.current_step == "bill"
    assert state.scope is None
    assert state.steps == tuple((k, "done") for k in KEYS[:7])


def test_start_opens_on_first_open_not_last_done() -> None:
    state = guide.start(None, ["account", "pay"])
    assert state.current_step == "accounts_tour"


def test_start_chapter_scope_opens_on_chapter_first_open_step() -> None:
    state = guide.start(4, ["pay"])
    assert state.current_step == "anchor"
    assert state.scope == 4


def test_start_with_everything_done_ends_the_run() -> None:
    assert guide.start(None, KEYS).status == "finished"
    chapter = guide.start(1, ["account", "accounts_tour"])
    assert (chapter.status, chapter.current_step, chapter.scope) == ("paused", "categories", None)
    assert guide.display_status(chapter) == "chapter_done"


def test_start_rejects_unknown_input() -> None:
    with pytest.raises(ValueError, match="unknown guide step"):
        guide.start(None, ["nope"])
    with pytest.raises(ValueError, match="unknown guide step"):
        guide.start(None, ["make_it_yours"])  # removed in version 2
    with pytest.raises(ValueError, match="unknown guide chapter"):
        guide.start(9, [])


def test_start_records_version() -> None:
    assert guide.start(None, [], version=3).version == 3


def test_back_on_step_one_stays() -> None:
    state = guide.start(None, [])
    assert state.current_step == "account"
    assert guide.back(state) == state


def test_back_moves_to_previous_step_in_scope() -> None:
    state = guide.next(guide.start(None, []))
    assert state.current_step == "accounts_tour"
    assert guide.back(state).current_step == "account"


def test_back_at_chapter_first_step_stays() -> None:
    state = guide.start(4, [])
    assert state.current_step == "pay"
    assert guide.back(state) == state


def test_next_marks_done_and_moves_on() -> None:
    state = guide.next(guide.start(None, []))
    assert state.current_step == "accounts_tour"
    assert guide.step_status(state, "account") == "done"


def test_skip_marks_skipped_and_moves_on() -> None:
    state = guide.skip(guide.start(None, ["account"]))
    assert state.current_step == "categories"
    assert guide.step_status(state, "accounts_tour") == "skipped"
    assert guide.step_status(state, "account") == "done"


def test_skip_never_undoes_a_done_step() -> None:
    state = guide.mark_done(guide.start(None, []), "account")
    state = guide.skip(state)
    assert guide.step_status(state, "account") == "done"


def test_chapter_scope_counts_position_in_scope() -> None:
    state = guide.next(guide.start(4, []))
    assert state.current_step == "anchor"
    assert guide.top_line(state) == "2 of 4 · what's coming"


def test_top_line_counts_n_of_15() -> None:
    state = guide.start(None, KEYS[:3])
    assert state.current_step == "entry"
    assert guide.top_line(state) == "4 of 15 · log what happened"
    last = guide.start(None, KEYS[:14])
    assert guide.top_line(last) == "15 of 15 · goals and your day"


def test_top_line_empty_without_current_step() -> None:
    assert guide.top_line(GuideState()) == ""


def test_chapter_done_after_chapter_last_step() -> None:
    state = guide.start(4, ["pay", "anchor", "bill"])
    assert state.current_step == "planned"
    state = guide.next(state)
    assert (state.status, state.current_step, state.scope) == ("paused", "rules", None)
    assert guide.display_status(state) == "chapter_done"
    assert state.status in PERSISTED
    assert guide.step_status(state, "planned") == "done"
    resumed = guide.resume(state)
    assert (resumed.status, resumed.current_step) == ("in_progress", "rules")
    assert guide.display_status(resumed) == "in_progress"


def test_last_chapter_end_finishes() -> None:
    state = guide.next(guide.next(guide.start(6, [])))
    assert (state.status, state.current_step) == ("finished", None)


def test_next_after_last_step_of_whole_guide_finishes() -> None:
    state = guide.next(guide.start(None, KEYS[:14]))
    assert (state.status, state.current_step) == ("finished", None)


def test_finish_marks_current_done() -> None:
    state = guide.finish(guide.start(None, KEYS[:14]))
    assert (state.status, state.current_step) == ("finished", None)
    assert guide.step_status(state, "today") == "done"


def test_pause_and_resume() -> None:
    running = guide.start(None, [])
    paused = guide.pause(running)
    assert paused.status == "paused"
    assert paused.current_step == "account"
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
    assert guide.step_status(state, "pay") == "todo"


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


def _facts(**kw: int | bool | str | None) -> guide.GuideFacts:
    return guide.GuideFacts(**kw)  # type: ignore[arg-type]  # kwargs are GuideFacts fields in each case


@pytest.mark.parametrize(
    ("step", "off", "on"),
    [
        ("account", {"accounts": 0}, {"accounts": 1}),
        (
            "categories",
            {"own_categories": 4, "own_income_categories": 0, "own_expense_categories": 4},
            {"own_income_categories": 1, "own_expense_categories": 1},
        ),
        (
            "categories",
            {"own_categories": 2, "own_income_categories": 2, "own_expense_categories": 0},
            {"own_income_categories": 1, "own_expense_categories": 3},
        ),
        (
            "entry",
            {"actual_entries": 2, "transit_entries": 2, "planned_entries": 2},
            {"actual_entries": 3, "transit_entries": 2},
        ),
        ("transfer", {"transit_entries": 0, "actual_entries": 5}, {"transit_entries": 1}),
        (
            "pay",
            {"active_recurring_income": 0, "income_anchor_set": True},
            {"active_recurring_income": 1},
        ),
        (
            "anchor",
            {"anchor_choice": None, "active_recurring_income": 1},
            {"anchor_choice": "set"},
        ),
        (
            "anchor",
            {"anchor_choice": None, "income_anchor_set": True},
            {"anchor_choice": "calendar"},
        ),
        (
            "bill",
            {"recurring_expense_rules": 0, "recurring_expenses": 0},
            {"recurring_expense_rules": 1},
        ),
        ("planned", {"planned_entries": 0, "actual_entries": 2}, {"planned_entries": 1}),
        ("budget", {"budget_this_period": 0, "budget_overrides": 3}, {"budget_this_period": 1}),
        ("goal", {"goals": 0, "goal_allocations": 0}, {"goals": 1}),
    ],
)
def test_is_done_table(
    step: str, off: dict[str, int | str | None], on: dict[str, int | str | None]
) -> None:
    assert guide.is_done(step, _facts(**off)) is False
    assert guide.is_done(step, _facts(**on)) is True


def test_pay_ticks_whether_or_not_the_anchor_is_set() -> None:
    for choice in (None, "set", "calendar"):
        facts = _facts(active_recurring_income=1, anchor_choice=choice)
        assert guide.is_done("pay", facts) is True
    assert guide.is_done("pay", _facts(anchor_choice="set", income_anchor_set=True)) is False


def test_tour_steps_are_never_derived() -> None:
    everything = _facts(
        accounts=3,
        own_categories=3,
        own_income_categories=1,
        own_expense_categories=2,
        active_recurring_income=3,
        income_anchor_set=True,
        anchor_choice="set",
        budget_this_period=3,
        budget_overrides=2,
        actual_entries=4,
        transit_entries=1,
        planned_entries=3,
        recurring_expenses=3,
        recurring_expense_rules=3,
        goals=3,
        goal_allocations=1,
    )
    for key in ("accounts_tour", "rules", "one_month", "ripple", "today"):
        assert guide.is_done(key, everything) is False
    assert guide.derived_done_steps(everything) == (
        "account",
        "categories",
        "entry",
        "transfer",
        "pay",
        "anchor",
        "bill",
        "planned",
        "budget",
        "goal",
    )
    assert guide.derived_done_steps(_facts()) == ()


def test_is_done_rejects_unknown_and_removed_steps() -> None:
    with pytest.raises(ValueError, match="unknown guide step"):
        guide.is_done("nope", _facts())
    with pytest.raises(ValueError, match="unknown guide step"):
        guide.is_done("salary", _facts(active_recurring_income=1))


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

# Where a run stored on each 3.9.0 key lands in version 2 (whole-guide scope, nothing done).
V1_TO_V2 = {
    "make_it_yours": "account",  # removed: the first open step
    "account": "account",
    "accounts_tour": "accounts_tour",
    "categories": "categories",
    "salary": "pay",
    "budget": "budget",
    "entry": "entry",
    "planned": "planned",
    "recurring": "bill",
    "ripple": "ripple",
    "goal": "goal",
    "today": "today",
}


def test_resolve_step_keeps_known_maps_renamed_and_falls_to_first_open() -> None:
    assert guide.resolve_step("budget") == "budget"
    assert guide.resolve_step("salary") == "pay"
    assert guide.resolve_step("recurring", 4) == "bill"
    assert guide.resolve_step("gone") == "account"
    assert guide.resolve_step("gone", 4) == "pay"
    # #764's fallback is the first OPEN step of the scope now, else the scope's last step
    assert guide.resolve_step("make_it_yours", None, ["account", "accounts_tour"]) == "categories"
    assert guide.resolve_step("make_it_yours", 4, ["pay", "anchor"]) == "bill"
    assert guide.resolve_step("make_it_yours", None, KEYS) == "today"


@pytest.mark.parametrize("old", V390_KEYS)
def test_every_390_key_resolves_to_a_catalogue_step(old: str) -> None:
    assert guide.resolve_step(old) == V1_TO_V2[old]
    renames = dict(guide.STEP_RENAMES)
    assert old in guide.STEP_KEYS or old in renames or old in guide.REMOVED_STEPS


@pytest.mark.parametrize("old", V390_KEYS)
def test_a_run_stored_on_each_v1_key_migrates_to_its_v2_step(old: str) -> None:
    plan = guide.migrate_stored(old, None, (old,), ())
    assert plan.current_step == V1_TO_V2[old]
    assert plan.scope is None
    if old in dict(guide.STEP_RENAMES):
        assert (plan.renames, plan.drops) == (((old, V1_TO_V2[old]),), ())
    elif old in guide.REMOVED_STEPS:
        assert (plan.renames, plan.drops) == ((), (old,))
    else:
        assert (plan.renames, plan.drops) == ((), ())
        assert guide.needs_migration(old, None, (old,)) is False


def test_a_removed_current_step_lands_on_the_first_open_step() -> None:
    plan = guide.migrate_stored(
        "make_it_yours",
        None,
        ("make_it_yours", "account", "salary"),
        ("account", "accounts_tour", "categories", "pay"),
    )
    assert plan.current_step == "entry"
    assert plan.renames == (("salary", "pay"),)
    assert plan.drops == ("make_it_yours",)


def test_a_renamed_row_never_overwrites_its_new_key() -> None:
    plan = guide.migrate_stored("pay", None, ("salary", "pay", "recurring"), ())
    assert plan.current_step == "pay"
    assert plan.renames == (("recurring", "bill"),)
    assert plan.drops == ("salary",)


def test_a_chapter_scope_without_the_current_step_becomes_the_whole_guide() -> None:
    """3.9.0 chapter 3 was categories, salary, budget; version 2 chapter 3 is entry, transfer."""
    assert guide.needs_migration("budget", 3, ("categories",)) is True
    plan = guide.migrate_stored("budget", 3, ("categories",), ())
    assert (plan.current_step, plan.scope, plan.renames, plan.drops) == ("budget", None, (), ())
    kept = guide.migrate_stored("salary", 4, ("salary",), ())
    assert (kept.current_step, kept.scope) == ("pay", 4)


def test_nothing_to_migrate_for_a_version_2_state() -> None:
    assert guide.needs_migration(None, None, ()) is False
    assert guide.needs_migration("anchor", 4, ("account", "pay")) is False
    assert guide.needs_migration(None, None, ("make_it_yours",)) is True
    finished = guide.migrate_stored(None, None, ("make_it_yours", "recurring", "goal"), ())
    assert finished.current_step is None
    assert finished.renames == (("recurring", "bill"),)
    assert finished.drops == ("make_it_yours",)
