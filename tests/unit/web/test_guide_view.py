"""Guide card view model (#335): exact copy, off-path, already-done, fed line, actions."""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from budget_planner.domain import guide, periods
from budget_planner.web import guide_copy
from budget_planner.web.guide_card import WindowRow
from budget_planner.web.guide_view import (
    PIN_NEEDS,
    CardAction,
    CardDisclosure,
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


def test_off_path_has_no_ring_and_continues_on_the_steps_page() -> None:
    card = _card("budget", "/accounts")
    assert card.variant == "off_path"
    assert card.ring is None
    back = card.actions[0]
    assert (back.label, back.kind, back.target) == ("continue: Budget", "link", "/plan?tab=budget")


def test_on_path_ring_is_the_step_target() -> None:
    card = _card("entry", "/ledger")
    assert (card.variant, card.ring) == ("do", "new-entry")


def test_already_done_account_names_the_existing_one() -> None:
    state = _state("account")
    facts = guide.GuideFacts(accounts=1)
    card = card_view(state, facts, "/accounts", LEVI, existing="mBank Checking")
    assert card is not None
    assert card.variant == "already_done"
    assert card.body == "You already have mBank Checking. Add another, or go on."
    assert "next" in _labels(card)
    assert next(a for a in card.actions if a.label == "next").primary


def test_already_done_card_says_now_on_only_on_the_steps_page() -> None:
    state = _state("account")
    facts = guide.GuideFacts(accounts=1)
    here = card_view(state, facts, "/accounts", LEVI, existing="mBank Checking")
    assert here is not None and (here.variant, here.where) == ("already_done", "now on Accounts")
    state = _state("categories")
    facts = guide.GuideFacts(own_income_categories=1, own_expense_categories=1)
    arrived = card_view(state, facts, "/settings?tab=categories", LEVI)
    assert arrived is not None and (arrived.variant, arrived.where) == (
        "already_done",
        "now on Categories",
    )
    away = card_view(state, facts, "/ledger", LEVI)
    assert away is not None and away.where == ""


def test_fed_line_with_default_name() -> None:
    card = _card("entry", "/ledger", steps=(("entry", "done"),))
    assert card.variant == "done"
    assert card.fed_line == "First entry · Levi is fed"


def test_fed_line_uses_renamed_starter() -> None:
    card = _card("entry", "/ledger", GuideStarter(True, "Bułka"), steps=(("entry", "done"),))
    assert card.fed_line == "First entry · Bułka is fed"


def test_hidden_starter_has_no_fed_line_and_no_dough_word() -> None:
    for key in guide.STEP_KEYS:
        card = _card(key, "/nowhere", HIDDEN, steps=((key, "done"),))
        assert card.fed_line is None
        text = " ".join(
            [card.title, card.body, card.hint, card.note]
            + [f"{w.lead} {w.text}" for w in card.window]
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
        "An account is where money sits: a bank account, savings, cash or a credit card. "
        "Press new account and start with the one you pay from most."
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
        ("planned", "/ledger?view=upcoming"),
        ("bill", "/ledger?view=upcoming"),
        ("ripple", "/plan?tab=forecast"),
        ("goal", "/plan?tab=goals"),
    ],
)
def test_wait_for_user_steps_have_no_primary_action(key: str, path: str) -> None:
    card = _card(key, path, facts=guide.GuideFacts(own_income_categories=1))
    assert not [a for a in card.actions if a.primary]
    assert _labels(card)[-1] == "skip"


def test_tour_steps_have_a_primary_action() -> None:
    tour = _card("accounts_tour", "/accounts")
    assert tour.variant == "tour"
    assert [a.label for a in tour.actions if a.primary] == ["next: Categories"]
    assert [p.target for p in tour.pins] == ["balance", "reconcile", "menu", "net-worth"]
    held = _card(
        "accounts_tour",
        "/accounts",
        facts=guide.GuideFacts(goal_allocations=1, over_allocated_accounts=1),
    )
    assert [(p.target, p.slot) for p in held.pins] == [
        ("balance", 1),
        ("set-aside", 2),
        ("over", 3),
        ("reconcile", 4),
        ("menu", 5),
        ("net-worth", 6),
    ]
    rules = _card("rules", "/plan/rules", facts=guide.GuideFacts(active_recurring_income=1))
    assert [a.label for a in rules.actions if a.primary] == ["next: Budget"]
    assert [a.label for a in _card("one_month", "/plan?tab=budget").actions if a.primary] == [
        "next: Forecast"  # the ripple moved to the forecast tab (#805)
    ]
    assert [a.label for a in _card("today", "/today").actions if a.primary] == ["finish"]


