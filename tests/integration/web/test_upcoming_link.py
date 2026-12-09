"""T-LU19 (F3.12k, D7): Upcoming "paid by existing…" picker, link and unlink.

The frozen suite clock is sat 21 nov 2026. The rule "Flat" (1,900.00 monthly from mon 30 nov) is
due on Main; the planned "Gym" (50.00) falls on wed 25 nov; "Tax" is a planned item on Cash, where
no transaction exists. Candidates are live, unlinked transactions of the same account and direction
within 15 days, closest amount first.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.services import recurring as recurring_service
from tests.formula_fx_support import formula_fx_of
from tests.ui_map import _html, ledger
from tests.ui_map.locator import by_id

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("pinned_default_clock")]

USER_ID = 1
OTHER_USER_ID = 2
PAGE = "/ledger?view=upcoming&from=2026-11-01&to=2026-12-31"
_HTMX = {"HX-Request": "true"}
MINUS = "\N{MINUS SIGN}"
DASH = "\N{EN DASH}"
APOS = "\N{RIGHT SINGLE QUOTATION MARK}"
LINK_FAILED = (
    "That payment was linked to another item a moment ago, or no longer matches. "
    "Pick another payment."
)


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


def _txn(db: sqlite3.Connection, **kw: object) -> int:
    return transactions_repo.create(db, USER_ID, NewTransaction(**kw)).id  # type: ignore[arg-type]  # kwargs are NewTransaction fields


@pytest.fixture
def ids(db: sqlite3.Connection) -> dict[str, int]:
    main = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN")).id
    savings = accounts_repo.create(db, USER_ID, NewAccount(name="Savings", currency="PLN")).id
    cash = accounts_repo.create(db, USER_ID, NewAccount(name="Cash", currency="PLN")).id
    rent = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    pay = categories_repo.create(
        db, USER_ID, NewCategory(name="Pay", direction=Direction.INCOME)
    ).id
    flat = recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 11, 30),
            category_id=rent,
            account_id=main,
            default_amount=190000,
            default_description="Flat",
        ),
    ).id
    gym = planned_repo.create(
        db,
        USER_ID,
        NewPlannedTransaction(
            operation_date=date(2026, 11, 25),
            category_id=rent,
            account_id=main,
            amount=5000,
            description="Gym",
        ),
    ).id
    tax = planned_repo.create(
        db,
        USER_ID,
        NewPlannedTransaction(
            operation_date=date(2026, 12, 5),
            category_id=rent,
            account_id=cash,
            amount=30000,
            description="Tax",
        ),
    ).id
    exact = _txn(
        db,
        operation_date=date(2026, 11, 28),
        category_id=rent,
        account_id=main,
        amount=190000,
        description="Transfer rent november",
    )
    blik = _txn(
        db,
        operation_date=date(2026, 11, 24),
        category_id=rent,
        account_id=main,
        amount=185000,
        description="BLIK landlord",
    )
    lidl = _txn(
        db,
        operation_date=date(2026, 11, 20),
        category_id=rent,
        account_id=main,
        amount=21240,
        description="Card Lidl",
    )
    _txn(  # too old for the window
        db,
        operation_date=date(2026, 9, 1),
        category_id=rent,
        account_id=main,
        amount=190000,
        description="Old rent",
    )
    income = _txn(  # the other direction
        db,
        operation_date=date(2026, 11, 29),
        category_id=pay,
        account_id=main,
        amount=190000,
        description="Salary",
    )
    elsewhere = _txn(  # the other account
        db,
        operation_date=date(2026, 11, 29),
        category_id=rent,
        account_id=savings,
        amount=190000,
        description="Savings rent",
    )
    db.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER_USER_ID,))
    theirs_acct = accounts_repo.create(db, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN"))
    theirs_cat = categories_repo.create(
        db, OTHER_USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    )
    theirs = transactions_repo.create(
        db,
        OTHER_USER_ID,
        NewTransaction(
            operation_date=date(2026, 11, 30),
            category_id=theirs_cat.id,
            account_id=theirs_acct.id,
            amount=190000,
            description="Theirs rent",
        ),
    ).id
    return {
        "main": main,
        "flat": flat,
        "gym": gym,
        "tax": tax,
        "exact": exact,
        "blik": blik,
        "lidl": lidl,
        "income": income,
        "elsewhere": elsewhere,
        "theirs": theirs,
    }


def _flat(ids: dict[str, int]) -> str:
    return f"rule_id={ids['flat']}&occurrence_date=2026-11-30"


def _gym(ids: dict[str, int]) -> str:
    return f"planned_id={ids['gym']}&occurrence_date=2026-11-25"


def _picker(client: TestClient, query: str, extra: str = "") -> tuple[int, str]:
    r = client.get(f"/ledger/upcoming/paid-by?{query}{extra}", headers=_HTMX)
    return r.status_code, r.text


def _post(client: TestClient, path: str, **form: str) -> Response:
    return client.post(path, data=form, headers=_HTMX)


def _txn_row(db: sqlite3.Connection, txn_id: int) -> tuple[object, ...]:
    row = db.execute(
        "SELECT promoted_from_recurring_rule_id, promoted_from_recurring_date, "
        "promoted_from_planned_id, amount FROM transactions WHERE id = ?",
        (txn_id,),
    ).fetchone()
    return tuple(row)


def _next_due(db: sqlite3.Connection, rule: int) -> str:
    row = db.execute("SELECT next_due FROM recurring_rules WHERE id = ?", (rule,)).fetchone()
    return str(row[0])


def _row_text(client: TestClient, key: str) -> tuple[str, str, str, str]:
    """``(state, status, sub, amount)`` of one Upcoming row."""
    tr = _html.resolve_one(client.get(PAGE).text, ledger.upcoming_row(key))
    status = tr.find(class_="rd-up-status")
    sub = tr.find(class_="rd-row__sub")
    amount = tr.find(class_="rd-amount")
    assert status is not None
    assert sub is not None
    assert amount is not None
    return (
        str(tr["data-state"]),
        " ".join(status.get_text(" ").split()),
        " ".join(sub.get_text(" ").split()),
        " ".join(amount.get_text(" ").split()),
    )


def _menu(client: TestClient, key: str) -> list[str]:
    return list(ledger.menu_actions(client.get(PAGE).text, ledger.upcoming_row(key)))


def test_picker_lists_candidates_closest_amount_first(
    client: TestClient, ids: dict[str, int]
) -> None:
    status, body = _picker(client, _flat(ids))
    assert status == 200
    assert ledger.paid_by_candidates(body) == [
        (
            "sat 28 nov",
            "Transfer rent november",
            "Rent · Main",
            f"{MINUS}1,900.00 PLN",
            "same amount",
        ),
        ("tue 24 nov", "BLIK landlord", "Rent · Main", f"{MINUS}1,850.00 PLN", "50.00 less"),
        ("fri 20 nov", "Card Lidl", "Rent · Main", f"{MINUS}212.40 PLN", "1,687.60 less"),
    ]
    ctx = _html.resolve_one(body, ledger.paid_by_context).get_text()
    assert ctx == (
        f"Main · expense · 15 nov {DASH} 15 dec (± 15 days) · not linked yet · closest amount first"
    )
    dialog = _html.resolve_one(body, ledger.paid_by_dialog)
    assert dialog.find(class_="rd-dialog__title").get_text() == "paid by existing · Flat"  # type: ignore[union-attr]  # present in the dialog shell
    assert dialog.find(class_="rd-dialog__hero-note").get_text() == (  # type: ignore[union-attr]  # present in the dialog shell
        "due mon 30 nov · Main · repeats monthly · in 9 days"
    )
    assert dialog.find(class_="rd-dialog__amount").get_text() == "1,900.00"  # type: ignore[union-attr]  # present in the dialog shell


def test_picker_search_narrows_and_counts_the_window(
    client: TestClient, ids: dict[str, int]
) -> None:
    status, body = _picker(client, _flat(ids), "&q=rent&part=results")
    assert status == 200
    assert ledger.paid_by_candidates(body) == [
        (
            "sat 28 nov",
            "Transfer rent november",
            "Rent · Main",
            f"{MINUS}1,900.00 PLN",
            "same amount",
        ),
    ]
    assert _html.resolve_one(body, ledger.paid_by_context).get_text() == (
        f"1 of 3 in the window match “rent” · Main · expense · 15 nov {DASH} 15 dec"
    )
    assert _html.count(body, ledger.paid_by_dialog) == 0  # the results part only


def test_picker_search_without_match_keeps_the_empty_state(
    client: TestClient, ids: dict[str, int]
) -> None:
    _, body = _picker(client, _flat(ids), "&q=zzz")
    assert ledger.paid_by_candidates(body) == []
    assert (
        "No transaction matches “zzz”." in _html.resolve_one(body, ledger.paid_by_empty).get_text()
    )


def test_picker_empty_state_offers_promote(client: TestClient, ids: dict[str, int]) -> None:
    status, body = _picker(client, f"planned_id={ids['tax']}&occurrence_date=2026-12-05")
    assert status == 200
    empty = _html.resolve_one(body, ledger.paid_by_empty)
    assert " ".join(empty.get_text(" ").split()) == (
        "No transaction within 15 days. Nothing on Cash, expense, between 20 nov and 20 dec "
        f"that isn{APOS}t already linked. Record the payment with promote, or check the account. "
        "promote instead"
    )
    link = empty.find("a")
    assert link is not None
    assert link["href"] == f"/planned/{ids['tax']}/promote"


def test_menus_offer_paid_by_between_skip_and_edit(client: TestClient, ids: dict[str, int]) -> None:
    flat = ids["flat"]
    assert _menu(client, f"r-{flat}-2026-11-30") == [
        "promote",
        "override this month",
        "skip this month",
        "paid by existing…",
        "edit rule",
        "open in rules →",
        "cancel",
    ]
    items = ledger.menu_actions(client.get(PAGE).text, ledger.upcoming_row(f"r-{flat}-2026-11-30"))
    assert items["paid by existing…"]["hx-get"] == f"/ledger/upcoming/paid-by?{_flat(ids)}"
    assert _menu(client, f"p-{ids['gym']}-2026-11-25") == [
        "promote",
        "edit",
        "paid by existing…",
        "delete",
        "cancel",
    ]


def test_link_a_recurring_occurrence_stamps_the_transaction_and_advances_next_due(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat, blik = ids["flat"], ids["blik"]
    assert _next_due(db, flat) == "2026-11-30"
    r = _post(client, f"/ledger/upcoming/paid-by?{_flat(ids)}", txn_id=str(blik))
    assert r.status_code == 200
    assert r.text == ""
    trig = json.loads(r.headers["HX-Trigger"])
    assert trig["ledger-stale"] is True
    assert trig["toast"]["message"] == f"Flat · linked to tue 24 nov · {MINUS}1,850.00 PLN"
    assert trig["toast"]["undo_url"] == f"/ledger/upcoming/unlink?{_flat(ids)}"
    assert _txn_row(db, blik) == (flat, "2026-11-30", None, 185000)  # the payment's amount wins
    assert _next_due(db, flat) == "2026-12-30"
    ops = [
        r[0]
        for r in db.execute(
            "SELECT operation FROM audit_log WHERE entity_type = 'transaction' AND entity_id = ? "
            "ORDER BY id",
            (blik,),
        )
    ]
    assert ops == ["create", "update"]
    assert _row_text(client, f"r-{flat}-2026-11-30") == (
        "promoted",
        "✓ linked · view",
        f"paid by BLIK landlord, tue 24 nov · planned {MINUS}1,900.00 · ✓ linked",
        f"{MINUS}1,850.00 PLN",
    )
    assert _menu(client, f"r-{flat}-2026-11-30") == [
        "view transaction →",
        "edit rule",
        "unlink",
        "cancel",
    ]


def test_link_a_planned_item_sets_its_promotion_pointer(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    gym, lidl = ids["gym"], ids["lidl"]
    r = _post(client, f"/ledger/upcoming/paid-by?{_gym(ids)}", txn_id=str(lidl))
    assert r.status_code == 200
    pointer = db.execute(
        "SELECT promoted_to_txn_id FROM planned_transactions WHERE id = ?", (gym,)
    ).fetchone()
    assert pointer[0] == lidl
    assert _txn_row(db, lidl) == (None, None, gym, 21240)
    key = f"p-{gym}-2026-11-25"
    assert _row_text(client, key)[:2] == ("promoted", "✓ linked · view")
    assert _menu(client, key) == ["view transaction →", "unlink", "cancel"]


def test_unlink_returns_the_occurrence_to_pending(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat, blik = ids["flat"], ids["blik"]
    _post(client, f"/ledger/upcoming/paid-by?{_flat(ids)}", txn_id=str(blik))
    r = _post(client, f"/ledger/upcoming/unlink?{_flat(ids)}")
    assert r.status_code == 204
    trig = json.loads(r.headers["HX-Trigger"])
    assert trig["ledger-stale"] is True
    assert trig["toast"]["message"] == "Flat · unlinked · pending again"
    assert trig["toast"]["undo_url"] == f"/ledger/upcoming/paid-by?{_flat(ids)}"
    assert trig["toast"]["undo_payload"] == {"txn_id": blik}
    assert _txn_row(db, blik) == (None, None, None, 185000)
    assert _next_due(db, flat) == "2026-11-30"
    state = _row_text(client, f"r-{flat}-2026-11-30")
    assert state[0] == "to_come"
    assert "paid by existing…" in _menu(client, f"r-{flat}-2026-11-30")
    # the undo link posts the same transaction again
    again = _post(client, trig["toast"]["undo_url"], txn_id=str(blik))
    assert again.status_code == 200
    assert _next_due(db, flat) == "2026-12-30"


def test_a_promoted_row_has_no_unlink(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat = ids["flat"]
    recurring_service.promote_recurring(
        db,
        USER_ID,
        flat,
        recurring_service.PromotionEdits(),
        fx=formula_fx_of(db, USER_ID),
        expected_due=date(2026, 11, 30),
    )
    key = f"r-{flat}-2026-11-30"
    assert _row_text(client, key)[1].startswith("✓ promoted")
    assert "unlink" not in _menu(client, key)
    r = _post(client, f"/ledger/upcoming/unlink?{_flat(ids)}")
    assert r.status_code == 422
    assert "created by promote" in _html.text_of(r.text, by_id("flash-region"))


def test_a_refused_candidate_shows_the_error_in_the_dialog(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    gym, lidl, exact = ids["gym"], ids["lidl"], ids["exact"]
    _post(client, f"/ledger/upcoming/paid-by?{_gym(ids)}", txn_id=str(lidl))
    # The Lidl payment is taken: the rule's picker no longer lists it and refuses it.
    r = _post(client, f"/ledger/upcoming/paid-by?{_flat(ids)}", txn_id=str(lidl))
    assert r.status_code == 422
    body = r.text
    assert _html.resolve_one(body, ledger.paid_by_error).get_text() == f"▲ {LINK_FAILED}"
    assert [c[1] for c in ledger.paid_by_candidates(body)] == [
        "Transfer rent november",
        "BLIK landlord",
    ]
    assert _txn_row(db, lidl) == (None, None, gym, 21240)
    assert _txn_row(db, exact) == (None, None, None, 190000)
    assert _next_due(db, ids["flat"]) == "2026-11-30"


def test_another_users_transaction_is_gone(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    theirs = ids["theirs"]
    r = _post(client, f"/ledger/upcoming/paid-by?{_flat(ids)}", txn_id=str(theirs))
    assert r.status_code == 422
    assert (
        _html.resolve_one(r.text, ledger.paid_by_error).get_text()
        == "▲ That transaction is gone. Pick another payment."
    )
    assert ledger.paid_by_candidates(r.text)  # the list is refreshed, theirs is not in it
    assert "Theirs rent" not in [c[1] for c in ledger.paid_by_candidates(r.text)]
    row = db.execute(
        "SELECT promoted_from_recurring_rule_id FROM transactions WHERE id = ?", (theirs,)
    ).fetchone()
    assert row[0] is None
    assert _next_due(db, ids["flat"]) == "2026-11-30"


def test_posting_without_a_pick_says_so(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    r = _post(client, f"/ledger/upcoming/paid-by?{_flat(ids)}")
    assert r.status_code == 422
    assert (
        _html.resolve_one(r.text, ledger.paid_by_error).get_text() == "▲ Pick the payment to link."
    )
    assert _next_due(db, ids["flat"]) == "2026-11-30"


def test_an_unknown_occurrence_is_not_found(client: TestClient, ids: dict[str, int]) -> None:
    for path in ("paid-by", "unlink"):
        r = client.request(
            "GET" if path == "paid-by" else "POST",
            f"/ledger/upcoming/{path}?rule_id=9999&occurrence_date=2026-11-30",
            headers=_HTMX,
        )
        assert r.status_code == 404
    both = client.get(
        f"/ledger/upcoming/paid-by?{_flat(ids)}&planned_id={ids['gym']}", headers=_HTMX
    )
    assert both.status_code == 422


def test_the_linked_row_id_is_unique(client: TestClient, ids: dict[str, int]) -> None:
    page = client.get(PAGE).text
    assert _html.count(page, by_id(f"upcoming-r-{ids['flat']}-2026-11-30")) == 1


def _hero_and_heads(client: TestClient) -> tuple[str, str, list[str]]:
    html = client.get(PAGE).text
    hero = _html.resolve_one(html, ledger.schedule_hero)
    figure, note = hero.find(class_="rd-hero__figure"), hero.find(class_="rd-hero__note")
    assert figure is not None
    assert note is not None
    return (
        " ".join(figure.get_text().split()),
        " ".join(note.get_text().split()),
        ledger.upcoming_heads(html),
    )


def test_a_linked_row_counts_in_hero_and_day_net_like_a_promoted_one(
    client: TestClient, ids: dict[str, int]
) -> None:
    heads = [
        "WED 25 NOV NET \N{MINUS SIGN}50.00",
        "MON 30 NOV NET \N{MINUS SIGN}1,900.00",
        "SAT 05 DEC NET \N{MINUS SIGN}300.00",
        "WED 30 DEC NET \N{MINUS SIGN}1,900.00",
    ]
    assert _hero_and_heads(client) == (
        f"{MINUS}4,150.00",
        f"in 0.00 · out {MINUS}4,150.00 · still to come {MINUS}4,150.00 · 4 items",
        heads,
    )
    _post(client, f"/ledger/upcoming/paid-by?{_flat(ids)}", txn_id=str(ids["blik"]))
    # the payment's amount counts in the net and the day net; the row left "still to come"
    assert _hero_and_heads(client) == (
        f"{MINUS}4,100.00",
        f"in 0.00 · out {MINUS}4,100.00 · still to come {MINUS}2,250.00 · 4 items · 1 promoted",
        # the linked row moves to the payment's own day (24 Nov, #549), ahead of 25 Nov
        ["TUE 24 NOV NET \N{MINUS SIGN}1,850.00", heads[0], *heads[2:]],
    )


def _checked(body: str) -> list[str]:
    root = _html.resolve_one(body, ledger.paid_by_results)
    return [
        str(i["value"])
        for i in root.find_all("input", attrs={"name": "txn_id"})
        if i.has_attr("checked")
    ]


def test_picker_without_transactions_in_the_window_has_no_search(
    client: TestClient, ids: dict[str, int]
) -> None:
    _, body = _picker(client, f"planned_id={ids['tax']}&occurrence_date=2026-12-05")
    assert ledger.paid_by_candidates(body) == []
    assert not _html.exists(body, ledger.paid_by_search)
    _, with_txns = _picker(client, _flat(ids))
    assert _html.exists(with_txns, ledger.paid_by_search)


def test_search_keeps_the_picked_radio_while_it_is_still_listed(
    client: TestClient, ids: dict[str, int]
) -> None:
    blik, exact = str(ids["blik"]), str(ids["exact"])
    _, body = _picker(client, _flat(ids), f"&q=landlord&txn_id={blik}&part=results")
    assert [c[1] for c in ledger.paid_by_candidates(body)] == ["BLIK landlord"]
    assert _checked(body) == [blik]
    _, gone = _picker(client, _flat(ids), f"&q=rent&txn_id={blik}&part=results")
    assert [c[1] for c in ledger.paid_by_candidates(gone)] == ["Transfer rent november"]
    assert _checked(gone) == []
    _, none = _picker(client, _flat(ids), f"&txn_id={exact}")
    assert _checked(none) == [exact]


def test_a_linked_row_in_another_currency_shows_the_payment_and_nets_it(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    yen = accounts_repo.create(db, USER_ID, NewAccount(name="Tokyo", currency="JPY")).id
    cat = db.execute("SELECT id FROM categories WHERE name = 'Rent' AND user_id = 1").fetchone()[0]
    plan = planned_repo.create(
        db,
        USER_ID,
        NewPlannedTransaction(
            operation_date=date(2026, 12, 10),
            category_id=cat,
            account_id=yen,
            amount=80000,
            description="Ramen club",
        ),
    ).id
    paid = _txn(
        db,
        operation_date=date(2026, 12, 8),
        category_id=cat,
        account_id=yen,
        amount=79000,
        description="Ramen card",
    )
    key = f"planned_id={plan}&occurrence_date=2026-12-10"
    _post(client, f"/ledger/upcoming/paid-by?{key}", txn_id=str(paid))
    state, status, sub, amount = _row_text(client, f"p-{plan}-2026-12-10")
    assert (state, status) == ("promoted", "✓ linked · view")
    assert sub == f"paid by Ramen card, tue 08 dec · planned {MINUS}80,000 · ✓ linked"
    assert amount == f"{MINUS}79,000 JPY"


def test_search_field_includes_its_whole_form(client: TestClient, ids: dict[str, int]) -> None:
    _, body = _picker(client, _flat(ids))
    field = _html.resolve_one(body, ledger.paid_by_search)
    assert field["hx-include"] == "closest form"  # q plus the checked radio, no match error


def _stamp_rule(db: sqlite3.Connection, ids: dict[str, int], txn_id: int) -> None:
    db.execute(
        "UPDATE transactions SET promoted_from_recurring_rule_id = ?, "
        "promoted_from_recurring_date = '2026-11-30' WHERE id = ?",
        (ids["flat"], txn_id),
    )


def test_a_rule_promoted_with_an_edited_date_is_in_the_transactions_day_group(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _stamp_rule(db, ids, ids["exact"])  # promoted on 28 Nov for the 30 Nov occurrence
    heads = ledger.upcoming_heads(client.get(PAGE).text)
    assert "SAT 28 NOV NET \N{MINUS SIGN}1,900.00" in heads
    assert not any(h.startswith("MON 30 NOV") for h in heads)
    state, status, _, amount = _row_text(client, f"r-{ids['flat']}-2026-11-30")
    assert (state, amount) == ("promoted", f"{MINUS}1,900.00 PLN")
    assert status == "\N{CHECK MARK} linked · view"
    # the other user's transaction is never listed
    assert "Theirs rent" not in client.get(PAGE).text


def test_a_planned_promote_with_a_changed_date_is_in_the_transactions_day_group(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    planned_repo.stamp_promotion(db, USER_ID, ids["gym"], ids["lidl"])  # paid 20 Nov, due 25 Nov
    html = client.get(PAGE).text
    heads = ledger.upcoming_heads(html)
    assert "FRI 20 NOV NET \N{MINUS SIGN}212.40" in heads
    assert not any(h.startswith("WED 25 NOV") for h in heads)
    assert _row_text(client, f"p-{ids['gym']}-2026-11-25")[0] == "promoted"
    assert "Theirs rent" not in html


def test_unlink_and_picker_find_a_promoted_row_at_a_moved_date(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _post(client, f"/ledger/upcoming/paid-by?{_gym(ids)}", txn_id=str(ids["lidl"]))
    status, _ = _picker(client, _gym(ids))  # the row now sits at 20 Nov, the key keeps 25 Nov
    assert status == 422  # found (not 404), and says it is already linked
    r = _post(client, f"/ledger/upcoming/unlink?{_gym(ids)}")
    assert r.status_code == 204
    assert _txn_row(db, ids["lidl"]) == (None, None, None, 21240)
    assert _row_text(client, f"p-{ids['gym']}-2026-11-25")[0] == "to_come"
