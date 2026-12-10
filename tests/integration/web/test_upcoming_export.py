"""T-LU14 (F1.4, F3.12h): ``GET /upcoming/export`` for the Upcoming range and filters."""

from __future__ import annotations

import csv
import io
import sqlite3
from collections.abc import Iterator
from datetime import date, timedelta

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from tests.auth_support import seed_login_user

pytestmark = pytest.mark.integration

USER_ID = 1
OTHER_ID = 2
HEADER = [
    "id",
    "date",
    "type",
    "state",
    "amount_minor",
    "currency",
    "description",
    "category",
    "account",
    "dest_account",
]


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def today(_migrated: Settings) -> date:
    return clock.today_local(_migrated)


@pytest.fixture
def fixture_ids(db: sqlite3.Connection, today: date) -> dict[str, int]:
    """Overdue planned, due-soon planned, recurring rent, an income, and a far planned row."""
    main = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN")).id
    rent = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    pay = categories_repo.create(
        db, USER_ID, NewCategory(name="Pay", direction=Direction.INCOME)
    ).id

    def planned(day: date, cat: int, amount: int, desc: str) -> int:
        return planned_repo.create(
            db,
            USER_ID,
            NewPlannedTransaction(
                operation_date=day,
                category_id=cat,
                account_id=main,
                amount=amount,
                description=desc,
            ),
        ).id

    ids = {
        "main": main,
        "rent": rent,
        "old": planned(today - timedelta(days=5), rent, 2500, "Old bill"),
        "gym": planned(today + timedelta(days=3), rent, 1000, "Gym"),
        "salary": planned(today + timedelta(days=4), pay, 900000, "Salary"),
        "far": planned(today + timedelta(days=60), rent, 777, "Far away"),
    }
    ids["rule"] = recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=today + timedelta(days=2),
            category_id=rent,
            account_id=main,
            default_amount=7000,
            default_description="Flat",
        ),
    ).id
    return ids


def _span(today: date) -> str:
    return f"from={today}&to={today + timedelta(days=10)}"


def _parse(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_csv_rows_amounts_type_and_state(
    client: TestClient, fixture_ids: dict[str, int], today: date
) -> None:
    r = client.get(f"/upcoming/export?format=csv&{_span(today)}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"] == (
        f'attachment; filename="upcoming_{today.strftime("%Y%m%d")}.csv"'
    )
    ids = fixture_ids

    def row(key: str, day: int, kind: str, state: str, amount: int, *rest: str) -> list[str]:
        when = str(today + timedelta(days=day))
        return [str(ids[key]), when, kind, state, str(amount), "PLN", *rest, "Main", ""]

    assert _parse(r.text) == [
        HEADER,
        row("old", -5, "planned", "overdue", 2500, "Old bill", "Rent"),
        row("rule", 2, "recurring", "pending", 7000, "Flat", "Rent"),
        row("gym", 3, "planned", "pending", 1000, "Gym", "Rent"),
        row("salary", 4, "planned", "pending", 900000, "Salary", "Pay"),
    ]


def test_csv_is_the_default_format(
    client: TestClient, fixture_ids: dict[str, int], today: date
) -> None:
    r = client.get(f"/upcoming/export?{_span(today)}")
    assert r.headers["content-type"].startswith("text/csv")
    assert len(_parse(r.text)) == 5


def test_parquet_schema_and_values(
    client: TestClient, fixture_ids: dict[str, int], today: date
) -> None:
    r = client.get(f"/upcoming/export?format=parquet&{_span(today)}")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/vnd.apache.parquet"
    assert r.headers["content-disposition"] == (
        f'attachment; filename="upcoming_{today.strftime("%Y%m%d")}.parquet"'
    )
    tbl = pq.read_table(io.BytesIO(r.content))
    assert tbl.schema.names == HEADER
    assert tbl.schema.field("amount_minor").type == pa.int64()
    assert tbl.schema.field("type").type == pa.string()
    assert tbl.column("type").to_pylist() == ["planned", "recurring", "planned", "planned"]
    assert tbl.column("state").to_pylist() == ["overdue", "pending", "pending", "pending"]
    assert tbl.column("amount_minor").to_pylist() == [2500, 7000, 1000, 900000]


def test_filters_narrow_the_rows(
    client: TestClient, fixture_ids: dict[str, int], today: date
) -> None:
    span = _span(today)

    def descs(query: str) -> list[str]:
        return [row[6] for row in _parse(client.get(f"/upcoming/export?{span}&{query}").text)[1:]]

    assert descs("type=recurring") == ["Flat"]
    assert descs("type=planned") == ["Old bill", "Gym", "Salary"]
    assert descs("direction=income") == ["Salary"]
    assert descs(f"category_id={fixture_ids['rent']}") == ["Old bill", "Flat", "Gym"]
    assert descs(f"account_id={fixture_ids['main']}&q=gy") == ["Gym"]
    assert descs("q=nothing-matches") == []


def test_range_params(client: TestClient, fixture_ids: dict[str, int], today: date) -> None:
    def descs(query: str) -> list[str]:
        return [row[6] for row in _parse(client.get(f"/upcoming/export?{query}").text)[1:]]

    # a window with no today: neither the overdue group nor today's rows are pinned
    far = f"from={today + timedelta(days=50)}&to={today + timedelta(days=70)}"
    assert descs(f"{far}&type=planned") == ["Far away"]
    assert descs(f"{far}&type=recurring") == ["Flat"]
    # cleared range: today to the horizon, with the overdue row pinned first
    cleared = descs("all=1")
    assert cleared[:4] == ["Old bill", "Flat", "Gym", "Salary"]
    assert "Far away" in cleared
    assert cleared.count("Flat") > 1  # the rule recurs across the horizon


def test_bad_params_are_422_and_write_nothing(
    client: TestClient, fixture_ids: dict[str, int], today: date
) -> None:
    for query in (
        "format=xml",
        "from=2026-02-30&to=2026-03-01",
        f"from={today}",
        f"from={today}&to={today - timedelta(days=1)}",
        "type=everything",
        "direction=transit",
        "periods=0",
    ):
        assert client.get(f"/upcoming/export?{query}").status_code == 422, query


def test_other_users_rows_are_absent(
    client: TestClient, db: sqlite3.Connection, fixture_ids: dict[str, int], today: date
) -> None:
    seed_login_user(db, user_id=OTHER_ID, email="two@example.test")
    acc = accounts_repo.create(db, OTHER_ID, NewAccount(name="Theirs", currency="PLN")).id
    cat = categories_repo.create(
        db, OTHER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    planned_repo.create(
        db,
        OTHER_ID,
        NewPlannedTransaction(
            operation_date=today + timedelta(days=3),
            category_id=cat,
            account_id=acc,
            amount=424242,
            description="Theirs only",
        ),
    )
    recurring_repo.create_rule(
        db,
        OTHER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=today + timedelta(days=1),
            category_id=cat,
            account_id=acc,
            default_amount=313131,
            default_description="Their rule",
        ),
    )
    r = client.get(f"/upcoming/export?{_span(today)}")
    body = _parse(r.text)[1:]
    assert [row[6] for row in body] == ["Old bill", "Flat", "Gym", "Salary"]
    assert [row[4] for row in body] == ["2500", "7000", "1000", "900000"]


def test_unauthenticated_is_refused_like_other_exports(anon_client: TestClient) -> None:
    for path in ("/upcoming/export", "/transactions/export"):
        r = anon_client.get(path, follow_redirects=False)
        assert r.status_code == 302, path
        assert r.headers["location"].startswith("/auth/login?next="), path