def test_ripple_rings_the_forecast_tab_and_is_on_path_there_too() -> None:
    assert _card("ripple", "/plan?tab=budget").ring == "tab:forecast"
    assert _card("ripple", "/plan?tab=forecast").variant == "tour"
    budgeted = guide.GuideFacts(budget_this_period=1)
    assert [p.target for p in _card("ripple", "/plan?tab=budget", facts=budgeted).pins] == [
        "spent",
        "committed",
        "left",
    ]


def test_goal_step_rings_new_goal_with_two_optional_tasks_and_may_be_skipped() -> None:
    card = _card("goal", "/plan?tab=goals")
    assert (card.variant, card.ring) == ("do", "new-goal")
    assert [(t.label, t.hint, t.done) for t in card.tasks] == [
        ("create a goal", "", False),
        ("set money aside", "optional", False),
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
        (False, "categories", "/settings?tab=categories"),
        (False, "an entry, a transfer, your pay, a bill", "/ledger"),
        (False, "a planned item", "/ledger?view=upcoming"),
        (False, "a budget", "/plan?tab=budget"),
        (True, "Emergency fund", "/plan?tab=goals"),
    ]
    assert card.hint == ""  # a passkey exists by default: no hint
    bare = finish_card(done, facts, LEVI, account="x", currency="PLN", has_passkey=False)
    assert bare.hint == guide_copy.STEP1_PASSKEY_HINT
    plain = finish_card(done, facts, HIDDEN, account="", currency="PLN")
    assert plain.summary[0].text == "your first account"
    assert all("Levi" not in r.text for r in plain.summary)
    assert (card.title, card.top_line) == ("You're set up.", "guide · done")


def test_tasks_list_only_with_two_or_more() -> None:
    for key in guide.STEP_KEYS:  # step 12's one optional task is a single row (v5)
        assert len(_card(key, "/x").tasks) != 1 or key == "one_month"


def test_unavailable_step_offers_skip() -> None:
    card = _card("goal", "/plan?tab=goals", steps=(("goal", "unavailable"),))
    assert card.variant == "unavailable"
    assert card.body == "This step can't be done here. Skip it and go on."
    assert _labels(card) == ["back", "skip"]
    assert card.ring is None


def test_pay_done_card_no_longer_carries_the_anchor_offer() -> None:
    steps: tuple[tuple[str, guide.StepStatus], ...] = (("pay", "done"),)
    card = _card("pay", "/ledger?view=upcoming", steps=steps)
    assert card.body == "Your pay repeats. Its next date is in Upcoming."
    assert card.offer == ()
    assert _labels(card) == ["back", "skip", "next"]  # step 7 is on the same page


def test_chapter_done_card() -> None:
    state = guide.GuideState("paused", "categories", None, (), chapter_end=True)
    card = card_view(state, NO_FACTS, "/accounts", LEVI)
    assert card is not None
    assert card.variant == "chapter_done"
    assert card.title == "where the money is: done."
    assert card.body == "Next: give it a shape."
    assert _labels(card) == ["continue: Categories", "pause"]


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
    assert set(guide_copy.DIALOG_RING) == {"pay", "bill", "entry", "planned", "transfer"}


def test_goal_fed_line_names_set_aside_only_when_money_was_set_aside() -> None:
    steps = (("goal", "done"),)
    none = _card("goal", "/goals", steps=steps)
    assert none.fed_line == "Something to rise for · Levi is fed"
    aside = guide.GuideFacts(goals=1, goal_name="Trip", allocated_minor=10_000, goal_allocations=1)
    card = _card("goal", "/goals", facts=aside, steps=steps)
    assert card.fed_line == "Something to rise for · Set aside · Levi is fed"
    assert _card("goal", "/goals", HIDDEN, facts=aside, steps=steps).fed_line is None
    assert _card("goal", "/goals", HIDDEN, steps=steps).fed_line is None


