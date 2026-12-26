"""User preferences entity + DTOs + known keys (ADR-0025)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final


@dataclass(frozen=True, slots=True, kw_only=True)
class UserPreference:
    """Persisted user preference row."""

    id: int
    user_id: int
    key: str
    value: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class NewUserPreference:
    """Insertable fields for a new preference."""

    key: str
    value: str


PREF_INCOME_ANCHOR_CATEGORY_ID: Final[str] = "income_anchor_category_id"
PREF_SHOW_STARTER: Final[str] = "show_starter"
PREF_STARTER_NAME: Final[str] = "starter_name"
PREF_STARTER_WELCOMED: Final[str] = "starter_welcomed"  # welcome dialog acknowledged (S1.6)
PREF_GUIDE_LATER: Final[str] = "guide_later"  # the guide welcome answered `later` (T-UG15)
PREF_TOURS_AUTO: Final[str] = "guide_tours_auto"  # `page tours on first visit` switch (#784)

DEFAULT_SHOW_STARTER: Final[bool] = True
DEFAULT_STARTER_NAME: Final[str] = "Levi"
STARTER_NAME_MAX_LENGTH: Final[int] = 24


def clean_starter_name(raw: str) -> str | None:
    """Return the trimmed starter name, or ``None`` unless it is 1-24 characters (S1.9)."""
    name = raw.strip()
    if not 1 <= len(name) <= STARTER_NAME_MAX_LENGTH:
        return None
    return name


__all__ = [
    "DEFAULT_SHOW_STARTER",
    "DEFAULT_STARTER_NAME",
    "PREF_GUIDE_LATER",
    "PREF_INCOME_ANCHOR_CATEGORY_ID",
    "PREF_SHOW_STARTER",
    "PREF_STARTER_NAME",
    "PREF_STARTER_WELCOMED",
    "PREF_TOURS_AUTO",
    "STARTER_NAME_MAX_LENGTH",
    "NewUserPreference",
    "UserPreference",
    "clean_starter_name",
]
