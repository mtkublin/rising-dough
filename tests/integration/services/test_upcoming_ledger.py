"""T-LU12: the Ledger > Upcoming list service (F3.12a-g)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime

import pytest

from budget_planner import clock
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.periods import UpcomingRange
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import (
    NewRecurringOverride,
    NewRecurringRule,
    PatchRecurringRule,
)
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from budget_planner.services import upcoming_range
from budget_planner.services.upcoming_ledger import (
    StateCounts,
    UpcomingFilters,
    UpcomingRow,
    UpcomingView,
    build_upcoming,
)
from tests.formula_fx_support import formula_fx_of

pytestmark = pytest.mark.integration

USER_ID = 1
OTHER_USER_ID = 2
TODAY = date(2027, 3, 20)
PERIOD = UpcomingRange(kind="period", start=date(2027, 3, 7), end=date(2027, 4, 7))
NEXT_PERIOD = UpcomingRange(kind="period", start=date(2027, 4, 7), end=date(2027, 5, 7))


@dataclass(frozen=True)
class Ids:
    main: int
    savings: int
    salary: int
    food: int
    bills: int
    move: int


def _rule(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    account: int,
    category: int,
    start: date,
    amount: int,
    description: str,
) -> int:
    return recurring_repo.create_rule(
        conn,
        user_id,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=start,
            category_id=category,
            account_id=account,
            default_amount=amount,
            default_description=description,
        ),
    ).id


def _planned(
    conn: sqlite3.Connection,
    ids: Ids,
    *,
    day: date,
    amount: int,
    description: str,
    category: int,
    dest: int | None = None,
) -> None:
    planned_repo.create(
        conn,
        USER_ID,
        NewPlannedTransaction(
            operation_date=day,
            category_id=category,
            account_id=ids.main,
            dest_account_id=dest,
            amount=amount,
            description=description,
        ),
    )


@pytest.fixture(autouse=True)
def _created_before_the_rules_start() -> Iterator[None]:
    """Rules get ``next_due`` from the clock at creation: pin it before every rule start."""
    with clock.frozen(datetime(2027, 3, 1, 12, tzinfo=UTC)):
        yield


@pytest.fixture
def ids(conn: sqlite3.Connection) -> Ids:
    main = accounts_repo.create(conn, USER_ID, NewAccount(name="Main", currency="PLN")).id
    savings = accounts_repo.create(conn, USER_ID, NewAccount(name="Savings", currency="PLN")).id

    def cat(name: str, direction: Direction) -> int:
        return categories_repo.create(conn, USER_ID, NewCategory(name=name, direction=direction)).id

    out = Ids(
        main=main,
        savings=savings,
        salary=cat("Salary", Direction.INCOME),
        food=cat("Food", Direction.EXPENSE),
        bills=cat("Bills", Direction.EXPENSE),
        move=cat("Move", Direction.TRANSIT),
    )
    _rule(
        conn,
        USER_ID,
        account=main,
        category=out.salary,
        start=date(2027, 3, 25),
        amount=500_000,
        description="Salary",
    )
    _rule(
        conn,
        USER_ID,
        account=main,
        category=out.bills,
        start=date(2027, 3, 25),
        amount=200_000,
        description="Rent",
    )
    _rule(
        conn,
        USER_ID,
        account=main,
        category=out.bills,
        start=date(2027, 3, 10),
        amount=5_000,
        description="Gym",
    )
    phone = _rule(
        conn,
        USER_ID,
        account=main,
        category=out.bills,
        start=date(2027, 3, 30),
        amount=4_000,
        description="Phone",
    )
    recurring_repo.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=phone,
            occurrence_date=date(2027, 3, 30),
            state=OverrideState.OVERRIDDEN,
            amount_override=4_500,
        ),
    )
    _rule(
        conn,
        USER_ID,
        account=main,
        category=out.bills,
        start=date(2027, 5, 2),
        amount=8_000,
        description="Insurance",
    )
    _planned(
        conn, out, day=date(2027, 3, 25), amount=30_000, description="Laptop", category=out.food
    )
    _planned(
        conn,
        out,
        day=date(2027, 3, 25),
        amount=70_000,
        description="Savings move",
        category=out.move,
        dest=savings,
    )
    _planned(
        conn, out, day=date(2027, 3, 20), amount=1_200, description="Coffee", category=out.food
    )
    _planned(
        conn, out, day=date(2027, 3, 12), amount=900, description="Old bill", category=out.bills
    )
    return out


def _build(
    conn: sqlite3.Connection,
    rng: UpcomingRange = PERIOD,
    *,
    user_id: int = USER_ID,
    filters: UpcomingFilters | None = None,
) -> UpcomingView:
    return build_upcoming(
        conn,
        user_id,
        fx=formula_fx_of(conn, user_id),
        range=rng,
        filters=filters or UpcomingFilters(),
        today=TODAY,
    )


def _names(rows: tuple[UpcomingRow, ...]) -> list[str]:
    return [r.occurrence.description for r in rows]


def test_groups_ordering_and_day_nets(conn: sqlite3.Connection, ids: Ids) -> None:
    view = _build(conn)

    assert _names(view.overdue) == ["Gym", "Old bill"]
    assert [d.day for d in view.days] == [date(2027, 3, 20), date(2027, 3, 25), date(2027, 3, 30)]
    today_group, payday, phone_day = view.days
    assert today_group.is_today and not payday.is_today
    assert _names(today_group.rows) == ["Coffee"]
    assert today_group.net_base == -1_200
    # income, then transfer, then outflows (largest first)
    assert _names(payday.rows) == ["Salary", "Savings move", "Rent", "Laptop"]
    assert [r.base_amount for r in payday.rows] == [500_000, 70_000, 200_000, 30_000]
    assert payday.net_base == 270_000  # the transfer is excluded
    assert _names(phone_day.rows) == ["Phone"]
    assert phone_day.rows[0].occurrence.is_overridden
    assert phone_day.net_base == -4_500
    assert view.next_match_date is None


def test_hero_totals_and_counts(conn: sqlite3.Connection, ids: Ids) -> None:
    hero = _build(conn).hero

    assert hero.in_base == 500_000
    assert hero.out_base == 200_000 + 30_000 + 1_200 + 900 + 5_000 + 4_500
    assert hero.net_base == 258_400
    assert hero.still_to_come_base == 500_000 - 200_000 - 30_000 - 1_200 - 4_500
    assert hero.counts == StateCounts(to_come=5, due_today=1, overdue=2, promoted=0, skipped=0)
    assert not hero.fx_incomplete


def test_range_without_today_has_no_overdue_group(conn: sqlite3.Connection, ids: Ids) -> None:
    view = _build(conn, NEXT_PERIOD)

    assert view.overdue == ()
    assert [(d.day, _names(d.rows)) for d in view.days] == [
        (date(2027, 4, 10), ["Gym"]),
        (date(2027, 4, 25), ["Salary", "Rent"]),
        (date(2027, 4, 30), ["Phone"]),
        (date(2027, 5, 2), ["Insurance"]),
    ]
    assert view.days[2].rows[0].base_amount == 4_000  # the override applies to March only
    assert view.hero.counts == StateCounts(to_come=5)


def test_cleared_range_shows_every_item_and_pins_overdue(
    conn: sqlite3.Connection, ids: Ids
) -> None:
    view = _build(conn, upcoming_range.cleared(TODAY))

    assert _names(view.overdue) == ["Gym", "Old bill"]
    assert view.days[0].day == TODAY
    assert view.days[-1].day == date(2028, 3, 10)  # last monthly Gym before the horizon
    assert view.hero.counts.overdue == 2


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        (UpcomingFilters(type="planned"), ["Old bill", "Coffee", "Laptop", "Savings move"]),
        (UpcomingFilters(type="recurring_overridden"), ["Phone"]),
        (UpcomingFilters(type="recurring", direction=Direction.INCOME), ["Salary"]),
        (UpcomingFilters(search="rEN"), ["Rent"]),
        (
            UpcomingFilters(type="planned", search="o"),
            ["Old bill", "Coffee", "Laptop", "Savings move"],
        ),
        (UpcomingFilters(type="planned", search="lap"), ["Laptop"]),
        (UpcomingFilters(direction=Direction.TRANSIT), ["Savings move"]),
    ],
)
def test_filters(
    conn: sqlite3.Connection, ids: Ids, filters: UpcomingFilters, expected: list[str]
) -> None:
    view = _build(conn, filters=filters)
    listed = [*_names(view.overdue), *(n for d in view.days for n in _names(d.rows))]

    assert sorted(listed) == sorted(expected)


def test_category_and_account_filters(conn: sqlite3.Connection, ids: Ids) -> None:
    by_food = _build(conn, filters=UpcomingFilters(category_id=ids.food))
    assert sorted(_names(by_food.days[0].rows) + _names(by_food.days[1].rows)) == [
        "Coffee",
        "Laptop",
    ]
    assert by_food.hero.out_base == 31_200

    by_dest = _build(conn, filters=UpcomingFilters(account_id=ids.savings))
    assert [_names(d.rows) for d in by_dest.days] == [["Savings move"]]
    assert by_dest.hero.net_base == 0

    combo = _build(conn, filters=UpcomingFilters(type="planned", category_id=ids.bills))
    assert _names(combo.overdue) == ["Old bill"]
    assert combo.days == ()


def test_no_match_gives_next_matching_date_after_range(conn: sqlite3.Connection, ids: Ids) -> None:
    view = _build(conn, filters=UpcomingFilters(search="insur"))

    assert view.overdue == () and view.days == ()
    assert view.hero.counts == StateCounts()
    assert view.next_match_date == date(2027, 5, 2)


def test_no_match_anywhere_has_no_next_date(conn: sqlite3.Connection, ids: Ids) -> None:
    view = _build(conn, filters=UpcomingFilters(search="zzz"))

    assert view.days == () and view.next_match_date is None


def test_other_users_rows_are_absent(conn: sqlite3.Connection, ids: Ids) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER_USER_ID,))
    acct = accounts_repo.create(conn, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN")).id
    cat = categories_repo.create(
        conn, OTHER_USER_ID, NewCategory(name="Theirs", direction=Direction.EXPENSE)
    ).id
    _rule(
        conn,
        OTHER_USER_ID,
        account=acct,
        category=cat,
        start=date(2027, 3, 22),
        amount=777,
        description="Secret",
    )

    mine = _build(conn)
    theirs = _build(conn, user_id=OTHER_USER_ID)

    assert "Secret" not in [n for d in mine.days for n in _names(d.rows)]
    assert [(d.day, _names(d.rows)) for d in theirs.days] == [(date(2027, 3, 22), ["Secret"])]
    assert theirs.hero.out_base == 777
    assert _build(conn, filters=UpcomingFilters(search="secret")).next_match_date is None


def test_old_overdue_rule_is_never_capped(conn: sqlite3.Connection, ids: Ids) -> None:
    rule = _rule(
        conn,
        USER_ID,
        account=ids.main,
        category=ids.bills,
        start=date(2024, 3, 25),
        amount=1_000,
        description="Ancient",
    )
    recurring_repo.update_rule(conn, USER_ID, rule, PatchRecurringRule(next_due=date(2024, 3, 25)))
    view = _build(conn, filters=UpcomingFilters(search="ancient"))

    # 2024-03-25 .. 2027-02-25 are 36 unresolved months; 2027-03-25 is still to come
    assert len(view.overdue) == 36
    assert view.overdue[0].occurrence.effective_date == date(2024, 3, 25)
    assert view.overdue[-1].occurrence.effective_date == date(2027, 2, 25)
    assert view.hero.counts == StateCounts(to_come=1, overdue=36)
    assert view.hero.out_base == 36_000 + 1_000


def test_cleared_range_lists_planned_beyond_horizon(conn: sqlite3.Connection, ids: Ids) -> None:
    _planned(
        conn, ids, day=date(2028, 9, 15), amount=12_345, description="Far trip", category=ids.food
    )
    cleared = _build(
        conn, upcoming_range.cleared(TODAY), filters=UpcomingFilters(search="far trip")
    )
    bounded = _build(conn, PERIOD, filters=UpcomingFilters(search="far trip"))

    assert [(d.day, _names(d.rows)) for d in cleared.days] == [(date(2028, 9, 15), ["Far trip"])]
    assert cleared.hero.out_base == 12_345
    assert bounded.days == () and bounded.next_match_date is None  # past the horizon


def test_overdue_starts_at_rule_next_due(conn: sqlite3.Connection, ids: Ids) -> None:
    rule = _rule(
        conn,
        USER_ID,
        account=ids.main,
        category=ids.bills,
        start=date(2024, 3, 25),
        amount=1_000,
        description="Legacy",
    )
    recurring_repo.update_rule(conn, USER_ID, rule, PatchRecurringRule(next_due=date(2027, 2, 25)))
    view = _build(conn, filters=UpcomingFilters(search="legacy"))

    assert [r.occurrence.effective_date for r in view.overdue] == [date(2027, 2, 25)]
    assert view.hero.counts == StateCounts(to_come=1, overdue=1)
    assert view.hero.out_base == 2_000