# --- #778: the v2 step cards (transfer, anchor, rules, one month, ripple, goal) ---

UPCOMING = "/ledger?view=upcoming"
TWO_PLN = guide.GuideFacts(accounts=2, same_currency_accounts=2)
TODAY = date(2026, 12, 18)  # the spec's sample day: Salary on the 28th


def _done(key: str) -> tuple[tuple[str, guide.StepStatus], ...]:
    return ((key, "done"),)


def test_transfer_rings_happened_in_the_dialog() -> None:
    card = _card("transfer", "/ledger", facts=TWO_PLN)
    assert (card.variant, card.ring, card.dialog_ring) == (
        "do",
        "new-entry",
        "kind-happened category-field",
    )
    assert card.dialog_line == (
        "With Transit picked, choose the destination account. Both accounts must use the same "
        "currency."
    )
    assert card.cancelled_line == "Closed without saving. Press new entry when you're ready."
    assert _labels(card) == ["back", "skip"]


@pytest.mark.parametrize(
    ("facts", "body"),
    [
        (
            guide.GuideFacts(accounts=1, same_currency_accounts=1),
            "Moving money needs two accounts in the same currency. You have one account.",
        ),
        (
            guide.GuideFacts(accounts=2, same_currency_accounts=1),
            "Moving money needs two accounts in the same currency. Your accounts use different "
            "currencies.",
        ),
        (NO_FACTS, "Moving money needs two accounts in the same currency."),
    ],
)
def test_transfer_is_unavailable_below_two_same_currency_accounts(
    facts: guide.GuideFacts, body: str
) -> None:
    card = _card("transfer", "/ledger", facts=facts)
    assert (card.variant, card.body, card.ring) == ("unavailable", body, None)
    assert card.actions == (
        CardAction("add an account", "link", "/accounts", True, dialog="/accounts/new"),
        CardAction("back", "post", "/guide/back"),
        CardAction("skip", "post", "/guide/skip"),
    )


def test_transfer_done_pin_needs_the_transfer() -> None:
    without = _card("transfer", "/ledger", facts=TWO_PLN, steps=_done("transfer"))
    assert without.pins == ()
    made = dataclasses.replace(TWO_PLN, transit_entries=1, actual_entries=1)
    card = _card("transfer", "/ledger", facts=made, steps=_done("transfer"))
    assert card.body == "Your transfer is in. Both balances changed; your budget didn't."
    assert [(p.number, p.target, p.lead, p.text) for p in card.pins] == [
        (
            1,
            "transfer",
            "Your transfer.",
            "One row, between your two accounts. It never counts as income or spending.",
        )
    ]
    assert [a.label for a in card.actions if a.primary] == ["next: Upcoming"]


def _preview(*paydays: date, category: str = "Salary") -> guide.AnchorPreview:
    return guide.anchor_preview(category, paydays, TODAY)


def test_anchor_preview_without_a_payday_on_or_before_today_starts_on_the_1st() -> None:
    preview = _preview(date(2026, 12, 28), date(2027, 1, 28))
    # the window the period service gives once the anchor is set: preview equals result
    assert preview.payday == periods.period_from_boundaries(
        (date(2026, 12, 28), date(2027, 1, 28)), TODAY
    )
    assert preview.payday == periods.PeriodWindow(date(2026, 12, 1), date(2026, 12, 28))
    assert (preview.starts_on_payday, preview.next_payday) == (False, date(2026, 12, 28))
    assert preview.calendar == periods.PeriodWindow(date(2026, 12, 1), date(2027, 1, 1))
    assert preview.days_left == 10
    assert preview.next_window == periods.PeriodWindow(date(2026, 12, 28), date(2027, 1, 28))


