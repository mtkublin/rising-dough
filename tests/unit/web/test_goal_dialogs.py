"""New and edit goal dialogs (T-GS06e, ADR-0048, ADR-0107): the real ``goal-form.html``.

Rendered through the app (the template, the routes and ``web.goal_forms`` together); bodies are
read only through ``tests.ui_map``. The suite clock is 2026-11-21, so a net-worth deadline of
2032-01-31 is past the 60-month window.
"""

from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.category_colors import FORM_SWATCH_NAMES
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import accounts as accounts_repo, goals as goals_repo
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html, goals as ui
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # dates are relative to 2026-11-21

FORM = by_id("goal-form")
KIND_RADIOS = role("radio", "envelope")
SWATCHES = role("radio", "Colour", exact=False)


def _goal(
    db: sqlite3.Connection,
    name: str = "Vacation",
    *,
    kind: GoalKind = GoalKind.ENVELOPE,
    color: str | None = None,
    user_id: int = 1,
) -> int:
    goal = goals_repo.insert_goal(
        db,
        user_id,
        NewGoal(
            kind=kind,
            name=name,
            target_amount=600_000,
            currency="PLN",
            deadline=None,
            color=color,
        ),
    )
    db.commit()
    return goal.id


def _allocate(db: sqlite3.Connection, goal_id: int) -> None:
    account = accounts_repo.create(
        db, 1, NewAccount(name="Main", currency="PLN", opening_balance=500_000)
    )
    db.execute(
        "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount) "
        "VALUES (1, ?, ?, '2026-11-01', 150000)",
        (goal_id, account.id),
    )
    db.commit()


def _goal_rows(db: sqlite3.Connection) -> list[tuple[str, str, int, str | None]]:
    rows = db.execute("SELECT kind, name, target_amount, deadline FROM goals ORDER BY id")
    return [(r["kind"], r["name"], r["target_amount"], r["deadline"]) for r in rows]


def _checked_swatches(html: str) -> list[str]:
    return [
        str(el.get("value"))
        for el in _html.resolve(html, SWATCHES)
        if el.has_attr("checked") and str(el.get("value"))
    ]


