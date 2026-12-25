"""Guide card view model (#335): exact copy, off-path, already-done, fed line, actions."""

from __future__ import annotations

import dataclasses

import pytest

from budget_planner.domain import guide
from budget_planner.web import guide_copy
from budget_planner.web.guide_view import (
    GuideCard,
    GuideStarter,
    card_view,
    finish_card,
    page_tour_card,
)

LEVI = GuideStarter(show=True, name="Levi")
HIDDEN = GuideStarter(show=False, name="Levi")
NO_FACTS = guide.GuideFacts()


def _state(
    step: str,
    *,
    scope: int | None = None,
    steps: tuple[tuple[str, guide.StepStatus], ...] = (),
) -> guide.GuideState:
    return guide.GuideState("in_progress", step, scope, steps)


def _card(
    step: str,
    path: str,
    starter: GuideStarter = LEVI,
    facts: guide.GuideFacts = NO_FACTS,
    **kw: object,
) -> GuideCard:
    card = card_view(_state(step, **kw), facts, path, starter)  # type: ignore[arg-type]  # test passthrough
    assert card is not None
    return card


def _labels(card: GuideCard) -> list[str]:
    return [a.label for a in card.actions]


def test_top_line_for_entry_step() -> None:
    assert _card("entry", "/ledger").top_line == "4 of 15 · log what happened"


def test_chapter_scope_counts_in_chapter() -> None:
    assert _card("bill", "/ledger?view=upcoming", scope=4).top_line == "3 of 4 · what's coming"


def test_card_is_frozen() -> None:
    card = _card("entry", "/ledger")
    with pytest.raises(dataclasses.FrozenInstanceError):
        card.title = "x"  # type: ignore[misc]  # frozen on purpose


def test_off_path_has_no_ring_and_takes_back_to_the_step() -> None:
    card = _card("budget", "/accounts")
    assert card.variant == "off_path"
    assert card.ring is None
    back = card.actions[0]
    assert (back.label, back.kind, back.target) == ("take me back", "link", "/plan?tab=budget")


def test_on_path_ring_is_the_step_target() -> None:
    card = _card("entry", "/ledger")
    assert (card.variant, card.ring) == ("do", "new-entry")


def test_already_done_account_names_the_existing_one() -> None:
    state = _state("account")
    facts = guide.GuideFacts(accounts=1)
    card = card_view(state, facts, "/accounts", LEVI, existing="mBank Checking")
    assert card is not None
    assert card.variant == "already_done"
    assert card.body == "You already have one: mBank Checking. Add another, or move on."
    assert "next" in _labels(card)
    assert next(a for a in card.actions if a.label == "next").primary


def test_fed_line_with_default_name() -> None:
    card = _card("entry", "/ledger", steps=(("entry", "done"),))
    assert card.variant == "done"
    assert card.fed_line == "First entry · Levi's fed"


def test_fed_line_uses_renamed_starter() -> None:
    card = _card("entry", "/ledger", GuideStarter(True, "Bułka"), steps=(("entry", "done"),))
    assert card.fed_line == "First entry · Bułka's fed"


def test_hidden_starter_has_no_fed_line_and_no_dough_word() -> None:
    for key in guide.STEP_KEYS:
        card = _card(key, "/nowhere", HIDDEN, steps=((key, "done"),))
        assert card.fed_line is None
        text = " ".join(
            [card.title, card.body, card.hint, card.note]
            + [p.lead + p.text for p in card.pins]
            + [t.label for t in card.tasks]
        ).lower()
        assert "levi" not in text
        assert "starter" not in text
        assert "dough" not in text


def test_hidden_starter_step_one_plain_and_today_pin_dropped() -> None:
    # v2 step 1 is the account (the former "make it yours" moved into the welcome, #775)
    one = _card("account", "/accounts", HIDDEN)
    assert one.body == (
        "Accounts are where your money actually sits: a bank account, savings, cash, a "
        "credit card. Start with the one you pay from most. The opening balance is what "
        "it holds today."
    )
    assert one.hint == ""  # the passkey hint moves to the finish card (a later item)
    assert one.tasks == ()
    today = _card("today", "/today", HIDDEN)
    assert [p.number for p in today.pins] == [1, 2, 3, 4, 5]
    assert [p.target for p in today.pins] == [
        "per-day",
        "period-bar",
        "afford",
        "goals",
        "upcoming",
    ]
    assert len(_card("today", "/today", LEVI).pins) == 6