def test_anchor_preview_from_a_landed_payday() -> None:
    preview = _preview(date(2026, 12, 10), date(2027, 1, 10))
    assert preview.payday == periods.PeriodWindow(date(2026, 12, 10), date(2027, 1, 10))
    assert (preview.starts_on_payday, preview.days_left) == (True, 23)
    assert preview.next_window == periods.PeriodWindow(date(2027, 1, 10), date(2027, 2, 10))


def test_anchor_card_names_both_windows_and_offers_the_two_choices() -> None:
    facts = guide.GuideFacts(active_recurring_income=1, salary_category_id=7)
    state = _state("anchor")
    card = card_view(state, facts, UPCOMING, LEVI, anchor=_preview(date(2026, 12, 28)))
    assert card is not None
    assert (card.variant, card.title) == ("do", "When your period starts")
    assert card.body == (
        "A period is how long a budget lasts. Payday is a date of Salary income. Start periods "
        "on payday, and this one would run from the 1st until your first payday: "
        "1 dec \u2013 27 dec."
    )
    assert card.window == (
        WindowRow("On payday:", "1 dec \u2013 27 dec, then 28 dec \u2013 27 jan"),
        WindowRow("Calendar months:", "1 dec \u2013 31 dec", muted=True),
    )
    assert card.offer == (
        CardAction("keep calendar months", "post", "/guide/anchor-skip"),
        CardAction("start on payday", "post", "/guide/anchor", True, (("category_id", "7"),)),
    )
    assert _labels(card) == ["back", "skip"]
    assert card.disclosure == CardDisclosure(
        "how it works",
        "The income anchor is the income category whose paydays start your periods. A period "
        "starts on your latest Salary payday on or before today, received or still scheduled, "
        "and ends the day before the next one. Before your first payday, it starts on the 1st "
        "of the month. With no later payday scheduled, it runs one month. A period takes the "
        "name of the month that holds most of its days.",
    )


def test_anchor_card_on_a_payday_window() -> None:
    facts = guide.GuideFacts(active_recurring_income=1, salary_category_id=7)
    preview = _preview(date(2026, 12, 10), date(2027, 1, 10))
    card = card_view(_state("anchor"), facts, UPCOMING, LEVI, anchor=preview)
    assert card is not None
    assert card.body == (
        "A period is how long a budget lasts. Payday is a date of Salary income. Start periods "
        "on payday, and this one would run 10 dec \u2013 9 jan."
    )


def test_anchor_card_without_the_preview_keeps_the_choices() -> None:
    facts = guide.GuideFacts(active_recurring_income=1, salary_category_id=7)
    card = _card("anchor", UPCOMING, facts=facts)
    assert (card.variant, card.window) == ("do", ())
    assert card.body == (
        "A period is how long a budget lasts. Payday is a date of your pay's income category. "
        "Start your periods on payday, or keep calendar months."
    )
    assert [a.label for a in card.offer] == ["keep calendar months", "start on payday"]
    assert card.disclosure is not None
    assert "on your latest income payday on or before today" in card.disclosure.text


def test_anchor_without_a_pay_rule_is_the_prerequisite_card() -> None:
    card = _card("anchor", UPCOMING)
    assert (card.variant, card.disclosure, card.offer) == ("prerequisite", None, ())
    assert card.body == (
        "This step needs an income with a date. Add your pay now and the guide brings you back "
        "here."
    )
    assert card.actions[0] == CardAction(
        "add your pay", "link", "/add?when=repeats", True, dialog="/add?when=repeats"
    )
    assert _labels(card) == ["add your pay", "back", "skip"]


def test_anchor_done_on_payday_names_the_real_window_and_the_pin() -> None:
    facts = guide.GuideFacts(anchor_choice="set", income_anchor_set=True)
    preview = _preview(date(2026, 12, 10), date(2027, 1, 10))
    state = _state("anchor", steps=_done("anchor"))
    card = card_view(state, facts, UPCOMING, LEVI, anchor=preview)
    assert card is not None
    assert card.body == (
        "Your periods now start on payday. This one is December: 10 dec \u2013 9 jan, 23 days "
        "left. Change it in Settings \u203a Categories, under income anchor."
    )
    assert [(p.number, p.lead, p.text) for p in card.pins] == [
        (
            1,
            "This period.",
            "Upcoming shows December, 10 dec \u2013 9 jan. Step through periods with the arrows.",
        )
    ]
    assert [a.label for a in card.actions if a.primary] == ["next"]  # step 8 is on Upcoming


