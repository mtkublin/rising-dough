"""Allocate and release dialogs (T-GS06f, G1.4): the real goal-allocate / goal-release templates.

Rendered through the app (templates, routes, ``web.goal_forms`` and the services together); bodies
are read only through ``tests.ui_map``. The suite clock is pinned to 2026-11-21 and EUR/PLN is
4.30 on 2026-11-20.

Seed: mBank Savings (PLN 10,000.00) holds 1,200.00 for New laptop (6,000.00) and 5,000.00 for
Vacation (8,000.00), so 3,800.00 is free; Revolut holds 1,400.00 EUR free; Cash (PLN 15,000.00)
holds 14,500.00 for Emergency fund (20,000.00).
"""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.fx import NewFxRate
from budget_planner.domain.goals import GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts as accounts_repo, fx as fx_repo, goal_allocations
from budget_planner.services import goals
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html
from tests.ui_map.locator import by_id, label, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

pytestmark = pytest.mark.usefixtures("pinned_default_clock")

USER = 1
TODAY = date(2026, 11, 21)
FORM = by_id("allocation-form")
AMOUNT = label("amount").inside(by_id("allocation-form"))
ACCOUNT = by_id("field-account")
RESULT = by_id("allocation-result")
QUICK = role("button", "use ", exact=False)
SUBMIT_ALLOCATE = role("button", "[ set aside ]", exact=True)
SUBMIT_RELEASE = role("button", "[ release ]", exact=True)


class _Seed:
    def __init__(self, **ids: int) -> None:
        self.ids = ids

    def __getitem__(self, key: str) -> int:
        return self.ids[key]


def _goal(db: sqlite3.Connection, name: str, target: int, user_id: int = USER) -> int:
    return goals.create_goal(
        db,
        user_id,
        kind=GoalKind.ENVELOPE,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=TODAY,
    ).id


def _alloc(db: sqlite3.Connection, goal: int, account: int, amount: int) -> None:
    goal_allocations.insert(
        db,
        USER,
        NewGoalAllocation(
            goal_id=goal, account_id=account, op_date=date(2026, 11, 1), amount=amount
        ),
    )


@pytest.fixture
def seeded(db: sqlite3.Connection) -> _Seed:
    fx_repo.upsert_rate(
        db,
        NewFxRate(date=date(2026, 11, 20), from_ccy="EUR", to_ccy="PLN", rate=Decimal("4.30")),
    )

    def account(name: str, ccy: str, opening: int, *, liability: bool = False) -> int:
        return accounts_repo.create(
            db,
            USER,
            NewAccount(name=name, currency=ccy, opening_balance=opening, is_liability=liability),
        ).id

    mbank = account("mBank Savings", "PLN", 1_000_000)
    revolut = account("Revolut", "EUR", 140_000)
    cash = account("Cash", "PLN", 1_500_000)
    loan = account("Car loan", "PLN", 500_000, liability=True)
    laptop = _goal(db, "New laptop", 600_000)
    vacation = _goal(db, "Vacation", 800_000)
    emergency = _goal(db, "Emergency fund", 2_000_000)
    _alloc(db, laptop, mbank, 120_000)
    _alloc(db, vacation, mbank, 500_000)
    _alloc(db, emergency, cash, 1_450_000)
    db.commit()
    return _Seed(
        mbank=mbank,
        revolut=revolut,
        cash=cash,
        loan=loan,
        laptop=laptop,
        vacation=vacation,
        emergency=emergency,
    )


def _event_rows(db: sqlite3.Connection) -> list[tuple[int, int, int, str]]:
    rows = db.execute(
        "SELECT goal_id, account_id, amount, op_date FROM goal_allocations "
        "WHERE deleted_at IS NULL ORDER BY id"
    )
    return [(r["goal_id"], r["account_id"], r["amount"], r["op_date"]) for r in rows]


def _options(html: str) -> list[str]:
    select = _html.resolve_one(html, ACCOUNT)
    return [" ".join(o.get_text().split()) for o in select.find_all("option")]


def _form(html: str) -> dict[str, str]:
    fields = dict(_html.submitted_fields(_html.form_of(html, FORM)))
    fields.pop("_csrf_token")
    return fields


