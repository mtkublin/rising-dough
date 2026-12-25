"""The optional starter category checklist in Settings, categories tab, (F1.6b, #772)."""

from __future__ import annotations

import json
import sqlite3

from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.services import starter_categories as svc
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04e import HX, USER_ID, audit_ops, fetch_all, make_category
from tests.ui_map import _html, settings as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db

ANCHOR_NOTE = "your periods start on its paydays · saves on change"
KEYS = ["salary", "rent", "groceries", "eating-out", "transport", "bills"]


def _own(settings: Settings, user_id: int = USER_ID) -> list[tuple[str, str]]:
    rows = fetch_all(
        settings,
        "SELECT name, direction FROM categories "
        "WHERE user_id = ? AND is_system = 0 AND deleted_at IS NULL ORDER BY id",
        (user_id,),
    )
    return [(r["name"], r["direction"]) for r in rows]


def _ticked(html: str) -> list[str]:
    return [
        str(el.get("value"))
        for el in _html.resolve(html, ui.starter_pick_any)
        if el.has_attr("checked")
    ]


def _form(fields: list[tuple[str, str]]) -> dict[str, list[str]]:
    """Form-encodable body with a repeated ``pick`` (a list of pairs would warn in httpx)."""
    body: dict[str, list[str]] = {}
    for name, value in fields:
        body.setdefault(name, []).append(value)
    return body


def _submitted(html: str) -> list[tuple[str, str]]:
    return _html.submitted_fields(_html.form_of(html, ui.starter_add))


# --- the two anchor labels --------------------------------------------------------------------


@covers("GET /settings")
def test_anchor_note_and_empty_option_read_the_final_copy(client: TestClient) -> None:
    r = client.get("/settings?tab=categories")
    assert ANCHOR_NOTE in _html.page_text(r.text)
    assert "each period starts on its next date" not in _html.page_text(r.text)
    option = _html.resolve_one(r.text, ui.anchor_calendar_option)
    assert (_html.accessible_name(option), option.get("value")) == ("calendar months", "")


# --- the offer --------------------------------------------------------------------------------


@covers("GET /settings")
def test_offer_shows_with_no_own_category_and_is_gone_with_one(
    client: TestClient, _migrated: Settings
) -> None:
    assert _html.exists(client.get("/settings?tab=categories").text, ui.starter_categories)
    make_category(_migrated)
    assert not _html.exists(client.get("/settings?tab=categories").text, ui.starter_categories)


@covers("GET /categories/starter")
def test_dialog_lists_the_set_with_bills_unticked_and_names_editable(client: TestClient) -> None:
    r = client.get("/categories/starter", headers=HX)
    assert r.status_code == 200
    assert [e.get("value") for e in _html.resolve(r.text, ui.starter_pick_any)] == KEYS
    assert _ticked(r.text) == KEYS[:5]
    fields = _submitted(r.text)
    assert fields == [
        ("pick", "salary"),
        ("name-salary", "Salary"),
        ("pick", "rent"),
        ("name-rent", "Rent"),
        ("pick", "groceries"),
        ("name-groceries", "Groceries"),
        ("pick", "eating-out"),
        ("name-eating-out", "Eating out"),
        ("pick", "transport"),
        ("name-transport", "Transport"),
        ("name-bills", "Bills"),
    ]


@covers("GET /categories/starter")
def test_dialog_is_409_once_an_own_category_exists(client: TestClient, _migrated: Settings) -> None:
    make_category(_migrated)
    r = client.get("/categories/starter", headers=HX)
    assert r.status_code == 409
    assert _html.text_of(r.text, ui.flash_error) == f"▲ {svc.ALREADY_HAVE_MESSAGE}"
    assert "toast" not in json.loads(r.headers["HX-Trigger"])
    assert r.headers["HX-Reswap"] == "none"
    trigger = json.loads(r.headers["HX-Trigger"])
    assert (trigger["dialog-close"], trigger["settings-categories-stale"]) == (True, True)


# --- the submit -------------------------------------------------------------------------------