def test_anchor_done_before_the_first_payday() -> None:
    facts = guide.GuideFacts(anchor_choice="set")
    state = _state("anchor", steps=_done("anchor"))
    card = card_view(state, facts, UPCOMING, LEVI, anchor=_preview(date(2026, 12, 28)))
    assert card is not None
    assert card.body == (
        "From now on, each period runs payday to payday. Until your first payday on 28 dec, "
        "this one runs 1 dec \u2013 27 dec. Change it in Settings \u203a Categories, under "
        "income anchor."
    )


def test_anchor_done_with_calendar_months() -> None:
    facts = guide.GuideFacts(anchor_choice="calendar")
    state = _state("anchor", steps=_done("anchor"))
    card = card_view(state, facts, UPCOMING, LEVI, anchor=_preview(date(2026, 12, 28)))
    assert card is not None
    assert card.body == (
        "Your periods run by calendar month: 1 dec \u2013 31 dec. To start them on payday "
        "later, go to Settings \u203a Categories, under income anchor."
    )
    assert [p.text for p in card.pins] == [
        "Upcoming shows December, 1 dec \u2013 31 dec. Step through periods with the arrows."
    ]


def test_anchor_chosen_but_not_stored_done_shows_the_done_text() -> None:
    # start on payday sets the anchor and stays on step 7: the card reads done from the data
    facts = guide.GuideFacts(anchor_choice="set", income_anchor_set=True)
    preview = _preview(date(2026, 12, 10), date(2027, 1, 10))
    card = card_view(_state("anchor"), facts, UPCOMING, LEVI, anchor=preview)
    assert card is not None
    assert (card.variant, card.body) == (
        "done",
        "Your periods now start on payday. This one is December: 10 dec \u2013 9 jan, 23 days "
        "left. Change it in Settings \u203a Categories, under income anchor.",
    )
    assert [a.label for a in card.actions if a.primary] == ["next"]


@pytest.mark.parametrize(
    ("choice", "body"),
    [
        (
            "set",
            "Your periods now start on payday. Change it in Settings \u203a Categories, under "
            "income anchor.",
        ),
        (
            "calendar",
            "Your periods run by calendar month. To start them on payday later, go to "
            "Settings \u203a Categories, under income anchor.",
        ),
    ],
)
def test_anchor_done_from_the_stored_choice_without_the_preview(
    choice: guide.AnchorChoice, body: str
) -> None:
    facts = guide.GuideFacts(anchor_choice=choice, income_anchor_set=choice == "set")
    for state in (_state("anchor"), _state("anchor", steps=_done("anchor"))):
        card = card_view(state, facts, UPCOMING, LEVI)
        assert card is not None
        assert (card.variant, card.body, card.pins) == ("done", body, ())


def test_rules_pins_follow_their_facts() -> None:
    pay_only = _card("rules", "/plan/rules", facts=guide.GuideFacts(active_recurring_income=1))
    assert [(p.number, p.target) for p in pay_only.pins] == [(1, "per-month"), (2, "next")]
    both = guide.GuideFacts(active_recurring_income=1, recurring_expense_rules=1)
    card = _card("rules", "/plan/rules", facts=both)
    assert [(p.number, p.target, p.lead) for p in card.pins] == [
        (1, "per-month", "Per month."),
        (2, "next", "Next."),
        (3, "formula", "\u0192 formula."),
        (4, "menu", "The \u22ee menu."),
    ]
    # each line lights its own page slot (rules-hero 1, rules-row next 2, toggle 3, menu 4)
    assert [(p.number, p.slot) for p in card.pins] == [(1, 1), (2, 2), (3, 3), (4, 4)]
    assert card.body == "Everything that repeats lives here, including your pay and your bill."


def test_rules_without_a_rule_is_the_prerequisite_card() -> None:
    card = _card("rules", "/plan/rules")
    assert (card.variant, card.body, card.pins) == (
        "prerequisite",
        "Nothing repeats yet. Add your pay or a bill first.",
        (),
    )
    assert _labels(card) == ["add a rule", "back", "skip"]


