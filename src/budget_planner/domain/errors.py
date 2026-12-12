"""Domain-level exception types.

Routers raise these from the HTTP boundary; `web.errors` maps them to HTTP
responses. Keeping the hierarchy small on purpose — see T-051 plan.

A fifth catch-all (`Exception`) is handled generically in `web.errors`;
any uncaught error becomes a 500 with a correlation id.
"""

from __future__ import annotations

from budget_planner.domain.accounts import AccountReferences


class ValidationError(Exception):
    """Field-level validation failure. 422 on the wire.

    `fields` maps form field name → user-facing message.

    Exceptions here are plain classes with read-only properties, not frozen
    dataclasses: a frozen dataclass cannot take ``__traceback__`` / ``__context__``
    and raises ``FrozenInstanceError`` once it passes through a context manager
    such as ``db_transaction`` (T-MT65).
    """

    def __init__(self, fields: dict[str, str] | None = None) -> None:
        self._fields = dict(fields) if fields else {}
        super().__init__(self._fields)

    @property
    def fields(self) -> dict[str, str]:
        return self._fields

    def __str__(self) -> str:
        return "; ".join(f"{k}: {v}" for k, v in self._fields.items()) or "validation error"


class NotFoundError(Exception):
    """Entity missing or soft-deleted. 404 on the wire."""

    def __init__(self, entity: str, entity_id: int | str) -> None:
        self._entity = entity
        self._entity_id = entity_id
        super().__init__(entity, entity_id)

    @property
    def entity(self) -> str:
        return self._entity

    @property
    def entity_id(self) -> int | str:
        return self._entity_id

    def __str__(self) -> str:
        return f"{self._entity} {self._entity_id} not found"


class ConflictError(Exception):
    """Conflicting state (unique constraint, protected row, same-currency transit…).

    409 on the wire. A plain exception, not a frozen dataclass: a frozen
    dataclass exception cannot carry ``__traceback__`` and raises
    ``FrozenInstanceError`` once it propagates (T-Q230; see the note on
    :class:`ValidationError`).
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ServiceError(Exception):
    """Generic server-side failure. 500 on the wire. Message is user-safe only."""

    def __init__(self, message: str = "something went wrong") -> None:
        super().__init__(message)
        self._message = message

    @property
    def message(self) -> str:
        return self._message

    def __str__(self) -> str:
        return self._message


class InvariantError(RuntimeError):
    """A state the surrounding code guarantees was found violated. 500 on the wire (T-Q271).

    Replaces ``assert`` in ``src``: it survives ``python -O`` and names what was missing.
    """


def require_present[T](value: T | None, what: str) -> T:
    """Return ``value``, or raise :class:`InvariantError` naming ``what`` when it is ``None``."""
    if value is None:
        raise InvariantError(f"{what} is missing")
    return value


class AccountInUseError(ConflictError):
    """Account delete refused: live rows still reference it (T-UR33). 409 on the wire."""

    def __init__(self, message: str, references: AccountReferences) -> None:
        super().__init__(message)
        self.references = references