def test_step_one_tasks_with_starter_use_its_name() -> None:
    # v2: the theme and name tasks live in the welcome (#775); step 1 has no tasks of its own
    card = _card("account", "/accounts", GuideStarter(True, "Bułka"))
    assert card.tasks == ()
    assert _labels(card) == ["skip"]  # first step: no back, and it waits for the account


@pytest.mark.parametrize(
    ("key", "path"),
    [
        ("account", "/accounts"),
        ("categories", "/settings?tab=categories"),
        ("pay", "/ledger?view=upcoming"),
        ("budget", "/plan?tab=budget"),
        ("entry", "/ledger"),
        ("transfer", "/ledger"),
        ("anchor", "/ledger?view=upcoming"),  # its choice buttons are #778's step 7 card
        ("planned", "/ledger?view=upcoming"),
        ("bill", "/ledger?view=upcoming"),
        ("ripple", "/plan?tab=budget"),
        ("goal", "/plan?tab=goals"),
    ],
)
def test_wait_for_user_steps_have_no_primary_action(key: str, path: str) -> None:
    card = _card(key, path)
    assert not [a for a in card.actions if a.primary]
    assert _labels(card)[-1] == "skip"


def test_tour_steps_have_a_primary_action() -> None:
    tour = _card("accounts_tour", "/accounts")
    assert tour.variant == "tour"
    assert [a.label for a in tour.actions if a.primary] == ["next"]
    assert len(tour.pins) == 6
    for key, path in (("rules", "/plan/rules"), ("one_month", "/plan?tab=budget")):
        assert [a.label for a in _card(key, path).actions if a.primary] == ["next"]
    assert [a.label for a in _card("today", "/today").actions if a.primary] == ["finish"]


def test_ripple_rings_the_forecast_tab_and_is_on_path_there_too() -> None:
    assert _card("ripple", "/plan?tab=budget").ring == "tab:forecast"
    assert _card("ripple", "/plan?tab=forecast").variant == "tour"
    assert [p.target for p in _card("ripple", "/plan?tab=budget").pins] == [
        "spent",
        "committed",
        "left",
    ]


def test_goal_step_rings_new_goal_with_two_optional_tasks_and_may_be_skipped() -> None:
    card = _card("goal", "/plan?tab=goals")
    assert (card.variant, card.ring) == ("do", "new-goal")
    assert [(t.label, t.hint, t.done) for t in card.tasks] == [
        ("create a goal", "optional", False),
        ("set some money aside", "optional", False),
    ]
    assert _labels(card) == ["back", "skip"]
    assert card.fed_line is None  # the fed line shows on the done card


def test_finish_card_ticks_from_the_facts_and_names_no_starter_when_hidden() -> None:
    facts = guide.GuideFacts(accounts=1, goals=1, goal_name="Emergency fund")
    done = guide.GuideState("in_progress", "today", None, (("account", "done"),))
    card = finish_card(done, facts, LEVI, account="mBank Checking", currency="PLN")
    # v2 has no theme row: the theme and Levi's name are set in the welcome (#775)
    assert [(r.done, r.text, r.url) for r in card.summary] == [
        (True, "mBank Checking", "/accounts"),
        (False, "categories, salary, a budget", "/plan?tab=budget"),
        (False, "a payment, a planned one, a repeating one", "/ledger"),
        (True, "Emergency fund", "/plan?tab=goals"),
    ]
    plain = finish_card(done, facts, HIDDEN, account="", currency="PLN")
    assert plain.summary[0].text == "your first account"
    assert all("Levi" not in r.text for r in plain.summary)
    assert (card.title, card.top_line) == ("You're set up.", "guide · done")


