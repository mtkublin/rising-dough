"""Income anchor preference service (ADR-0025).

Validates direction + liveness at the service boundary so repositories stay
dumb and downstream callers (budget service, web router) can trust the
preference payload.
"""

from __future__ import annotations

import logging
import sqlite3

from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.preferences import (
    DEFAULT_SHOW_STARTER,
    DEFAULT_STARTER_NAME,
    PREF_INCOME_ANCHOR_CATEGORY_ID,
    PREF_SHOW_STARTER,
    PREF_STARTER_NAME,
    PREF_STARTER_WELCOMED,
    PREF_TOURS_AUTO,
    clean_starter_name,
)
from budget_planner.repositories import (
    categories as categories_repo,
    preferences as preferences_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction

_logger = logging.getLogger(__name__)


class InvalidAnchorCategoryError(ValueError):
    """Raised when the caller tries to pin the anchor to an invalid category."""


def get_income_anchor_category_id(conn: sqlite3.Connection, user_id: int) -> int | None:
    """Return the stored anchor category id, or ``None`` if unset / corrupt."""
    row = preferences_repo.get(conn, user_id, PREF_INCOME_ANCHOR_CATEGORY_ID)
    if row is None:
        return None
    try:
        return int(row.value)
    except ValueError:
        _logger.warning(
            "corrupt income_anchor_category_id value=%r (user_id=%s)",
            row.value,
            user_id,
        )
        return None


def _clear_income_anchor(conn: sqlite3.Connection, user_id: int) -> None:
    preferences_repo.delete(conn, user_id, PREF_INCOME_ANCHOR_CATEGORY_ID)


def set_income_anchor_category_id(
    conn: sqlite3.Connection,
    user_id: int,
    category_id: int | None,
) -> None:
    """Set or clear the income anchor.

    ``category_id = None`` clears the preference (row deleted).
    Rejects categories that do not exist, are soft-deleted, or whose direction
    is not INCOME.
    """
    if category_id is None:
        _clear_income_anchor(conn, user_id)
        return
    category = categories_repo.find_by_id(conn, user_id, category_id)
    if category is None:
        raise InvalidAnchorCategoryError(f"category {category_id} not found or soft-deleted")
    if category.direction is not Direction.INCOME:
        raise InvalidAnchorCategoryError(
            f"category {category_id} direction={category.direction.value}; "
            "income anchor requires direction=income"
        )
    preferences_repo.upsert(conn, user_id, PREF_INCOME_ANCHOR_CATEGORY_ID, str(category_id))


def resolve_income_anchor_category(conn: sqlite3.Connection, user_id: int) -> Category | None:
    """Return the live anchor Category or ``None`` if unset / stale.

    Permissive: a stored id that no longer resolves (soft-deleted or direction
    flipped under its feet) returns ``None`` and the stale row stays — the
    user may rebind later. The web layer never sees an exception from this.
    """
    anchor_id = get_income_anchor_category_id(conn, user_id)
    if anchor_id is None:
        return None
    category = categories_repo.find_by_id(conn, user_id, anchor_id)
    if category is None:
        _logger.debug(
            "income anchor category_id=%s resolves to None (soft-deleted or missing)",
            anchor_id,
        )
        return None
    if category.direction is not Direction.INCOME:
        _logger.debug(
            "income anchor category_id=%s direction=%s (expected income)",
            anchor_id,
            category.direction.value,
        )
        return None
    return category


class WelcomeSaveError(RuntimeError):
    """Raised when the welcome marker could not be stored (the dialog shows the error)."""


class InvalidStarterNameError(ValueError):
    """Raised when the starter name is not 1-24 characters after trimming."""


def get_show_starter(conn: sqlite3.Connection, user_id: int) -> bool:
    """Return whether the starter is shown (default on; S1.9)."""
    row = preferences_repo.get(conn, user_id, PREF_SHOW_STARTER)
    if row is None:
        return DEFAULT_SHOW_STARTER
    return row.value == "true"


def get_tours_auto(conn: sqlite3.Connection, user_id: int) -> bool:
    """Whether a page tour opens by itself on the first visit (default on; #784)."""
    row = preferences_repo.get(conn, user_id, PREF_TOURS_AUTO)
    return row is None or row.value == "true"


def set_tours_auto(conn: sqlite3.Connection, user_id: int, *, on: bool) -> None:
    """Store the `page tours on first visit` switch."""
    preferences_repo.upsert(conn, user_id, PREF_TOURS_AUTO, "true" if on else "false")


def get_starter_name(conn: sqlite3.Connection, user_id: int) -> str:
    """Return the starter's name (default ``Levi``; S1.9)."""
    row = preferences_repo.get(conn, user_id, PREF_STARTER_NAME)
    return row.value if row is not None else DEFAULT_STARTER_NAME


def set_starter_preferences(
    conn: sqlite3.Connection, user_id: int, *, show: bool, name: str
) -> None:
    """Store both starter preferences in one transaction; the name is trimmed and validated."""
    cleaned = clean_starter_name(name)
    if cleaned is None:
        raise InvalidStarterNameError("starter name must be 1-24 characters")
    with db_transaction(conn):
        preferences_repo.upsert(conn, user_id, PREF_SHOW_STARTER, "true" if show else "false")
        preferences_repo.upsert(conn, user_id, PREF_STARTER_NAME, cleaned)


def welcome_pending(conn: sqlite3.Connection, user_id: int) -> bool:
    """Whether the Meet Levi dialog is still due: starter shown, welcome not acknowledged (S1.6)."""
    return (
        get_show_starter(conn, user_id)
        and preferences_repo.get(conn, user_id, PREF_STARTER_WELCOMED) is None
    )


def welcome_marked(conn: sqlite3.Connection, user_id: int) -> bool:
    """Whether the welcome was answered: the ``starter_welcomed`` marker is set (#781)."""
    return preferences_repo.get(conn, user_id, PREF_STARTER_WELCOMED) is not None


def acknowledge_welcome(conn: sqlite3.Connection, user_id: int) -> None:
    """``[ say hi ]``: record that the welcome dialog was seen (``welcomed_at`` is untouched)."""
    try:
        preferences_repo.upsert(conn, user_id, PREF_STARTER_WELCOMED, "true")
    except sqlite3.Error as exc:
        raise WelcomeSaveError("could not save the welcome") from exc


def hide_starter_from_welcome(conn: sqlite3.Connection, user_id: int) -> None:
    """``hide it``: acknowledge the welcome and hide the starter in one transaction (S1.9)."""
    try:
        with db_transaction(conn):
            preferences_repo.upsert(conn, user_id, PREF_STARTER_WELCOMED, "true")
            preferences_repo.upsert(conn, user_id, PREF_SHOW_STARTER, "false")
    except sqlite3.Error as exc:
        raise WelcomeSaveError("could not save the welcome") from exc


__all__ = [
    "InvalidAnchorCategoryError",
    "InvalidStarterNameError",
    "WelcomeSaveError",
    "acknowledge_welcome",
    "get_income_anchor_category_id",
    "get_show_starter",
    "get_starter_name",
    "get_tours_auto",
    "hide_starter_from_welcome",
    "resolve_income_anchor_category",
    "set_income_anchor_category_id",
    "set_starter_preferences",
    "set_tours_auto",
    "welcome_marked",
    "welcome_pending",
]