def test_allocate_dialog_lists_asset_accounts_with_their_free_balance(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/{seeded['laptop']}/allocate", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _html.count(r.text, role("dialog", "set aside · New laptop")) == 1
    assert _options(r.text) == [
        "choose an account",
        "Cash · 500.00 PLN free",
        "Revolut · 1,400.00 EUR free",
        "mBank Savings · 3,800.00 PLN free",
    ]
    form = _html.form_of(r.text, FORM)
    assert form.get("action") == f"/goals/{seeded['laptop']}/allocate"
    assert _form(r.text) == {
        "account_id": "",
        "amount": "",
        "op_date": "2026-11-21",
    }
    assert "style=" not in r.text


def test_allocate_dialog_preselects_the_account_it_was_opened_for(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(
        f"/goals/{seeded['emergency']}/allocate?account_id={seeded['revolut']}", headers=HX
    )
    assert r.status_code == 200
    assert _form(r.text)["account_id"] == str(seeded["revolut"])
    assert _html.text_of(r.text, by_id("allocation-unit")) == "· EUR"


def test_live_line_for_a_eur_account_shows_the_converted_result(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(
        f"/goals/{seeded['emergency']}/allocate?account_id={seeded['revolut']}&amount=300.00",
        headers=HX,
    )
    assert r.status_code == 200
    assert _html.page_text(r.text).startswith(
        "→ Emergency fund becomes ≈ 15,790.00 of 20,000.00 · 300.00 EUR "
        "≈ 1,290.00 PLN at 4.30 today · 1,100.00 EUR stays free"
    )


def test_live_line_for_a_pln_account_has_no_conversion(client: TestClient, seeded: _Seed) -> None:
    r = client.get(
        f"/goals/{seeded['laptop']}/allocate?account_id={seeded['mbank']}&amount=1,000.00",
        headers=HX,
    )
    assert _html.page_text(r.text).startswith(
        "→ New laptop becomes 2,200.00 of 6,000.00 · 2,800.00 stays free"
    )


def test_live_line_is_empty_until_account_and_amount_parse(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/{seeded['laptop']}/allocate?account_id=&amount=", headers=HX)
    assert r.status_code == 200
    assert "→" not in _html.page_text(r.text)
    liability = client.get(
        f"/goals/{seeded['laptop']}/allocate?account_id={seeded['loan']}&amount=10", headers=HX
    )
    assert liability.status_code == 200
    assert "→" not in _html.page_text(liability.text)


def test_allocate_saves_the_event_in_the_account_currency(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    before = _event_rows(db)
    r = client.post(
        f"/goals/{seeded['emergency']}/allocate",
        data={"account_id": str(seeded["revolut"]), "amount": "300.00", "op_date": "2026-11-20"},
        headers=HX,
    )
    assert r.status_code == 200
    assert "today-stale" in r.headers["HX-Trigger"]
    assert _event_rows(db) == [
        *before,
        (seeded["emergency"], seeded["revolut"], 30_000, "2026-11-20"),
    ]
    assert "Set aside 300.00 EUR for Emergency fund from Revolut" in _html.page_text(r.text)


def test_amount_above_free_is_422_with_the_error_and_the_quick_fix(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    before = _event_rows(db)
    r = client.post(
        f"/goals/{seeded['laptop']}/allocate",
        data={"account_id": str(seeded["mbank"]), "amount": "10,000.00", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-amount-error": "▲ Only 3,800.00 PLN is free in mBank Savings."
    }
    # 4,800.00 is left to target, above the 3,800.00 free: the quick fix is the free balance
    quick = _html.resolve_one(r.text, QUICK)
    assert quick.get_text(strip=True) == "use 3,800.00 · all it has free"
    assert quick.get("hx-get") == (
        f"/goals/{seeded['laptop']}/allocate?account_id={seeded['mbank']}&use=3%2C800.00"
        "&op_date=2026-11-21"
    )
    assert not _html.resolve_one(r.text, SUBMIT_ALLOCATE).has_attr("disabled")
    assert _form(r.text)["amount"] == "10,000.00"
    assert _event_rows(db) == before


def test_quick_fix_is_what_is_left_to_target_when_that_is_below_free(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    # Gift needs 1,500.00 and holds 500.00: 1,000.00 is left, below the 3,800.00 free.
    small = _goal(db, "Gift", 150_000)
    _alloc(db, small, seeded["cash"], 50_000)
    db.commit()
    r = client.post(
        f"/goals/{small}/allocate",
        data={"account_id": str(seeded["mbank"]), "amount": "9,000.00", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert r.status_code == 422
    quick_text = _html.resolve_one(r.text, QUICK).get_text(strip=True)
    assert quick_text == "use 1,000.00 · what's left to target"


def test_quick_fix_link_reopens_the_dialog_with_the_amount_filled_and_submit_enabled(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(
        f"/goals/{seeded['laptop']}/allocate?account_id={seeded['mbank']}&use=3%2C800.00"
        "&op_date=2026-11-19",
        headers=HX,
    )
    assert r.status_code == 200
    assert _form(r.text) == {
        "account_id": str(seeded["mbank"]),
        "amount": "3,800.00",
        "op_date": "2026-11-19",
    }
    assert not _html.resolve_one(r.text, SUBMIT_ALLOCATE).has_attr("disabled")


def test_bad_amount_and_missing_account_show_visible_errors_and_save_nothing(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    before = _event_rows(db)
    no_account = client.post(
        f"/goals/{seeded['laptop']}/allocate",
        data={"account_id": "", "amount": "10", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert no_account.status_code == 422
    assert _html.error_lines(no_account.text) == {"field-account-error": "▲ Choose an account."}
    bad = client.post(
        f"/goals/{seeded['laptop']}/allocate",
        data={"account_id": str(seeded["mbank"]), "amount": "abc", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert bad.status_code == 422
    assert _html.error_lines(bad.text) == {"field-amount-error": "▲ Enter an amount."}
    assert _event_rows(db) == before


def test_release_dialog_lists_only_accounts_that_hold_money_for_the_goal(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/{seeded['vacation']}/release", headers=HX)
    assert r.status_code == 200
    assert _html.count(r.text, role("dialog", "release · Vacation")) == 1
    assert _options(r.text) == ["choose an account", "mBank Savings · 5,000.00 PLN held"]
    assert _html.form_of(r.text, FORM).get("action") == f"/goals/{seeded['vacation']}/release"
    assert _html.exists(r.text, SUBMIT_RELEASE)


def test_release_saves_a_negative_event(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    before = _event_rows(db)
    r = client.post(
        f"/goals/{seeded['vacation']}/release",
        data={"account_id": str(seeded["mbank"]), "amount": "1,300.00", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert r.status_code == 200
    assert "today-stale" in r.headers["HX-Trigger"]
    assert _event_rows(db) == [
        *before,
        (seeded["vacation"], seeded["mbank"], -130_000, "2026-11-21"),
    ]
    assert "Released 1,300.00 PLN from Vacation to mBank Savings" in _html.page_text(r.text)


def test_release_above_held_is_422_with_the_spec_error_and_quick_fix(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    before = _event_rows(db)
    r = client.post(
        f"/goals/{seeded['vacation']}/release",
        data={"account_id": str(seeded["mbank"]), "amount": "6,000.00", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-amount-error": "▲ Only 5,000.00 PLN is held for Vacation in mBank Savings."
    }
    assert _html.resolve_one(r.text, QUICK).get_text(strip=True) == ("use 5,000.00 · all it holds")
    assert not _html.resolve_one(r.text, SUBMIT_RELEASE).has_attr("disabled")
    assert _event_rows(db) == before


def test_another_users_goal_or_account_is_a_404_and_writes_nothing(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    foreign_goal = _goal(db, "Theirs", 100_000, user_id=OTHER_USER_ID)
    foreign_account = accounts_repo.create(
        db, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN", opening_balance=900_000)
    ).id
    db.commit()
    before = _event_rows(db)
    form = {"account_id": str(seeded["mbank"]), "amount": "10", "op_date": "2026-11-21"}
    for verb in ("allocate", "release"):
        assert client.get(f"/goals/{foreign_goal}/{verb}", headers=HX).status_code == 404
        assert (
            client.post(f"/goals/{foreign_goal}/{verb}", data=form, headers=HX).status_code == 404
        )
        theirs = {**form, "account_id": str(foreign_account)}
        assert (
            client.post(f"/goals/{seeded['laptop']}/{verb}", data=theirs, headers=HX).status_code
            == 404
        )
    preview = f"/goals/{seeded['laptop']}/allocate?account_id={foreign_account}&amount=10"
    assert client.get(preview, headers=HX).status_code == 404
    options = _options(client.get(f"/goals/{seeded['laptop']}/allocate", headers=HX).text)
    assert not any("Theirs" in o for o in options)
    assert _event_rows(db) == before


def test_after_an_over_limit_422_a_valid_amount_saves(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    before = _event_rows(db)
    over = client.post(
        f"/goals/{seeded['laptop']}/allocate",
        data={"account_id": str(seeded["mbank"]), "amount": "9,000.00", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert over.status_code == 422
    assert _event_rows(db) == before
    form = _form(over.text)
    assert form["account_id"] == str(seeded["mbank"])
    again = client.post(
        f"/goals/{seeded['laptop']}/allocate", data={**form, "amount": "3,800.00"}, headers=HX
    )
    assert again.status_code == 200
    assert _event_rows(db) == [
        *before,
        (seeded["laptop"], seeded["mbank"], 380_000, "2026-11-21"),
    ]


def test_release_live_line_shows_the_goal_and_the_account_after(
    client: TestClient, seeded: _Seed
) -> None:
    base = f"/goals/{seeded['vacation']}/release?account_id={seeded['mbank']}"
    r = client.get(f"{base}&amount=1,300.00", headers=HX)
    assert r.status_code == 200
    assert _html.page_text(r.text).startswith(
        "\u2192 Vacation becomes 3,700.00 of 8,000.00 \u00b7 mBank Savings free goes to 5,100.00"
    )
    empty = client.get(f"{base}&amount=", headers=HX)
    assert "\u2192" not in _html.page_text(empty.text)
    missing = client.get(f"/goals/{seeded['vacation']}/release?account_id=999&amount=1", headers=HX)
    assert missing.status_code == 404


def test_quick_fix_reopen_shows_the_result_line_for_the_filled_amount(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(
        f"/goals/{seeded['laptop']}/allocate?account_id={seeded['mbank']}&use=3%2C800.00",
        headers=HX,
    )
    assert _html.text_of(r.text, RESULT).startswith(
        "→ New laptop becomes 5,000.00 of 6,000.00 · 0.00 stays free"
    )


def test_422_rerender_shows_the_result_line_of_the_over_limit_amount(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.post(
        f"/goals/{seeded['laptop']}/allocate",
        data={"account_id": str(seeded["mbank"]), "amount": "10,000.00", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert r.status_code == 422
    assert _html.text_of(r.text, RESULT).startswith(
        "→ New laptop becomes 11,200.00 of 6,000.00 · more than is free"
    )


def test_amount_label_has_no_unit_until_an_account_is_chosen(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/{seeded['laptop']}/allocate", headers=HX)
    assert _html.text_of(r.text, by_id("allocation-unit")) == ""
    assert _html.text_of(r.text, by_id("allocation-result")) == ""


def test_release_preselects_the_only_account_that_holds_money(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/{seeded['vacation']}/release", headers=HX)
    assert _form(r.text)["account_id"] == str(seeded["mbank"])
    assert _html.text_of(r.text, by_id("allocation-unit")) == "· PLN"


def test_release_over_held_has_no_result_line_on_422_and_is_marked_in_the_live_preview(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    before = _event_rows(db)
    r = client.post(
        f"/goals/{seeded['vacation']}/release",
        data={"account_id": str(seeded["mbank"]), "amount": "99,999.00", "op_date": "2026-11-21"},
        headers=HX,
    )
    assert r.status_code == 422
    assert _html.text_of(r.text, RESULT) == ""
    assert _event_rows(db) == before
    live = client.get(
        f"/goals/{seeded['vacation']}/release?account_id={seeded['mbank']}&amount=99,999.00",
        headers=HX,
    )
    assert _html.page_text(live.text).startswith("\u2192 more than is held")
    assert "-" not in _html.page_text(live.text).split("\u00b7")[0]


def test_allocate_list_hides_an_account_with_negative_free_money(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    over = accounts_repo.create(
        db, USER, NewAccount(name="Overdrawn", currency="PLN", opening_balance=100_000)
    ).id
    _alloc(db, seeded["laptop"], over, 150_000)
    db.commit()
    r = client.get(f"/goals/{seeded['laptop']}/allocate", headers=HX)
    assert not any(o.startswith("Overdrawn") for o in _options(r.text))
    assert "mBank Savings \u00b7 3,800.00 PLN free" in _options(r.text)
