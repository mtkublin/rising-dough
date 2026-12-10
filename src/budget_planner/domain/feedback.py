"""Feedback vocabulary and field validation (requirements section 17, ADR-0182). Pure."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from budget_planner.domain import limits

FeedbackType = Literal["bug", "feature"]
FEEDBACK_TYPES: tuple[FeedbackType, ...] = ("bug", "feature")
DEFAULT_FEEDBACK_TYPE: FeedbackType = "bug"

FeedbackStatusKey = Literal["received", "planned", "in_progress", "done", "wont_do"]


@dataclass(frozen=True, slots=True)
class FeedbackStatus:
    """A report status as the reporter sees it."""

    key: FeedbackStatusKey
    glyph: str
    label: str


FEEDBACK_STATUSES: tuple[FeedbackStatus, ...] = (
    FeedbackStatus("received", "○", "received"),
    FeedbackStatus("planned", "◇", "planned"),
    FeedbackStatus("in_progress", "◐", "in progress"),
    FeedbackStatus("done", "●", "done"),
    FeedbackStatus("wont_do", "✕", "won't do"),
)


@dataclass(frozen=True, slots=True)
class FeedbackLocation:
    """A place in the app a report can point at; ``shipped`` ones are shown in the picker."""

    key: str
    label: str
    group: str
    shipped: bool


def _loc(key: str, group: str, *, shipped: bool = True) -> FeedbackLocation:
    return FeedbackLocation(key, key.replace(".", " · "), group, shipped)


LOCATIONS: tuple[FeedbackLocation, ...] = (
    _loc("today", "today"),
    _loc("ledger.actual", "ledger"),
    _loc("ledger.upcoming", "ledger"),
    _loc("ledger.recurring", "ledger"),
    _loc("plan.budget", "plan"),
    _loc("plan.year", "plan"),
    _loc("plan.forecast", "plan"),
    _loc("plan.analytics", "plan"),
    _loc("accounts", "accounts"),
    _loc("settings.categories", "settings"),
    _loc("settings.fx", "settings"),
    _loc("settings.prefs", "settings"),
    _loc("settings.feedback", "settings"),
)

LOCATION_KEYS: frozenset[str] = frozenset(loc.key for loc in LOCATIONS)


def is_known_location(key: str) -> bool:
    """True when ``key`` is a registered location key."""
    return key in LOCATION_KEYS


def validate_report(*, type_: str, title: str, location: str, details: str) -> Mapping[str, str]:
    """Return ``{field: message}`` for each invalid field; ``{}`` when the input is valid."""
    errors: dict[str, str] = {}
    if type_ not in FEEDBACK_TYPES:
        errors["type"] = "Pick bug or feature."
    clean_title = title.strip()
    if not clean_title:
        errors["title"] = "Add a short title."
    elif len(clean_title) < limits.FEEDBACK_TITLE_MIN:
        errors["title"] = f"Title needs at least {limits.FEEDBACK_TITLE_MIN} characters."
    elif len(clean_title) > limits.FEEDBACK_TITLE_MAX:
        errors["title"] = f"Title can be at most {limits.FEEDBACK_TITLE_MAX} characters."
    if not is_known_location(location):
        errors["location"] = "Pick where this happened."
    clean_details = details.strip()
    if not clean_details:
        errors["details"] = (
            "Tell us what would help." if type_ == "feature" else "Tell us what happened."
        )
    elif len(clean_details) < limits.FEEDBACK_DETAILS_MIN:
        errors["details"] = "A few more words, please."
    elif len(clean_details) > limits.FEEDBACK_DETAILS_MAX:
        errors["details"] = f"Description can be at most {limits.FEEDBACK_DETAILS_MAX} characters."
    return errors