def test_tasks_list_only_with_two_or_more() -> None:
    for key in guide.STEP_KEYS:
        assert len(_card(key, "/x").tasks) != 1


def test_unavailable_step_offers_skip() -> None:
    card = _card("goal", "/plan?tab=goals", steps=(("goal", "unavailable"),))
    assert card.variant == "unavailable"
    assert card.body == "You can't do this one here. Skip it and carry on."
    assert _labels(card) == ["back", "skip"]
    assert card.ring is None


def test_pay_done_offers_anchor_until_it_is_set() -> None:
    # interim: the offer stays on the pay done card until #778 builds the step 7 card
    steps: tuple[tuple[str, guide.StepStatus], ...] = (("pay", "done"),)
    offered = _card("pay", "/ledger?view=upcoming", steps=steps)
    assert _labels(offered) == ["back", "skip", "next"]
    assert [a.label for a in offered.offer] == ["use Salary to start your periods", "not now"]
    set_ = _card(
        "pay",
        "/ledger?view=upcoming",
        facts=guide.GuideFacts(income_anchor_set=True),
        steps=steps,
    )
    assert _labels(set_) == ["back", "skip", "next"]
    assert set_.offer == ()
    assert [a.label for a in set_.actions if a.primary] == ["next"]


def test_chapter_done_card() -> None:
    state = guide.GuideState("paused", "categories", None, (), chapter_end=True)
    card = card_view(state, NO_FACTS, "/accounts", LEVI)
    assert card is not None
    assert card.variant == "chapter_done"
    assert card.title == "where the money is: done."
    assert card.body == "Next up is give it a shape. Carry on when you're ready."
    assert _labels(card) == ["keep going", "pause"]


def test_resumed_note() -> None:
    card = card_view(_state("entry"), NO_FACTS, "/ledger", LEVI, resumed=True)
    assert card is not None
    assert (card.variant, card.note) == ("resumed", "Picked up where you left off.")


@pytest.mark.parametrize("status", ["not_started", "paused", "dismissed", "finished"])
def test_no_card_when_not_running(status: guide.GuideStatus) -> None:
    assert card_view(guide.GuideState(status, "entry"), NO_FACTS, "/ledger", LEVI) is None


def test_a_page_tour_card_has_the_boards_header_and_a_got_it_action() -> None:
    card = page_tour_card("/ledger?view=upcoming", LEVI)
    assert card is not None
    assert card.top_line == "tour \u00b7 ledger \u203a upcoming"
    assert [(a.label, a.kind) for a in card.actions] == [("got it", "link")]


def test_every_page_tour_names_where_it_is() -> None:
    assert set(guide_copy.PAGE_TOUR_WHERE) == set(guide_copy.PAGE_TOURS)


@pytest.mark.parametrize(
    ("step", "path", "ring"),
    [
        ("pay", "/ledger?view=upcoming", "kind-repeats"),
        ("bill", "/ledger?view=upcoming", "kind-repeats"),
        ("entry", "/ledger", "kind-happened"),
        ("planned", "/ledger?view=upcoming", "kind-planned"),
    ],
)
def test_the_dialog_rings_the_kind_tab_to_pick(step: str, path: str, ring: str) -> None:
    assert _card(step, path).dialog_ring == ring
    assert set(guide_copy.DIALOG_RING) == {"pay", "bill", "entry", "planned"}


def test_goal_fed_line_names_set_aside_only_when_money_was_set_aside() -> None:
    steps = (("goal", "done"),)
    none = _card("goal", "/goals", steps=steps)
    assert none.fed_line == "Something to rise for · Levi's fed"
    aside = guide.GuideFacts(goals=1, goal_name="Trip", allocated_minor=10_000)
    card = _card("goal", "/goals", facts=aside, steps=steps)
    assert card.fed_line == "Something to rise for · Set aside · Levi's fed"
    assert _card("goal", "/goals", HIDDEN, facts=aside, steps=steps).fed_line is None
    assert _card("goal", "/goals", HIDDEN, steps=steps).fed_line is None
