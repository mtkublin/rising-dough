"""The optional starter category set (F1.6b, #772).

Settings, categories tab, offers a pre-ticked checklist of one income and five expense categories.
Nothing is created until the user submits it; each ticked row, under the name the user left in
its field, becomes an ordinary user-owned category through the categories service (so the
name rules, the unique-name check and the audit row are the service's). The batch is one
transaction: a bad name creates nothing. The set is offered only while the user has no own
(non-system) category, so a resubmit can never duplicate it.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Final

from budget_planner.domain.categories import Category, NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.errors import ValidationError
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import categories as categories_service

NONE_PICKED_MESSAGE: Final = "Tick at least one category"
ALREADY_HAVE_MESSAGE: Final = (
    "You already have categories of your own, so the starter set is not offered."
)
NAME_FIELD_PREFIX: Final = "name-"


class StarterNotOfferedError(RuntimeError):
    """The user already has an own category: the starter set is not offered (HTTP 409)."""


@dataclass(frozen=True, slots=True)
class StarterCategory:
    """One starter row: a stable key, its default name and direction, ticked by default or not."""

    key: str
    name: str
    direction: Direction
    ticked: bool


STARTER_SET: Final[tuple[StarterCategory, ...]] = (
    StarterCategory("salary", "Salary", Direction.INCOME, True),
    StarterCategory("rent", "Rent", Direction.EXPENSE, True),
    StarterCategory("groceries", "Groceries", Direction.EXPENSE, True),
    StarterCategory("eating-out", "Eating out", Direction.EXPENSE, True),
    StarterCategory("transport", "Transport", Direction.EXPENSE, True),
    StarterCategory("bills", "Bills", Direction.EXPENSE, False),
)


def is_offered(conn: sqlite3.Connection, user_id: int) -> bool:
    """True while the user has no live own (non-system) category."""
    return not any(not c.is_system for c in categories_service.list_all(conn, user_id))


def checklist(
    picks: Sequence[str] | None = None, names: Mapping[str, str] | None = None
) -> tuple[StarterCategory, ...]:
    """The rows to show: the default set, or the user's posted ticks and names (a re-render)."""
    if picks is None:
        return STARTER_SET
    ticked = set(picks)
    given = names or {}
    return tuple(
        replace(row, name=given.get(row.key, row.name), ticked=row.key in ticked)
        for row in STARTER_SET
    )


def create_selected(
    conn: sqlite3.Connection,
    user_id: int,
    picks: Sequence[str],
    names: Mapping[str, str],
) -> list[Category]:
    """Create the picked starter rows as the user's categories, all or none.

    ``picks`` are starter keys (unknown keys are ignored), ``names`` maps a key to the name left
    in its field (the default name when absent). Raises :class:`StarterNotOfferedError` when the
    user already has an own category, and :class:`ValidationError` (nothing written) with the
    field ``picks`` when nothing is ticked or ``name-<key>`` for a bad or duplicate name.
    """
    chosen = [row for row in STARTER_SET if row.key in set(picks)]
    if not is_offered(conn, user_id):
        raise StarterNotOfferedError(ALREADY_HAVE_MESSAGE)
    if not chosen:
        raise ValidationError(fields={"picks": NONE_PICKED_MESSAGE})
    created: list[Category] = []
    with db_transaction(conn):
        for row in chosen:
            name = names.get(row.key, row.name).strip()
            try:
                created.append(
                    categories_service.create(
                        conn, user_id, NewCategory(name=name, direction=row.direction)
                    )
                )
            except ValidationError as exc:
                raise ValidationError(
                    fields={f"{NAME_FIELD_PREFIX}{row.key}": exc.fields.get("name", "Invalid name")}
                ) from exc
    return created
