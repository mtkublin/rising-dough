"""Guide copy budgets (#785, wording v5 decision 4): every card state stays short.

Renders each card the view can build (every step in every state, both starter modes, the page
and overlay tours) and fails when a whole card (body, hint, note, task rows; a collapsed
disclosure is not counted) passes 40 words, a point (lead plus text) 25, or a button 3. The
copy modules also name no category, currency, date or starter: those come from the user's data.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Iterator, Mapping
from datetime import date
from types import ModuleType

import pytest

from budget_planner.domain import guide
from budget_planner.web import (
    guide_copy,
    guide_copy_overlay,
    guide_copy_steps,
    guide_copy_tours,
    guide_copy_types,
)
from budget_planner.web.guide_view import (
    CardAction,
    GuideCard,
    GuideStarter,
    card_view,
    finish_card,
    overlay_tour_card,
    page_tour_card,
)

CARD_WORDS = 40
PIN_WORDS = 25
BUTTON_WORDS = 3
WELCOME_WORDS = 100

LEVI = GuideStarter(show=True, name="Levi")
HIDDEN = GuideStarter(show=False, name="Levi")
TODAY = date(2026, 12, 15)
RICH = guide.GuideFacts(
    accounts=2,
    own_categories=4,
    active_recurring_income=1,
    income_anchor_set=True,
    budget_this_period=1,
    actual_entries=1,
    planned_entries=1,
    recurring_expenses=1,
    goals=1,
    salary_category_id=3,
    budget_category_id=4,
    budget_total_minor=100_00,
    goal_name="Fund",
    goal_target_minor=500_00,
    goal_currency="EUR",
    allocated_minor=50_00,
    allocated_account="Main",
    own_income_categories=1,
    own_expense_categories=2,
    transit_entries=1,
    recurring_expense_rules=1,
    anchor_choice="set",
    budget_overrides=1,
    goal_allocations=1,
    same_currency_accounts=2,
)
FACTS = (guide.GuideFacts(), RICH, guide.GuideFacts(accounts=1, same_currency_accounts=1))
PREVIEWS = (
    guide.anchor_preview("Pay", (date(2026, 12, 10), date(2027, 1, 10)), TODAY),
    guide.anchor_preview("Pay", (date(2026, 12, 28), date(2027, 1, 28)), TODAY),
)


_RENDERED_DATE = re.compile(r"\b\d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b")


def _words(*texts: str) -> int:
    """str.split() words; a rendered date counts as one, as a placeholder does in the wording."""
    return sum(len(_RENDERED_DATE.sub("D", t).split()) for t in texts)


def _step_cards() -> Iterator[tuple[str, GuideCard]]:
    """Every state of every step: plain, off path, done, unavailable, chapter end."""
    for key in guide.STEP_KEYS:
        step = next(s for s in guide.STEPS if s.key == key)
        plain = guide.GuideState("in_progress", key)
        states = {
            "plain": plain,
            "off-path": plain,
            "done": guide.GuideState("in_progress", key, None, ((key, "done"),)),
            "unavailable": guide.GuideState("in_progress", key, None, ((key, "unavailable"),)),
        }
        if step.chapter >= 2:  # the first chapter has no chapter before it
            states["chapter-done"] = guide.GuideState("in_progress", key, chapter_end=True)
        for who, starter in (("starter", LEVI), ("plain", HIDDEN)):
            for fi, facts in enumerate(FACTS):
                for preview in (None, *PREVIEWS):
                    pv = "no-preview" if preview is None else f"preview-{preview.starts_on_payday}"
                    for name, state in states.items():
                        card = card_view(
                            state,
                            facts,
                            "/elsewhere" if name == "off-path" else step.route,
                            starter,
                            anchor=preview,
                            currency="EUR",
                            existing="Main" if fi == 1 else "",
                            resumed=name == "plain" and fi == 0,
                        )
                        if card is not None:
                            yield f"{key}/{name}/{who}/facts{fi}/{pv}", card


def _cards() -> Iterator[tuple[str, GuideCard]]:
    """Every card the view can build, with a label for the failure message."""
    yield from _step_cards()
    done = guide.GuideState("in_progress", "today", None, (("account", "done"),))
    for fi, facts in enumerate(FACTS):
        for who, starter in (("starter", LEVI), ("plain", HIDDEN)):
            yield (
                f"finish/{who}/facts{fi}",
                finish_card(done, facts, starter, account="Main", currency="EUR"),
            )
    for tour in guide_copy.PAGE_TOURS:
        for who, starter in (("starter", LEVI), ("plain", HIDDEN)):
            tour_card = page_tour_card(tour, starter)
            if tour_card is not None:
                yield f"tour {tour}/{who}", tour_card
    for overlay in guide_copy_overlay.OVERLAY_TOURS:
        overlay_card = overlay_tour_card(overlay, LEVI)
        if overlay_card is not None:
            yield f"overlay {overlay}", overlay_card


def _buttons(card: GuideCard) -> list[CardAction]:
    return [*card.actions, *card.offer]


def test_every_card_state_is_rendered() -> None:
    cards = dict(_cards())
    variants = {c.variant for c in cards.values()}
    assert variants >= {
        "do",
        "tour",
        "done",
        "already_done",
        "off_path",
        "resumed",
        "chapter_done",
        "unavailable",
        "prerequisite",
        "finish",
    }
    assert len(cards) > 300


def test_a_whole_card_is_at_most_40_words() -> None:
    """Body, hint, note and task rows; the points are separate lines with their own budget."""
    over = []
    for label, card in _cards():
        words = _words(
            card.body, card.hint, card.note, *(f"{t.label} {t.hint}" for t in card.tasks)
        )
        if words > CARD_WORDS:
            over.append((label, words, card.body))
    assert over == []


def test_the_lines_around_a_dialog_are_at_most_40_words() -> None:
    over = []
    for key, text in guide_copy.STEP_COPY.items():
        for name in ("dialog", "cancelled"):
            if _words(getattr(text, name)) > CARD_WORDS:
                over.append((key, name))
    assert _words(guide_copy.SAVE_FAILED, guide_copy.CLOSED_UNSAVED) <= CARD_WORDS
    assert over == []


def test_a_point_is_at_most_25_words() -> None:
    over = []
    for label, card in _cards():
        for pin in card.pins:
            if _words(pin.lead, pin.text) > PIN_WORDS:
                over.append((label, pin.number, _words(pin.lead, pin.text)))
    assert sorted(set(over)) == []


def test_a_button_is_at_most_3_words() -> None:
    over = {
        (a.label, _words(a.label))
        for _, card in _cards()
        for a in _buttons(card)
        if _words(a.label) > BUTTON_WORDS
    }
    assert over == set()
    labels = (
        guide_copy.NOTICE_START,
        guide_copy.NOTICE_NOT_NOW,
        guide_copy.NOTICE_REOFFER_TAKE,
        guide_copy.NOTICE_RESUME,
        guide_copy.NOTICE_STOP,
        guide_copy.STOP_KEEP,
        guide_copy.STOP_CONFIRM,
        guide_copy.WELCOME_START,
        guide_copy.WELCOME_LATER,
        guide_copy_steps.LABEL_ANCHOR,
        guide_copy_steps.LABEL_CALENDAR,
        guide_copy_steps.LABEL_ADD_ACCOUNT,
        guide_copy_steps.LABEL_ADD_PAY,
        guide_copy_steps.LABEL_ADD_RULE,
    )
    assert [label for label in labels if _words(label) > BUTTON_WORDS] == []


def test_the_welcome_body_is_at_most_100_words() -> None:
    assert _words(guide_copy.WELCOME_SUB, guide_copy.WELCOME_LEVI) <= WELCOME_WORDS


def test_a_tour_has_a_purpose_line_of_its_own() -> None:
    for tour_id, tour in guide_copy.PAGE_TOURS.items():
        assert tour.body, tour_id
        assert tour.body != "What's on this page.", tour_id


# --- no literal data in the copy -------------------------------------------------------------

_MODULES: tuple[ModuleType, ...] = (
    guide_copy,
    guide_copy_overlay,
    guide_copy_steps,
    guide_copy_tours,
    guide_copy_types,
)
_CATEGORY_NAMES = (
    "Groceries",
    "Salary",
    "Rent",
    "Eating out",
    "Transport",
    "Utilities",
    "Dining",
    "Shopping",
    "Health",
)
_CURRENCY = re.compile(r"\b(PLN|EUR|USD|GBP|CHF|CZK|SEK|NOK|JPY)\b")
_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
_DATE = re.compile(rf"\b\d{{1,2}} ({_MONTHS})\b|\b20\d\d\b|\b\d{{4}}-\d\d-\d\d\b", re.IGNORECASE)
_STARTER = re.compile(r"\bLevi\b")


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            yield from _strings(getattr(value, field.name))
    elif isinstance(value, Mapping):
        for k, v in value.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(value, tuple | list | frozenset):
        for item in value:
            yield from _strings(item)


def _copy_strings() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for module in _MODULES:
        for name, value in vars(module).items():
            if name.startswith("__") or isinstance(value, ModuleType):
                continue
            found.extend((f"{module.__name__}.{name}", s) for s in _strings(value))
    return found


def test_the_scan_sees_the_copy() -> None:
    names = {n for n, _ in _copy_strings()}
    assert "budget_planner.web.guide_copy.STEP_COPY" in names
    assert "budget_planner.web.guide_copy_tours.PLAN_YEAR_PINS" in names
    assert len(_copy_strings()) > 300


@pytest.mark.parametrize(
    ("what", "pattern"),
    [
        ("a category name", re.compile("|".join(rf"\b{n}\b" for n in _CATEGORY_NAMES))),
        ("a currency code", _CURRENCY),
        ("a date", _DATE),
        ("the starter's name", _STARTER),
    ],
)
def test_the_copy_names_no_data(what: str, pattern: re.Pattern[str]) -> None:
    hits = [(n, s) for n, s in _copy_strings() if pattern.search(s)]
    assert hits == [], what


def test_the_shipped_app_labels_are_quoted_as_they_are() -> None:
    """3.10.0 keeps `recurring · per month` and `Delete this transaction?` (rename: #788)."""
    quoted = " ".join(s for _, s in _copy_strings())
    assert "rules · per month" not in quoted
    assert "Delete this entry?" not in quoted
    assert "allocate" not in quoted.lower()
    assert "fiscal" not in quoted.lower()


def test_the_budget_tour_names_the_period_once_and_each_point_opens_differently() -> None:
    """#779 UI review: points 1 and 2 both opened with the period line."""
    card = page_tour_card("/plan?tab=budget", LEVI)
    assert card is not None
    assert [(p.number, p.lead) for p in card.pins] == [
        (1, "The period."),
        (2, "The bar."),
        (3, "The ⋮ menu."),
        (4, "Scopes."),
    ]
    for label, tour in _cards():
        if label.startswith("tour "):
            leads = [p.lead for p in tour.pins]
            assert len(leads) == len(set(leads)), label