def test_new_dialog_has_the_spec_fields_and_the_category_presets(client: TestClient) -> None:
    r = client.get("/goals/new", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _html.count(r.text, ui.new_dialog) == 1
    for field in (ui.name, ui.target, ui.currency, ui.deadline, ui.colour, ui.note):
        assert _html.count(r.text, field) == 1
    presets = [
        str(el.find_parent("label")["data-color"])  # type: ignore[index]  # Tag.find_parent label
        for el in _html.resolve(r.text, SWATCHES)
        if str(el.get("value"))
    ]
    assert presets == list(FORM_SWATCH_NAMES)
    assert "style=" not in r.text
    fields = dict(_html.submitted_fields(_html.form_of(r.text, FORM)))
    assert (fields["kind"], fields["currency"], fields["color"]) == ("envelope", "PLN", "")


def test_net_worth_deadline_past_the_window_is_422_with_a_visible_error_and_no_row(
    client: TestClient, db: sqlite3.Connection
) -> None:
    r = client.post(
        "/goals",
        data={
            "kind": "net_worth",
            "name": "100k net worth",
            "target_amount": "100000.00",
            "currency": "PLN",
            "deadline": "2032-01-31",
            "color": "purple",
            "note": "",
        },
        headers=HX,
    )
    assert r.status_code == 422
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _html.error_lines(r.text) == {
        "field-deadline-error": "▲ Deadline is at most 60 months away"
    }
    fields = dict(_html.submitted_fields(_html.form_of(r.text, FORM)))
    assert (fields["kind"], fields["name"], fields["deadline"], fields["color"]) == (
        "net_worth",
        "100k net worth",
        "2032-01-31",
        "purple",
    )
    assert _checked_swatches(r.text) == ["purple"]
    assert _goal_rows(db) == []


def test_edit_dialog_prefills_target_and_keeps_the_goals_own_preset(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid = _goal(db, color="teal")
    r = client.get(f"/goals/{gid}/edit", headers=HX)
    assert r.status_code == 200
    form = _html.form_of(r.text, FORM)
    assert form.get("action") == f"/goals/{gid}"
    fields = dict(_html.submitted_fields(form))
    assert (fields["name"], fields["target_amount"], fields["color"]) == (
        "Vacation",
        "6,000.00",
        "teal",
    )
    assert _checked_swatches(r.text) == ["teal"]


def test_edit_with_money_set_aside_shows_the_kind_read_only_and_rejects_a_changed_kind(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid = _goal(db)
    _allocate(db, gid)
    page = client.get(f"/goals/{gid}/edit", headers=HX)
    assert _html.count(page.text, KIND_RADIOS) == 0
    assert "fixed once money is set aside" in _html.page_text(page.text)

    r = client.post(
        f"/goals/{gid}",
        data={
            "kind": "net_worth",
            "name": "Vacation",
            "target_amount": "6,000.00",
            "deadline": "",
            "color": "",
            "note": "",
        },
        headers=HX,
    )
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-kind-error": "▲ Kind cannot be changed once money is set aside"
    }
    assert _goal_rows(db) == [("envelope", "Vacation", 600_000, None)]


def test_edit_save_is_a_200_and_updates_only_the_callers_goal(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid = _goal(db)
    seed_other_user(_migrated)
    foreign = _goal(db, "Vacation", user_id=OTHER_USER_ID)
    r = client.post(
        f"/goals/{gid}",
        data={
            "kind": "envelope",
            "name": "Trip",
            "target_amount": "7,000.50",
            "deadline": "",
            "color": "sky",
            "note": "",
        },
        headers=HX,
    )
    assert r.status_code == 200
    rows = {
        r["id"]: (r["name"], r["target_amount"], r["color"])
        for r in db.execute("SELECT id, name, target_amount, color FROM goals")
    }
    assert rows == {gid: ("Trip", 700_050, "sky"), foreign: ("Vacation", 600_000, None)}
    assert client.get(f"/goals/{foreign}/edit", headers=HX).status_code == 404


def _asset(db: sqlite3.Connection, opening: int = 7_140_000) -> None:
    accounts_repo.create(db, 1, NewAccount(name="Main", currency="PLN", opening_balance=opening))
    db.commit()


def _net_worth_form(**over: str) -> dict[str, str]:
    base = {
        "kind": "net_worth",
        "name": "100k net worth",
        "target_amount": "100000.00",
        "currency": "EUR",
        "deadline": "2027-06-30",
        "color": "",
        "note": "",
    }
    return base | over


def test_net_worth_target_at_or_below_today_is_422_with_the_boards_copy_and_no_row(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _asset(db)  # net worth today: 71,400.00 PLN
    r = client.post("/goals", data=_net_worth_form(target_amount="60,000.00"), headers=HX)
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-target_amount-error": (
            "\u25b2 You're already past 60,000.00. Pick a target above 71,400.00."
        )
    }
    assert _goal_rows(db) == []
    equal = client.post("/goals", data=_net_worth_form(target_amount="71400.00"), headers=HX)
    assert equal.status_code == 422
    assert _goal_rows(db) == []


def test_net_worth_target_above_today_saves_in_the_base_currency(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _asset(db)
    r = client.post("/goals", data=_net_worth_form(target_amount="71400.01"), headers=HX)
    assert r.status_code == 200
    rows = db.execute("SELECT kind, currency, target_amount FROM goals").fetchall()
    assert [tuple(row) for row in rows] == [("net_worth", "PLN", 7_140_001)]


def test_new_dialog_shows_todays_net_worth_on_the_net_worth_card(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _asset(db)
    r = client.get("/goals/new", headers=HX)
    assert "Follow everything you own minus what you owe. Today: 71,400.00." in _html.page_text(
        r.text
    )


def test_a_parse_error_does_not_hide_a_service_error(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _goal(db, "Vacation")
    r = client.post(
        "/goals",
        data={
            "kind": "envelope",
            "name": "vacation",
            "target_amount": "abc",
            "currency": "PLN",
            "deadline": "",
            "color": "",
            "note": "",
        },
        headers=HX,
    )
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-name-error": "\u25b2 You already have a goal with this name",
        "field-target_amount-error": "\u25b2 Enter a target amount",
    }
    assert len(_goal_rows(db)) == 1
