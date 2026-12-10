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


LOCATIONS: tuple[FeedbackLocation, ...] = (
    FeedbackLocation("today", "today · whole page", "today", shipped=True),
    FeedbackLocation("today.hero", "today · left to spend", "today", shipped=True),
    FeedbackLocation("today.period", "today · period bar", "today", shipped=True),
    FeedbackLocation("today.afford", "today · can i afford it?", "today", shipped=True),
    FeedbackLocation("today.net_worth", "today · net worth", "today", shipped=True),
    FeedbackLocation("today.upcoming", "today · upcoming", "today", shipped=True),
    FeedbackLocation("today.goals", "today · goals card", "today", shipped=False),
    FeedbackLocation("today.starter", "today · levi", "today", shipped=False),
    FeedbackLocation("ledger.actual", "ledger · actual", "ledger", shipped=True),
    FeedbackLocation("ledger.planned", "ledger · planned", "ledger", shipped=True),
    FeedbackLocation("ledger.recurring", "ledger · recurring", "ledger", shipped=True),
    FeedbackLocation("ledger.filters", "ledger · filters and search", "ledger", shipped=True),
    FeedbackLocation(
        "ledger.recently_deleted", "ledger · recently deleted", "ledger", shipped=True
    ),
    FeedbackLocation("plan.budget", "plan · budget", "plan", shipped=True),
    FeedbackLocation("plan.year", "plan · year", "plan", shipped=True),
    FeedbackLocation("plan.forecast", "plan · forecast", "plan", shipped=True),
    FeedbackLocation("plan.analytics", "plan · analytics", "plan", shipped=True),
    FeedbackLocation("plan.goals", "plan · goals", "plan", shipped=False),
    FeedbackLocation("plan.goal_detail", "plan · goal detail", "plan", shipped=False),
    FeedbackLocation("accounts.list", "accounts · list", "accounts", shipped=True),
    FeedbackLocation("accounts.reconcile", "accounts · reconcile", "accounts", shipped=True),
    FeedbackLocation("settings.categories", "settings · categories", "settings", shipped=True),
    FeedbackLocation(
        "settings.currency_fx", "settings · currency and fx", "settings", shipped=True
    ),
    FeedbackLocation("settings.preferences", "settings · preferences", "settings", shipped=True),
    FeedbackLocation("settings.security", "settings · security", "settings", shipped=True),
    FeedbackLocation("settings.users", "settings · users", "settings", shipped=True),
    FeedbackLocation("settings.feedback", "settings · feedback", "settings", shipped=True),
    FeedbackLocation("dialog.entry", "new or edit entry", "dialogs and menus", shipped=True),
    FeedbackLocation("dialog.recurring_rule", "recurring rule", "dialogs and menus", shipped=True),
    FeedbackLocation(
        "dialog.category_picker", "category picker", "dialogs and menus", shipped=True
    ),
    FeedbackLocation("dialog.account", "new or edit account", "dialogs and menus", shipped=True),
    FeedbackLocation("dialog.goal", "goal dialogs", "dialogs and menus", shipped=False),
    FeedbackLocation("dialog.shortcuts", "keyboard shortcuts", "dialogs and menus", shipped=True),
    FeedbackLocation("menu.row", "row menu", "dialogs and menus", shipped=True),
    FeedbackLocation("app.header", "header and navigation", "everywhere", shipped=True),
    FeedbackLocation("app.auth", "sign-in and invites", "everywhere", shipped=True),
    FeedbackLocation("app.starter_drawer", "levi drawer", "everywhere", shipped=False),
    FeedbackLocation("app.other", "not sure · somewhere else", "everywhere", shipped=True),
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