def test_one_month_shows_its_single_optional_task() -> None:
    card = _card("one_month", "/plan?tab=budget")
    assert [(t.label, t.hint, t.done) for t in card.tasks] == [
        ("change one month", "optional", False)
    ]
    changed = guide.GuideFacts(budget_overrides=1)
    done = _card("one_month", "/plan?tab=budget", facts=changed, steps=_done("one_month"))
    assert [(t.label, t.hint, t.done) for t in done.tasks] == [
        ("change one month", "optional", True)
    ]


def test_one_month_done_with_and_without_an_override() -> None:
    plain = _card("one_month", "/plan?tab=budget", steps=_done("one_month"))
    assert plain.body == (
        "Your budget repeats every period. Change a single period any time from the \u22ee menu."
    )
    changed = guide.GuideFacts(budget_overrides=1)
    card = _card("one_month", "/plan?tab=budget", facts=changed, steps=_done("one_month"))
    assert card.body == (
        "Your change is in. Plan \u203a Year marks this month only with \u2022 and every month "
        "of that name with \u21bb."
    )
    assert [a.label for a in card.actions if a.primary] == [
        "next: Forecast"
    ]  # ripple: Forecast tab


def test_ripple_copy_pins_and_forward_to_goals() -> None:
    tour = _card("ripple", "/plan?tab=budget")
    assert (tour.title, tour.body, tour.pins) == (
        "The ripple",
        "Here's what your entries did to this period. Then open the forecast tab to see where "
        "your balance is heading.",
        _card("ripple", "/plan?tab=budget").pins,
    )
    assert [p.lead for p in tour.pins] == ["Spent.", "Committed.", "Left."]  # the hero draws them
    done = _card("ripple", "/plan?tab=forecast", steps=_done("ripple"))
    assert done.body == (
        "That's the ripple. On Budget, Spent, Committed and Left show what your entries did to "
        "this period. Next: a goal, if you're saving for one."
    )
    assert [(p.lead, p.text) for p in done.pins] == [
        (
            "The projection",
            "assumes your bills and planned items happen, and every budget is spent in full.",
        ),
        (
            "Each tooth",
            "runs from one pay to the next: spending pulls the line down, income lifts it.",
        ),
    ]
    assert [a.label for a in done.actions if a.primary] == ["next: Goals"]


def test_goal_done_names_money_set_aside_only_with_an_allocation() -> None:
    goal = guide.GuideFacts(goals=1, goal_name="Trip", allocated_minor=0)
    card = card_view(
        _state("goal", steps=_done("goal")), goal, "/plan?tab=goals", LEVI, currency="PLN"
    )
    assert card is not None
    assert card.body == (
        "Trip is set. To set money aside, open its \u22ee menu and pick set aside. The money "
        "stays in the account. Can I afford it? on Today warns before you spend it."
    )
    assert [(p.number, p.lead) for p in card.pins] == [(1, "Trip.")]
    assert [(t.label, t.hint, t.done) for t in card.tasks] == [
        ("create a goal", "Trip", True),
        ("set money aside", "optional", False),
    ]
    # a released allocation leaves money net 0: no pair holds money, so nothing is named (#760)
    released = dataclasses.replace(goal, allocated_minor=50_000, goal_allocations=0)
    card = card_view(
        _state("goal", steps=_done("goal")), released, "/plan?tab=goals", LEVI, currency="PLN"
    )
    assert card is not None
    assert card.body.startswith("Trip is set.")
    assert card.fed_line == "Something to rise for · Levi is fed"
    aside = dataclasses.replace(
        goal, allocated_minor=50_000, goal_allocations=1, allocated_account="Everyday"
    )
    card = card_view(
        _state("goal", steps=_done("goal")), aside, "/plan?tab=goals", LEVI, currency="PLN"
    )
    assert card is not None
    assert card.body == (
        "500.00 in Everyday is set aside for Trip. Accounts shows it as set aside; the rest "
        "is free."
    )
    assert [(p.number, p.lead, p.text) for p in card.pins] == [
        (1, "Trip.", "How far you are. Open it for history and pace."),
        (2, "Set aside.", "500.00 so far. Release frees it again."),
    ]
    assert [a.label for a in card.actions if a.primary] == ["next: Today"]


