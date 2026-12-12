"""Domain error string forms (the messages the web layer shows)."""

from __future__ import annotations

import sqlite3

import pytest

from budget_planner.domain.errors import ConflictError, NotFoundError, ServiceError, ValidationError
from budget_planner.repositories._shared import transaction as db_transaction


def test_validation_error_joins_fields() -> None:
    assert str(ValidationError(fields={"a": "x", "b": "y"})) == "a: x; b: y"


def test_validation_error_without_fields_has_default_text() -> None:
    assert str(ValidationError()) == "validation error"


def test_not_found_error_names_entity_and_id() -> None:
    assert str(NotFoundError(entity="account", entity_id=7)) == "account 7 not found"


def test_conflict_error_str_is_message() -> None:
    err = ConflictError("duplicate name")
    assert str(err) == "duplicate name"
    assert err.message == "duplicate name"


def test_service_error_default_and_custom_message() -> None:
    assert str(ServiceError()) == "something went wrong"
    assert str(ServiceError("boom")) == "boom"


def test_validation_error_survives_db_transaction(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValidationError) as caught, db_transaction(conn):
        raise ValidationError(fields={"amount": "too big"})
    assert caught.value.fields == {"amount": "too big"}
    assert str(caught.value) == "amount: too big"


def test_not_found_error_survives_db_transaction(conn: sqlite3.Connection) -> None:
    with pytest.raises(NotFoundError) as caught, db_transaction(conn):
        raise NotFoundError("goal", 5)
    assert (caught.value.entity, caught.value.entity_id) == ("goal", 5)
    assert str(caught.value) == "goal 5 not found"


def test_error_data_fields_stay_read_only() -> None:
    err = NotFoundError("goal", 5)
    name = "entity"
    with pytest.raises(AttributeError):
        setattr(err, name, "other")
    assert err.entity == "goal"