@covers("POST /categories/starter")
def test_submit_creates_the_ticked_rows_with_audit_and_closes(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other') ON CONFLICT(id) DO NOTHING")
    db.commit()
    fields = _submitted(client.get("/categories/starter", headers=HX).text)
    r = client.post("/categories/starter", data=_form(fields), headers=HX)
    assert r.status_code == 200
    assert json.loads(r.headers["HX-Trigger"]) == {
        "budget-stale": True,
        "settings-categories-stale": True,
        "starter-changed": True,
    }
    assert "Starter categories added" in _html.page_text(r.text)
    assert _own(_migrated) == [
        ("Salary", "income"),
        ("Rent", "expense"),
        ("Groceries", "expense"),
        ("Eating out", "expense"),
        ("Transport", "expense"),
    ]
    created_ids = [
        r_["id"]
        for r_ in fetch_all(
            _migrated,
            "SELECT id FROM categories WHERE user_id = ? AND is_system = 0 ORDER BY id",
            (USER_ID,),
        )
    ]
    audited = [i for op, i in audit_ops(_migrated, "category") if op == "create"]
    assert [i for i in audited if i in created_ids] == created_ids
    assert _own(_migrated, 2) == []


@covers("POST /categories/starter")
def test_edited_names_are_created_and_unticked_rows_are_not(
    client: TestClient, _migrated: Settings
) -> None:
    data = [("pick", "salary"), ("name-salary", "Wages"), ("name-rent", "Rent")]
    r = client.post("/categories/starter", data=_form(data), headers=HX)
    assert r.status_code == 200
    assert _own(_migrated) == [("Wages", "income")]


@covers("POST /categories/starter")
def test_unticking_everything_is_a_visible_error_and_creates_nothing(
    client: TestClient, _migrated: Settings
) -> None:
    r = client.post("/categories/starter", data=_form([("name-rent", "Rent")]), headers=HX)
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {"field-picks-error": "▲ Tick at least one category"}
    assert _own(_migrated) == []


@covers("POST /categories/starter")
def test_a_bad_name_shows_under_its_row_keeps_the_edits_and_creates_nothing(
    client: TestClient, _migrated: Settings
) -> None:
    data = [("pick", "salary"), ("name-salary", "Wages"), ("pick", "rent"), ("name-rent", " ")]
    r = client.post("/categories/starter", data=_form(data), headers=HX)
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {"field-name-rent-error": "▲ Name is required"}
    assert ("name-salary", "Wages") in _submitted(r.text)
    assert _own(_migrated) == []


@covers("POST /categories/starter")
def test_resubmit_is_a_409_and_creates_no_duplicates(
    client: TestClient, _migrated: Settings
) -> None:
    data = [("pick", "salary"), ("name-salary", "Salary")]
    assert client.post("/categories/starter", data=_form(data), headers=HX).status_code == 200
    again = client.post("/categories/starter", data=_form(data), headers=HX)
    assert again.status_code == 409
    assert json.loads(again.headers["HX-Trigger"])["dialog-close"] is True
    assert _html.text_of(again.text, ui.flash_error) == f"▲ {svc.ALREADY_HAVE_MESSAGE}"
    assert "toast" not in json.loads(again.headers["HX-Trigger"])
    assert _own(_migrated) == [("Salary", "income")]


@covers("POST /categories/starter")
def test_created_rows_are_ordinary_categories_renamable_and_deletable(
    client: TestClient, _migrated: Settings
) -> None:
    client.post(
        "/categories/starter", data=_form([("pick", "rent"), ("name-rent", "Rent")]), headers=HX
    )
    rent = fetch_all(_migrated, "SELECT id FROM categories WHERE name = 'Rent'")[0]["id"]
    assert client.post(f"/categories/{rent}", data={"name": "Flat"}, headers=HX).status_code == 200
    assert _own(_migrated) == [("Flat", "expense")]
    assert client.post(f"/categories/{rent}/delete", headers=HX).status_code == 200
    assert _own(_migrated) == []


@covers("GET /categories/starter")
def test_each_tick_is_named_by_its_own_name_field(client: TestClient) -> None:
    r = client.get("/categories/starter", headers=HX)
    ticks = _html.resolve(r.text, ui.starter_pick_any)
    assert [t.get("aria-labelledby") for t in ticks] == [
        "starter-name-salary",
        "starter-name-rent",
        "starter-name-groceries",
        "starter-name-eating-out",
        "starter-name-transport",
        "starter-name-bills",
    ]
    assert _html.exists(r.text, ui.starter_name_field("starter-name-eating-out"))


@covers("POST /categories/starter")
def test_untick_all_error_is_an_alert_that_takes_focus(client: TestClient) -> None:
    r = client.post("/categories/starter", data=_form([("name-rent", "Rent")]), headers=HX)
    err = _html.resolve_one(r.text, ui.starter_picks_error)
    assert (err.get("role"), err.get("tabindex"), err.has_attr("autofocus")) == (
        "alert",
        "-1",
        True,
    )


@covers("GET /settings")
def test_offer_refetches_itself_so_it_vanishes_when_stale(client: TestClient) -> None:
    r = client.get("/settings?tab=categories")
    offer = _html.resolve_one(r.text, ui.starter_offer)
    assert offer.get("hx-trigger") == "settings-categories-stale from:body"
    assert (offer.get("hx-select"), offer.get("hx-swap")) == ("#starter-offer", "outerHTML")