@pytest.mark.parametrize(
    ("needs", "false", "true"),
    [
        ("transfer", NO_FACTS, guide.GuideFacts(transit_entries=1)),
        ("anchor_choice", NO_FACTS, guide.GuideFacts(anchor_choice="calendar")),
        ("rule", NO_FACTS, guide.GuideFacts(recurring_expense_rules=1)),
        ("pay_rule", NO_FACTS, guide.GuideFacts(active_recurring_income=1)),
        ("bill_rule", NO_FACTS, guide.GuideFacts(recurring_expense_rules=1)),
        (
            "two_rules",
            guide.GuideFacts(active_recurring_income=1),
            guide.GuideFacts(active_recurring_income=1, recurring_expense_rules=1),
        ),
        ("goal", NO_FACTS, guide.GuideFacts(goals=1)),
        ("set_aside", guide.GuideFacts(allocated_minor=100), guide.GuideFacts(goal_allocations=1)),
        ("over_held", NO_FACTS, guide.GuideFacts(over_allocated_accounts=1)),
    ],
)
def test_each_needs_fact(needs: str, false: guide.GuideFacts, true: guide.GuideFacts) -> None:
    assert (PIN_NEEDS[needs](false), PIN_NEEDS[needs](true)) == (False, True)


def test_the_page_fact_always_holds() -> None:
    assert PIN_NEEDS["page"](NO_FACTS) is True


def test_every_pin_of_the_v2_cards_declares_a_known_needs_fact() -> None:
    for key in ("transfer", "anchor", "rules", "ripple", "goal"):
        text = guide_copy.STEP_COPY[key]
        for pin in (*text.pins, *text.done_pins):
            assert pin.needs in PIN_NEEDS, (key, pin.target)


# --- #778 round 3: a line lights its page slot; the label number is presentation only ---


def test_rules_with_only_a_bill_keeps_the_menu_on_its_slot() -> None:
    card = _card("rules", "/plan/rules", facts=guide.GuideFacts(recurring_expense_rules=1))
    assert [(p.number, p.lead, p.slot) for p in card.pins] == [
        (1, "Per month.", 1),
        (2, "The \u22ee menu.", 4),  # the pay point dropped: the label renumbers, the slot stays
    ]


def test_transfer_point_lights_the_transfer_row_slot() -> None:
    made = dataclasses.replace(TWO_PLN, transit_entries=1, actual_entries=1)
    card = _card("transfer", "/ledger", facts=made, steps=_done("transfer"))
    assert [(p.number, p.slot) for p in card.pins] == [(1, 4)]  # not the actual tab (slot 1)


def test_goal_points_light_the_goal_name_and_the_amount() -> None:
    aside = guide.GuideFacts(
        goals=1,
        goal_name="Trip",
        goal_target_minor=200_000,
        goal_currency="PLN",
        allocated_minor=50_000,
        goal_allocations=1,
        allocated_account="Everyday",
    )
    card = card_view(
        _state("goal", steps=_done("goal")), aside, "/plan?tab=goals", LEVI, currency="PLN"
    )
    assert card is not None
    assert [(p.number, p.lead, p.text, p.slot) for p in card.pins] == [
        (1, "Trip.", "How far you are toward 2,000.00 PLN. Open it for history and pace.", 2),
        (2, "Set aside.", "500.00 so far. Release frees it again.", 6),
    ]


def test_optional_steps_say_so_on_the_top_line() -> None:
    assert _card("transfer", "/ledger", facts=TWO_PLN).top_line == (
        "5 of 15 \u00b7 log what happened \u00b7 optional"
    )
    assert _card("goal", "/plan?tab=goals").top_line == (
        "14 of 15 \u00b7 goals and your day \u00b7 optional"
    )
    assert _card("goal", "/plan?tab=goals").pill_label == "guide \u00b7 14 of 15"
    assert _card("pay", "/ledger?view=upcoming").top_line == "6 of 15 \u00b7 what's coming"
