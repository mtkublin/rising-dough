"""T-MT46: a promoted transaction belongs to its rule's cycle slot, whatever its day (F3.2)."""

from __future__ import annotations

import json
import sqlite3
from datetime import date

import pytest

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
)
from budget_planner.repositories._unaudited import set_next_due
from budget_planner.services import (
    occurrence_link,
    occurrences as occurrences_svc,
    recurring as rec_svc,
)
from budget_planner.services._promotion import ValidationError
from tests.formula_fx_support import formula_fx_of

USER_ID = 1
OTHER_USER_ID = 2
TODAY = date(2026, 12, 9)


def _rule(conn: sqlite3.Connection, user_id: int, cadence: Cadence, start: date) -> int:
    acct = accounts_repo.create(
        conn, user_id, NewAccount(name="A", currency="PLN", opening_balance=100_000)
    )
    cat = categories_repo.create(
        conn, user_id, NewCategory(name="Rent", direction=Direction.EXPENSE)
    )
    rule = recurring_repo.create_rule(
        conn,
        user_id,
        NewRecurringRule(
            cadence=cadence,
            start_date=start,
            category_id=cat.id,
            account_id=acct.id,
            default_amount=5000,
            day_of_month=5,
        ),
    )
    set_next_due(conn, user_id, rule.id, next_due=date(2026, 11, 5), last_promoted_date=None)
    return rule.id


def _next_due(conn: sqlite3.Connection, rule_id: int) -> date:
    row = conn.execute("SELECT next_due FROM recurring_rules WHERE id = ?", (rule_id,)).fetchone()
    return date.fromisoformat(row["next_due"])


def _promote_nov(conn: sqlite3.Connection, rule_id: int) -> int:
    return rec_svc.promote_recurring(
        conn,
        USER_ID,
        rule_id,
        rec_svc.PromotionEdits(),
        fx=formula_fx_of(conn, USER_ID),
        expected_due=date(2026, 11, 5),
    ).id


def _list(conn: sqlite3.Connection, start: date, end: date) -> list[occurrences_svc.Occurrence]:
    return list(
        occurrences_svc.list_occurrences(
            conn,
            USER_ID,
            fx=formula_fx_of(conn, USER_ID),
            start=start,
            end=end,
            today=TODAY,
        )
    )


@pytest.mark.parametrize(
    ("new_day", "next_month_day", "state"),
    [(12, date(2026, 12, 12), "to_come"), (1, date(2026, 12, 1), "overdue")],
)
def test_monthly_day_edit_keeps_promoted_month(
    conn: sqlite3.Connection, new_day: int, next_month_day: date, state: str
) -> None:
    rule_id = _rule(conn, USER_ID, Cadence.MONTHLY, date(2026, 10, 5))
    txn_id = _promote_nov(conn, rule_id)
    rec_svc.update_rule(conn, USER_ID, rule_id, PatchRecurringRule(day_of_month=new_day))

    nov = _list(conn, date(2026, 11, 1), date(2026, 12, 1))
    assert [(o.occurrence_date, o.state, o.txn_id) for o in nov] == [
        (date(2026, 11, new_day), "promoted", txn_id)
    ]
    dec = _list(conn, date(2026, 12, 1), date(2027, 1, 1))
    assert [(o.occurrence_date, o.state, o.txn_id) for o in dec] == [(next_month_day, state, None)]


def test_quarterly_day_edit_keeps_promoted_quarter(conn: sqlite3.Connection) -> None:
    rule_id = _rule(conn, USER_ID, Cadence.QUARTERLY, date(2026, 8, 5))
    txn_id = _promote_nov(conn, rule_id)
    rec_svc.update_rule(conn, USER_ID, rule_id, PatchRecurringRule(day_of_month=12))

    nov = _list(conn, date(2026, 11, 1), date(2026, 12, 1))
    assert [(o.occurrence_date, o.state, o.txn_id) for o in nov] == [
        (date(2026, 11, 12), "promoted", txn_id)
    ]
    feb = _list(conn, date(2027, 1, 1), date(2027, 3, 1))
    assert [(o.occurrence_date, o.state) for o in feb] == [(date(2027, 2, 12), "to_come")]
    assert _next_due(conn, rule_id) == date(2027, 2, 12)


def test_update_rule_recomputes_next_due_and_audits(conn: sqlite3.Connection) -> None:
    rule_id = _rule(conn, USER_ID, Cadence.MONTHLY, date(2026, 10, 5))
    _promote_nov(conn, rule_id)
    assert _next_due(conn, rule_id) == date(2026, 12, 5)

    updated = rec_svc.update_rule(conn, USER_ID, rule_id, PatchRecurringRule(day_of_month=12))

    assert updated.next_due == date(2026, 12, 12)
    stored = conn.execute(
        "SELECT next_due FROM recurring_rules WHERE id = ?", (rule_id,)
    ).fetchone()
    assert stored["next_due"] == "2026-12-12"
    audits = conn.execute(
        "SELECT prev_json, new_json FROM audit_log WHERE entity_type = 'recurring_rule' "
        "AND entity_id = ? AND operation = 'update' ORDER BY id DESC LIMIT 1",
        (rule_id,),
    ).fetchone()
    assert json.loads(audits["prev_json"])["next_due"] == "2026-12-05"
    assert json.loads(audits["new_json"])["next_due"] == "2026-12-12"


def test_non_schedule_edit_leaves_next_due(conn: sqlite3.Connection) -> None:
    rule_id = _rule(conn, USER_ID, Cadence.MONTHLY, date(2026, 10, 5))
    updated = rec_svc.update_rule(conn, USER_ID, rule_id, PatchRecurringRule(default_amount=7000))
    assert updated.next_due == date(2026, 11, 5)


def test_promoted_slot_refuses_second_link_and_skip(conn: sqlite3.Connection) -> None:
    rule_id = _rule(conn, USER_ID, Cadence.MONTHLY, date(2026, 10, 5))
    _promote_nov(conn, rule_id)
    rec_svc.update_rule(conn, USER_ID, rule_id, PatchRecurringRule(day_of_month=12))

    occ = occurrence_link.RuleOccurrence(rule_id=rule_id, occurrence_date=date(2026, 11, 12))
    with pytest.raises(ValidationError, match="already promoted or linked"):
        occurrence_link.link(conn, USER_ID, occ, 1)
    with pytest.raises(ValidationError, match="already promoted"):
        rec_svc.skip_occurrence(conn, USER_ID, rule_id, date(2026, 11, 12))


def test_second_user_rule_is_not_matched(conn: sqlite3.Connection) -> None:
    mine = _rule(conn, USER_ID, Cadence.MONTHLY, date(2026, 10, 5))
    assert mine > 0
    assert (
        occurrences_svc.list_occurrences(
            conn,
            OTHER_USER_ID,
            fx=formula_fx_of(conn, OTHER_USER_ID),
            start=date(2026, 11, 1),
            end=date(2026, 12, 1),
            today=TODAY,
        )
        == ()
    )
