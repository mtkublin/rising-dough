from __future__ import annotations

import pytest

from budget_planner.domain import limits
from budget_planner.domain.feedback import (
    FEEDBACK_STATUSES,
    LOCATION_KEYS,
    LOCATIONS,
    is_known_location,
    validate_report,
)

GOOD = {"type_": "bug", "title": "Broken save", "location": "today", "details": "It fails to save."}


def test_locations_pinned() -> None:
    assert len(LOCATIONS) == 38
    by_key = {loc.key: loc for loc in LOCATIONS}
    assert len(by_key) == len(LOCATIONS)
    assert by_key["ledger.actual"].label == "ledger · actual"
    assert by_key["ledger.actual"].group == "ledger"
    assert by_key["settings.feedback"].shipped is True
    assert by_key["today.afford"].label == "today · can i afford it?"
    assert by_key["settings.currency_fx"].label == "settings · currency and fx"
    assert by_key["app.other"].group == "everywhere"
    assert sorted(k for k, loc in by_key.items() if not loc.shipped) == [
        "app.starter_drawer",
        "dialog.goal",
        "plan.goal_detail",
        "plan.goals",
        "today.goals",
        "today.starter",
    ]


def test_statuses() -> None:
    assert [(s.glyph, s.label) for s in FEEDBACK_STATUSES] == [
        ("○", "received"),
        ("◇", "planned"),
        ("◐", "in progress"),
        ("●", "done"),
        ("✕", "won't do"),
    ]


def test_limit_values() -> None:
    assert limits.FEEDBACK_SNAPSHOT_MAX_RAW == 2097152
    assert limits.FEEDBACK_MAX_BODY_BYTES == 614400


def test_valid() -> None:
    assert validate_report(**GOOD) == {}
    assert is_known_location("plan.year")
    assert not is_known_location("nope")


@pytest.mark.parametrize(
    ("override", "expected"),
    [
        ({"title": "   "}, {"title": "Add a short title."}),
        ({"title": "ab"}, {"title": "Title needs at least 3 characters."}),
        ({"title": "x" * 121}, {"title": "Title can be at most 120 characters."}),
        ({"title": "x" * 120}, {}),
        ({"details": ""}, {"details": "Tell us what happened."}),
        ({"details": " ", "type_": "feature"}, {"details": "Tell us what would help."}),
        ({"details": "123456789"}, {"details": "A few more words, please."}),
        ({"details": "1234567890"}, {}),
        ({"details": "x" * 4001}, {"details": "Description can be at most 4000 characters."}),
        ({"location": "bogus"}, {"location": "Pick where this happened."}),
        ({"type_": "other"}, {"type": "Pick bug or feature."}),
    ],
)
def test_invalid(override: dict[str, str], expected: dict[str, str]) -> None:
    assert validate_report(**{**GOOD, **override}) == expected


def test_location_keys_match_registry() -> None:
    assert tuple(loc.key for loc in LOCATIONS) == LOCATION_KEYS
    assert len(LOCATION_KEYS) == 38
    assert LOCATION_KEYS[0] == "today"
    assert LOCATION_KEYS[-1] == "app.other"
