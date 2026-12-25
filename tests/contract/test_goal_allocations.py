"""Goal allocation routes: status, DB rows, audit, 404/422/403 (T-GS05b, ADR-0106, ADR-0152).

The dialog templates are real; ``stubbed`` is the app client behind the real loader (no stand-ins
are left). The route contract (status, headers, DB effects) is pinned here. Bodies are read only
through ``tests.ui_map`` locators.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from jinja2 import ChoiceLoader, DictLoader

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import accounts as accounts_repo, goals as goals_repo
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX, audit_ops
from tests.ui_map import _html, accounts as accounts_ui
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

# Every dialog template landed (goal-allocation-edit with T-GS28): no stubs are left, so the
# fixture serves the real templates and only keeps the tests' name for the client.
_STUBS: dict[str, str] = {}
VALUES_AMOUNT = by_id("field-amount")
VALUES_DATE = by_id("field-op_date")
FORM = by_id("allocation-form")
ACCOUNT_SELECT = by_id("field-account")


@pytest.fixture
def stubbed(client: TestClient) -> Iterator[TestClient]:
    env = client.app.state.jinja_env  # type: ignore[attr-defined]  # Starlette app.state is untyped
    original = env.loader
    env.loader = ChoiceLoader([original, DictLoader(_STUBS)])
    try:
        yield client
    finally:
        env.loader = original


def _goal(db: sqlite3.Connection, name: str = "Vacation", *, user_id: int = 1) -> int:
    goal = goals_repo.insert_goal(
        db,
        user_id,
        NewGoal(kind=GoalKind.ENVELOPE, name=name, target_amount=800_000, currency="PLN"),
    )
    db.commit()
    return goal.id


def _account(
    db: sqlite3.Connection,
    name: str = "Revolut",
    opening: int = 140_000,
    *,
    currency: str = "EUR",
    liability: bool = False,
    user_id: int = 1,
) -> int:
    account = accounts_repo.create(
        db,
        user_id,
        NewAccount(name=name, currency=currency, opening_balance=opening, is_liability=liability),
    )
    db.commit()
    return account.id


def _rows(db: sqlite3.Connection) -> list[tuple[int, int, int, str]]:
    rows = db.execute(
        "SELECT goal_id, account_id, amount, op_date FROM goal_allocations "
        "WHERE deleted_at IS NULL ORDER BY id"
    ).fetchall()
    return [(r["goal_id"], r["account_id"], r["amount"], r["op_date"]) for r in rows]


def _count(db: sqlite3.Connection) -> int:
    return int(db.execute("SELECT count(*) FROM goal_allocations").fetchone()[0])


def _triggers(response: object) -> dict[str, object]:
    raw = response.headers.get("HX-Trigger")  # type: ignore[attr-defined]  # httpx Response
    return json.loads(raw) if raw else {}


def _submitted(html: str) -> dict[str, str]:
    """Name/value pairs of the rendered allocate or release form, without the CSRF token."""
    fields = dict(_html.submitted_fields(_html.form_of(html, FORM)))
    fields.pop("_csrf_token")
    return fields


def _form(account_id: int, amount: str, op_date: str = "2026-12-01") -> dict[str, str]:
    return {"account_id": str(account_id), "amount": amount, "op_date": op_date}


def _seed_foreign_allocation(db: sqlite3.Connection, settings: Settings) -> None:
    seed_other_user(settings)
    goal = _goal(db, "Foreign", user_id=OTHER_USER_ID)
    acct = _account(db, "Theirs", 900_000, user_id=OTHER_USER_ID)
    db.execute(
        "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount) "
        "VALUES (?, ?, ?, '2026-12-01', 500)",
        (OTHER_USER_ID, goal, acct),
    )
    db.commit()


# --- allocate ----------------------------------------------------------------------------------


@covers("GET /goals/{goal_id}/allocate")
def test_allocate_dialog_lists_asset_accounts_with_their_free_balance(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    gid = _goal(db)
    _account(db, "Revolut", 140_000)
    _account(db, "Card", 50_000, liability=True)
    r = stubbed.get(f"/goals/{gid}/allocate", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    options = _html.resolve_one(r.text, ACCOUNT_SELECT).find_all("option")
    assert [" ".join(o.get_text().split()) for o in options] == [
        "choose an account",
        "Revolut \u00b7 1,400.00 EUR free",
    ]
    assert _html.form_of(r.text, FORM).get("action") == f"/goals/{gid}/allocate"
    assert _html.exists(r.text, role("dialog", "set aside \u00b7 Vacation"))


@covers("POST /goals/{goal_id}/allocate")
def test_allocate_writes_one_positive_row_in_account_currency_and_audits_it(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db)
    r = stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "300.00"), headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Reswap"] == "none"
    assert _triggers(r) == {"today-stale": True, "starter-changed": True}
    assert _rows(db) == [(gid, acct, 30_000, "2026-12-01")]
    assert audit_ops(_migrated, "goal_allocation") == [("create", 1)]


@covers("POST /goals/{goal_id}/allocate")
def test_allocate_above_free_is_422_with_the_free_amount_and_writes_nothing(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db, "Revolut", 140_000)
    r = stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "1500.00"), headers=HX)
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-amount-error": "\u25b2 Only 1,400.00 EUR is free in Revolut."
    }
    assert _submitted(r.text)["amount"] == "1500.00"
    assert _count(db) == 0
    assert audit_ops(_migrated, "goal_allocation") == []


@covers("POST /goals/{goal_id}/allocate")
def test_allocate_from_a_liability_is_422(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, card = _goal(db), _account(db, "Card", 50_000, liability=True)
    r = stubbed.post(f"/goals/{gid}/allocate", data=_form(card, "10.00"), headers=HX)
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-account-error": "\u25b2 Money can only be set aside from asset accounts."
    }
    assert _count(db) == 0
    assert audit_ops(_migrated, "goal_allocation") == []


@covers("POST /goals/{goal_id}/allocate")
@pytest.mark.parametrize(
    ("amount", "op_date", "message"),
    [
        ("", "2026-12-01", "Enter an amount"),
        ("0", "2026-12-01", "Amount must be greater than zero"),
        ("10.00", "yesterday", "Enter a date as YYYY-MM-DD"),
    ],
)
def test_allocate_with_bad_input_is_422_and_keeps_the_values(
    stubbed: TestClient, db: sqlite3.Connection, amount: str, op_date: str, message: str
) -> None:
    gid, acct = _goal(db), _account(db)
    r = stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, amount, op_date), headers=HX)
    assert r.status_code == 422
    assert list(_html.error_lines(r.text).values()) == [f"\u25b2 {message}."]
    assert _submitted(r.text)["amount"] == amount
    assert _count(db) == 0


@covers("POST /goals/{goal_id}/allocate")
def test_allocate_without_an_account_is_422(stubbed: TestClient, db: sqlite3.Connection) -> None:
    gid = _goal(db)
    r = stubbed.post(f"/goals/{gid}/allocate", data={"amount": "1.00"}, headers=HX)
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {"field-account-error": "\u25b2 Choose an account."}
    assert _count(db) == 0


@covers("GET /goals/{goal_id}/allocate", "POST /goals/{goal_id}/allocate")
def test_allocate_with_another_users_goal_or_account_is_404(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    mine, acct = _goal(db), _account(db)
    foreign_goal = _goal(db, "Foreign", user_id=OTHER_USER_ID)
    foreign_acct = _account(db, "Theirs", 900_000, user_id=OTHER_USER_ID)
    assert stubbed.get(f"/goals/{foreign_goal}/allocate", headers=HX).status_code == 404
    post_goal = stubbed.post(f"/goals/{foreign_goal}/allocate", data=_form(acct, "1"), headers=HX)
    post_acct = stubbed.post(f"/goals/{mine}/allocate", data=_form(foreign_acct, "1"), headers=HX)
    assert (post_goal.status_code, post_acct.status_code) == (404, 404)
    assert _count(db) == 0
    assert audit_ops(_migrated, "goal_allocation") == []


# --- live preview ------------------------------------------------------------------------------


@covers("GET /goals/{goal_id}/allocate")
def test_preview_returns_the_service_values_and_writes_nothing(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db, "Revolut", 140_000, currency="PLN")
    r = stubbed.get(f"/goals/{gid}/allocate?account_id={acct}&amount=300.00", headers=HX)
    assert r.status_code == 200
    assert _html.page_text(r.text).startswith(
        "\u2192 Vacation becomes 300.00 of 8,000.00 \u00b7 1,100.00 stays free"
    )
    assert _count(db) == 0
    assert audit_ops(_migrated, "goal_allocation") == []


@covers("GET /goals/{goal_id}/allocate")
def test_preview_without_a_parsable_amount_is_an_empty_line(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    gid, acct = _goal(db), _account(db)
    r = stubbed.get(f"/goals/{gid}/allocate?account_id={acct}&amount=", headers=HX)
    assert r.status_code == 200
    assert "\u2192" not in _html.page_text(r.text)


@covers("GET /goals/{goal_id}/allocate")
def test_preview_with_another_users_account_is_404(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    gid = _goal(db)
    foreign = _account(db, "Theirs", 900_000, user_id=OTHER_USER_ID)
    r = stubbed.get(f"/goals/{gid}/allocate?account_id={foreign}&amount=1.00", headers=HX)
    assert r.status_code == 404


# --- release -----------------------------------------------------------------------------------


@covers("GET /goals/{goal_id}/release")
def test_release_dialog_renders_the_goal(stubbed: TestClient, db: sqlite3.Connection) -> None:
    gid = _goal(db)
    _account(db)
    r = stubbed.get(f"/goals/{gid}/release", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _html.exists(r.text, role("dialog", "release \u00b7 Vacation"))


@covers("POST /goals/{goal_id}/allocate", "POST /goals/{goal_id}/release")
def test_release_writes_a_negative_row_and_audits_it(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "300.00"), headers=HX)
    r = stubbed.post(f"/goals/{gid}/release", data=_form(acct, "100.00", "2026-12-02"), headers=HX)
    assert r.status_code == 200
    assert _rows(db) == [(gid, acct, 30_000, "2026-12-01"), (gid, acct, -10_000, "2026-12-02")]
    assert audit_ops(_migrated, "goal_allocation") == [("create", 1), ("create", 2)]


@covers("POST /goals/{goal_id}/allocate", "POST /goals/{goal_id}/release")
def test_release_above_the_allocation_is_422_and_writes_nothing(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "300.00"), headers=HX)
    r = stubbed.post(f"/goals/{gid}/release", data=_form(acct, "300.01"), headers=HX)
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-amount-error": "\u25b2 Only 300.00 EUR is held for Vacation in Revolut."
    }
    assert _rows(db) == [(gid, acct, 30_000, "2026-12-01")]
    assert audit_ops(_migrated, "goal_allocation") == [("create", 1)]


@covers("GET /goals/{goal_id}/release", "POST /goals/{goal_id}/release")
def test_release_with_another_users_goal_is_404(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    acct = _account(db)
    foreign = _goal(db, "Foreign", user_id=OTHER_USER_ID)
    assert stubbed.get(f"/goals/{foreign}/release", headers=HX).status_code == 404
    r = stubbed.post(f"/goals/{foreign}/release", data=_form(acct, "1"), headers=HX)
    assert r.status_code == 404
    assert _count(db) == 0


# --- edit --------------------------------------------------------------------------------------


@covers("GET /goals/allocations/{allocation_id}/edit")
def test_edit_dialog_carries_the_row_values_and_the_limit(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    gid, acct = _goal(db), _account(db, "Revolut", 140_000)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "300.00"), headers=HX)
    r = stubbed.get("/goals/allocations/1/edit", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _html.resolve_one(r.text, VALUES_AMOUNT).get("value") == "300.00"
    assert _html.resolve_one(r.text, VALUES_DATE).get("value") == "2026-12-01"
    assert "1,400.00 free with this row" in _html.page_text(r.text)


@covers("POST /goals/allocations/{allocation_id}/edit")
def test_edit_changes_amount_and_date_and_audits_the_update(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "300.00"), headers=HX)
    r = stubbed.post(
        "/goals/allocations/1/edit", data={"amount": "400.00", "op_date": "2026-11-14"}, headers=HX
    )
    assert r.status_code == 200
    assert r.headers["HX-Reswap"] == "none"
    assert _triggers(r) == {"today-stale": True, "starter-changed": True}
    assert _rows(db) == [(gid, acct, 40_000, "2026-11-14")]
    assert audit_ops(_migrated, "goal_allocation") == [("create", 1), ("update", 1)]


@covers("POST /goals/allocations/{allocation_id}/edit")
def test_edit_above_free_is_422_and_changes_nothing(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db, "Revolut", 140_000)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "300.00"), headers=HX)
    r = stubbed.post(
        "/goals/allocations/1/edit", data={"amount": "1400.01", "op_date": "2026-12-01"}, headers=HX
    )
    assert r.status_code == 422
    assert "Only 1,400.00 EUR is free in Revolut" in r.text
    assert _rows(db) == [(gid, acct, 30_000, "2026-12-01")]
    assert audit_ops(_migrated, "goal_allocation") == [("create", 1)]


@covers(
    "GET /goals/allocations/{allocation_id}/edit", "POST /goals/allocations/{allocation_id}/edit"
)
def test_edit_of_another_users_allocation_is_404(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _seed_foreign_allocation(db, _migrated)
    assert stubbed.get("/goals/allocations/1/edit", headers=HX).status_code == 404
    r = stubbed.post(
        "/goals/allocations/1/edit", data={"amount": "9.00", "op_date": "2026-12-01"}, headers=HX
    )
    assert r.status_code == 404
    amount = db.execute("SELECT amount FROM goal_allocations WHERE id = 1").fetchone()[0]
    assert (amount, _count(db)) == (500, 1)


# --- delete ------------------------------------------------------------------------------------


@covers("POST /goals/allocations/{allocation_id}/delete")
def test_delete_soft_deletes_the_row_audits_it_and_toasts(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "400.00"), headers=HX)
    r = stubbed.post("/goals/allocations/1/delete", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Reswap"] == "none"
    trig = _triggers(r)
    assert trig["today-stale"] is True
    toast = trig["toast"]
    assert isinstance(toast, dict)
    assert toast["message"] == "Allocation deleted · +400.00 EUR, Revolut."
    assert _rows(db) == []
    assert db.execute("SELECT deleted_at FROM goal_allocations WHERE id = 1").fetchone()[0]
    assert audit_ops(_migrated, "goal_allocation") == [("create", 1), ("delete", 1)]


@covers("POST /goals/allocations/{allocation_id}/delete")
def test_delete_of_another_users_allocation_is_404(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _seed_foreign_allocation(db, _migrated)
    assert stubbed.post("/goals/allocations/1/delete", headers=HX).status_code == 404
    assert len(_rows(db)) == 1


@covers("POST /goals/allocations/{allocation_id}/restore")
def test_undo_restores_the_row_and_audits_undelete(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "400.00"), headers=HX)
    stubbed.post("/goals/allocations/1/delete", headers=HX)
    r = stubbed.post("/goals/allocations/1/restore", headers=HX)
    assert r.status_code == 204
    assert _triggers(r)["today-stale"] is True
    assert _rows(db) == [(gid, acct, 40_000, "2026-12-01")]
    assert audit_ops(_migrated, "goal_allocation") == [
        ("create", 1),
        ("delete", 1),
        ("undelete", 1),
    ]


@covers("POST /goals/allocations/{allocation_id}/restore")
def test_undo_that_no_longer_fits_is_422_and_stays_deleted(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid, acct = _goal(db), _account(db, "Revolut", 140_000)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "1000.00"), headers=HX)
    stubbed.post("/goals/allocations/1/delete", headers=HX)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "1000.00"), headers=HX)
    r = stubbed.post("/goals/allocations/1/restore", headers=HX)
    assert r.status_code == 422
    assert [row[2] for row in _rows(db)] == [100_000]
    assert audit_ops(_migrated, "goal_allocation")[-1] == ("create", 2)


@covers("POST /goals/allocations/{allocation_id}/restore")
def test_undo_of_another_users_allocation_is_404(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _seed_foreign_allocation(db, _migrated)
    db.execute("UPDATE goal_allocations SET deleted_at = '2026-12-01 00:00:00' WHERE id = 1")
    db.commit()
    assert stubbed.post("/goals/allocations/1/restore", headers=HX).status_code == 404
    assert db.execute("SELECT deleted_at FROM goal_allocations WHERE id = 1").fetchone()[0]


# --- unarchive toast ---------------------------------------------------------------------------


@covers("POST /goals/{goal_id}/unarchive")
def test_unarchive_toast_links_to_the_allocate_dialog(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    gid = _goal(db)
    db.execute("UPDATE goals SET archived_at = '2026-01-01 00:00:00' WHERE id = ?", (gid,))
    db.commit()
    r = stubbed.post(f"/goals/{gid}/unarchive", headers=HX)
    toast = _triggers(r)["toast"]
    assert isinstance(toast, dict)
    assert (toast["action_url"], toast["action_label"]) == (f"/goals/{gid}/allocate", "set aside")


# --- auth and CSRF -----------------------------------------------------------------------------

_GETS = ("/goals/1/allocate", "/goals/1/release", "/goals/allocations/1/edit")
_POSTS = (
    "/goals/1/allocate",
    "/goals/1/release",
    "/goals/allocations/1/edit",
    "/goals/allocations/1/delete",
    "/goals/allocations/1/restore",
)


@covers(
    "GET /goals/{goal_id}/allocate",
    "GET /goals/{goal_id}/release",
    "GET /goals/allocations/{allocation_id}/edit",
)
@pytest.mark.parametrize("path", _GETS)
def test_anonymous_get_goes_to_login(anon_client: TestClient, path: str) -> None:
    r = anon_client.get(path, follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("/auth/login")


@covers(
    "POST /goals/{goal_id}/allocate",
    "POST /goals/{goal_id}/release",
    "POST /goals/allocations/{allocation_id}/edit",
    "POST /goals/allocations/{allocation_id}/delete",
    "POST /goals/allocations/{allocation_id}/restore",
)
@pytest.mark.parametrize("path", _POSTS)
def test_anonymous_post_goes_to_login(anon_client: TestClient, path: str) -> None:
    r = anon_client.post(path, data=_form(1, "1.00"), follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("/auth/login")


@covers(
    "POST /goals/{goal_id}/allocate",
    "POST /goals/{goal_id}/release",
    "POST /goals/allocations/{allocation_id}/edit",
    "POST /goals/allocations/{allocation_id}/delete",
    "POST /goals/allocations/{allocation_id}/restore",
)
@pytest.mark.parametrize("path", _POSTS)
def test_post_without_csrf_token_is_403_and_changes_nothing(
    raw_client: TestClient, db: sqlite3.Connection, _migrated: Settings, path: str
) -> None:
    gid, acct = _goal(db), _account(db)
    r = raw_client.post(path.replace("goals/1", f"goals/{gid}"), data=_form(acct, "10.00"))
    assert r.status_code == 403
    assert _count(db) == 0
    assert audit_ops(_migrated, "goal_allocation") == []


@covers("GET /accounts", "GET /goals/{goal_id}")
def test_set_aside_labels_on_accounts_and_goal_detail(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    gid, acct = _goal(db), _account(db, "Revolut", 140_000)
    stubbed.post(f"/goals/{gid}/allocate", data=_form(acct, "300.00"), headers=HX)
    accounts_page = stubbed.get("/accounts").text
    assert _html.exists(accounts_page, accounts_ui.aside_column)
    assert (
        _html.text_of(accounts_page, accounts_ui.aside_cell(acct))
        == "300.00 set aside · 1,100.00 free Vacation"
    )
    detail = stubbed.get(f"/goals/{gid}").text
    for control in (
        role("link", "[ set aside ]"),
        role("link", "release", exact=True),
        role("link", "edit", exact=True),
    ):
        assert _html.exists(detail, control)
    assert not _html.exists(detail, role("link", "[ allocate ]"))
    assert _html.exists(detail, role("heading", "History"))
