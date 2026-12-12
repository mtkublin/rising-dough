"""Goal routes: status, HX headers, CSRF, auth, validation, DB, audit (T-GS05, ADR-0106, ADR-0152).

The templates belong to later UI items (T-GS06c..g). Until they land, ``stubbed`` serves minimal
stand-ins for exactly those template names behind the real loader (a real template wins), so the
route contract (status, headers, view-model keys, DB effects) is pinned now. Bodies are read only
through ``tests.ui_map`` locators.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from jinja2 import ChoiceLoader, DictLoader

from budget_planner.config import Settings
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import goals as goals_repo
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX, audit_ops
from tests.ui_map import _html, goals as goals_map
from tests.ui_map.locator import Locator, by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

# Each entry MUST be deleted by the UI item that lands the real template (T-GS06c pages/plan/goals,
# T-GS06d pages/goals/detail, T-GS06e goal-form, T-GS06g goal-archive and goal-delete), so a
# missing template can never hide behind a stub.
_STUBS = {
    "pages/goals/detail.html": '<p id="stub-name">{{ detail.view.goal.name }}</p>',
    "fragments/dialogs/goal-form.html": (
        '<p id="stub-goal-id">{{ goal_id }}</p>'
        '<p id="stub-values-name">{{ values.name|default("") }}</p>'
        '<p id="stub-values-kind">{{ values.kind|default("") }}</p>'
        '<p id="stub-values-currency">{{ values.currency|default("") }}</p>'
        "{% for n, label, msg in field_errors|default([]) %}"
        '<p id="goal-error-{{ n }}">{{ label }}: {{ msg }}</p>{% endfor %}'
    ),
    "fragments/dialogs/goal-archive.html": '<p id="stub-name">{{ detail.view.goal.name }}</p>',
    "fragments/dialogs/goal-delete.html": '<p id="stub-name">{{ detail.view.goal.name }}</p>',
}
STUB_NAME = by_id("stub-name")
STUB_GOAL_ID = by_id("stub-goal-id")
STUB_VALUES_NAME = by_id("stub-values-name")
STUB_VALUES_KIND = by_id("stub-values-kind")
STUB_VALUES_CCY = by_id("stub-values-currency")
FAR_DATE = "2099-01-01"


def _error(field: str) -> Locator:
    return by_id(f"goal-error-{field}")


@pytest.fixture
def stubbed(client: TestClient) -> Iterator[TestClient]:
    env = client.app.state.jinja_env  # type: ignore[attr-defined]  # Starlette app.state is untyped
    original = env.loader
    env.loader = ChoiceLoader([original, DictLoader(_STUBS)])
    try:
        yield client
    finally:
        env.loader = original


def _seed(
    db: sqlite3.Connection,
    name: str = "Vacation",
    *,
    user_id: int = 1,
    target: int = 100000,
    sort_order: int = 0,
) -> int:
    goal = goals_repo.insert_goal(
        db,
        user_id,
        NewGoal(
            kind=GoalKind.ENVELOPE,
            name=name,
            target_amount=target,
            currency="PLN",
            sort_order=sort_order,
        ),
    )
    db.commit()
    return goal.id


def _row(db: sqlite3.Connection, goal_id: int) -> sqlite3.Row:
    row: sqlite3.Row | None = db.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
    assert row is not None
    return row


def _triggers(response: object) -> dict[str, object]:
    raw = response.headers.get("HX-Trigger")  # type: ignore[attr-defined]  # httpx Response
    return json.loads(raw) if raw else {}


def _form(**over: str) -> dict[str, str]:
    base = {
        "kind": "envelope",
        "name": "Holiday",
        "target_amount": "1500.00",
        "currency": "PLN",
        "deadline": "",
        "color": "",
        "note": "",
    }
    return base | over


# --- GET ---------------------------------------------------------------------------------------


@covers("GET /plan")
def test_goals_tab_lists_live_and_archived_of_this_user_only(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _seed(db, "Vacation")
    archived = _seed(db, "Old bike", sort_order=1)
    db.execute("UPDATE goals SET archived_at = '2026-01-01 00:00:00' WHERE id = ?", (archived,))
    seed_other_user(_migrated)
    _seed(db, "Foreign", user_id=OTHER_USER_ID)
    r = stubbed.get("/plan?tab=goals")
    assert r.status_code == 200
    assert _html.count(r.text, goals_map.rows) == 1
    assert _html.count(r.text, goals_map.goal_link("Vacation")) == 1
    assert "Foreign" not in r.text
    assert "ARCHIVED · 1" in _html.page_text(r.text)
    assert "Old bike" in _html.page_text(r.text)


@covers("GET /plan")
def test_goals_tab_rows_menus_and_handles(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    first = _seed(db, "Vacation", target=800000)
    _seed(db, "Laptop", sort_order=1)
    archived = _seed(db, "Old bike", sort_order=2)
    db.execute("UPDATE goals SET archived_at = '2026-01-01 00:00:00' WHERE id = ?", (archived,))
    db.commit()
    r = client.get("/plan?tab=goals")
    assert r.status_code == 200
    assert _html.text_of(r.text, goals_map.heading) == "set aside for goals"
    assert _html.count(r.text, goals_map.rows) == 2
    assert _html.count(r.text, goals_map.new_goal) == 1
    for name in ("Vacation", "Laptop"):
        assert _html.count(r.text, goals_map.reorder_handle(name)) == 1
        assert _html.count(r.text, goals_map.row_menu(name)) == 1
    assert _html.count(r.text, goals_map.row_menu("Old bike")) == 1
    assert _html.count(r.text, goals_map.reorder_handle("Old bike")) == 0
    soup = BeautifulSoup(r.text, "html.parser")
    details = soup.find("details")
    assert details is not None
    assert not details.has_attr("open")
    assert details.summary is not None
    assert details.summary.get_text(strip=True) == "ARCHIVED · 1"
    # the first row's menu disables move up and keeps move down live
    menu = soup.find(id=f"goal-menu-{first}")
    assert menu is not None
    disabled = [e.get_text(strip=True) for e in menu.select("[aria-disabled=true]")]
    assert disabled == ["move up"]


@covers("GET /plan")
def test_goals_tab_with_one_goal_has_no_reorder_handle(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(db, "Vacation")
    r = client.get("/plan?tab=goals")
    assert _html.count(r.text, goals_map.rows) == 1
    assert _html.count(r.text, goals_map.reorder_handle("Vacation")) == 0
    assert _html.count(r.text, goals_map.row_menu("Vacation")) == 1


@covers("GET /plan")
def test_goals_tab_empty_state_offers_new_goal(client: TestClient, db: sqlite3.Connection) -> None:
    r = client.get("/plan?tab=goals")
    assert _html.count(r.text, goals_map.rows) == 0
    assert _html.count(r.text, role("link", "[ new goal ]", exact=True)) == 1
    assert _html.count(r.text, role("heading", "Give some money a job.")) == 1
    assert "no goals yet" in _html.page_text(r.text)


@covers("GET /plan")
def test_plan_tabs_list_goals_between_forecast_and_analytics(client: TestClient) -> None:
    r = client.get("/plan?tab=goals")
    tabs = BeautifulSoup(r.text, "html.parser").select("nav[aria-label='Plan view'] a")
    assert [a.get_text(strip=True) for a in tabs] == [
        "budget", "year", "rules", "forecast", "goals", "analytics",
    ]  # fmt: skip
    assert tabs[4]["aria-current"] == "page"


@covers("POST /goals/order")
def test_goals_tab_reloads_itself_on_a_goal_write(
    client: TestClient, db: sqlite3.Connection
) -> None:
    a, b = _seed(db, "A", sort_order=0), _seed(db, "B", sort_order=1)
    page = client.get("/plan?tab=goals")
    refetch = BeautifulSoup(page.text, "html.parser").select_one("span[hidden][hx-get]")
    assert refetch is not None
    assert (refetch["hx-get"], refetch["hx-trigger"]) == (
        "/plan?tab=goals",
        "today-stale from:body",
    )
    r = client.post("/goals/order", data={"order": f"{b},{a}"}, headers=HX)
    assert _triggers(r) == {"today-stale": True}
    assert "≡ B " in _html.texts(client.get("/plan?tab=goals").text, goals_map.rows)[0]


@covers("GET /goals/{goal_id}", "GET /goals/{goal_id}/archive", "GET /goals/{goal_id}/delete")
@pytest.mark.parametrize("suffix", ["", "/archive", "/delete"])
def test_detail_and_confirm_dialogs_render_the_goal(
    stubbed: TestClient, db: sqlite3.Connection, suffix: str
) -> None:
    gid = _seed(db)
    r = stubbed.get(f"/goals/{gid}{suffix}", headers=HX)
    assert r.status_code == 200
    assert _html.text_of(r.text, STUB_NAME).strip() == "Vacation"
    if suffix:
        assert r.headers["HX-Retarget"] == "#modal-root"
        assert r.headers["HX-Reswap"] == "innerHTML"


@covers("GET /goals/new")
def test_new_dialog_defaults_to_an_envelope_in_base_currency(stubbed: TestClient) -> None:
    r = stubbed.get("/goals/new", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _html.text_of(r.text, STUB_GOAL_ID).strip() == "None"
    assert _html.text_of(r.text, STUB_VALUES_KIND).strip() == "envelope"
    assert _html.text_of(r.text, STUB_VALUES_CCY).strip() == "PLN"


@covers("GET /goals/{goal_id}/edit")
def test_edit_dialog_carries_the_goal_id_and_values(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    gid = _seed(db)
    r = stubbed.get(f"/goals/{gid}/edit", headers=HX)
    assert r.status_code == 200
    assert _html.text_of(r.text, STUB_GOAL_ID).strip() == str(gid)
    assert _html.text_of(r.text, STUB_VALUES_NAME).strip() == "Vacation"


# --- auth and CSRF -----------------------------------------------------------------------------

_GETS = (
    "/plan?tab=goals",
    "/goals/new",
    "/goals/1",
    "/goals/1/edit",
    "/goals/1/archive",
    "/goals/1/delete",
)
_POSTS = (
    "/goals",
    "/goals/1",
    "/goals/order",
    "/goals/1/archive",
    "/goals/1/unarchive",
    "/goals/1/delete",
)


@covers(
    "GET /plan",
    "GET /goals/new",
    "GET /goals/{goal_id}",
    "GET /goals/{goal_id}/edit",
    "GET /goals/{goal_id}/archive",
    "GET /goals/{goal_id}/delete",
)
@pytest.mark.parametrize("path", _GETS)
def test_anonymous_get_goes_to_login(anon_client: TestClient, path: str) -> None:
    r = anon_client.get(path, follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("/auth/login")


@covers(
    "POST /goals",
    "POST /goals/{goal_id}",
    "POST /goals/order",
    "POST /goals/{goal_id}/archive",
    "POST /goals/{goal_id}/unarchive",
    "POST /goals/{goal_id}/delete",
)
@pytest.mark.parametrize("path", _POSTS)
def test_anonymous_post_goes_to_login(anon_client: TestClient, path: str) -> None:
    r = anon_client.post(path, data=_form(order="1"), follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("/auth/login")


@covers(
    "POST /goals",
    "POST /goals/{goal_id}",
    "POST /goals/order",
    "POST /goals/{goal_id}/archive",
    "POST /goals/{goal_id}/unarchive",
    "POST /goals/{goal_id}/delete",
)
@pytest.mark.parametrize("path", _POSTS)
def test_post_without_csrf_token_is_403_and_changes_nothing(
    raw_client: TestClient, db: sqlite3.Connection, _migrated: Settings, path: str
) -> None:
    gid = _seed(db)
    r = raw_client.post(path.replace("/1", f"/{gid}"), data=_form(order=str(gid)))
    assert r.status_code == 403
    row = _row(db, gid)
    assert (row["name"], row["archived_at"], row["deleted_at"]) == ("Vacation", None, None)
    assert audit_ops(_migrated, "goal") == [("create", gid)]
    assert db.execute("SELECT count(*) FROM goals").fetchone()[0] == 1


# --- create ------------------------------------------------------------------------------------


@covers("POST /goals")
def test_create_stores_the_goal_audits_it_and_signals_the_swap(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    r = stubbed.post(
        "/goals", data=_form(deadline=FAR_DATE, color="green", note=" trip "), headers=HX
    )
    assert r.status_code == 200
    assert r.headers["HX-Reswap"] == "none"
    assert _triggers(r) == {"today-stale": True}
    row = db.execute("SELECT * FROM goals").fetchone()
    assert (row["user_id"], row["kind"], row["name"]) == (1, "envelope", "Holiday")
    assert (row["target_amount"], row["currency"], row["deadline"]) == (150000, "PLN", FAR_DATE)
    assert (row["color"], row["note"], row["sort_order"]) == ("green", "trip", 0)
    assert audit_ops(_migrated, "goal") == [("create", row["id"])]


@covers("POST /goals")
def test_create_appends_at_the_end_of_the_order(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    _seed(db, "First", sort_order=4)
    assert stubbed.post("/goals", data=_form(name="Second"), headers=HX).status_code == 200
    orders = {r["name"]: r["sort_order"] for r in db.execute("SELECT name, sort_order FROM goals")}
    assert orders == {"First": 4, "Second": 5}


@covers("POST /goals")
@pytest.mark.parametrize(
    ("over", "field", "message"),
    [
        ({"name": "  "}, "name", "Name is required"),
        ({"name": "vacation"}, "name", "You already have a goal with this name"),
        ({"target_amount": "0"}, "target_amount", "Target must be greater than zero"),
        ({"target_amount": "abc"}, "target_amount", "Enter a target amount"),
        ({"kind": "bogus"}, "kind", "Choose envelope or net worth"),
        ({"currency": "ZZ"}, "currency", "ISO 4217 code required"),
        ({"deadline": "2000-01-01"}, "deadline", "Deadline cannot be in the past"),
        ({"deadline": "next week"}, "deadline", "Enter a date as YYYY-MM-DD"),
        ({"kind": "net_worth"}, "deadline", "A net-worth goal needs a deadline"),
        (
            {"kind": "net_worth", "deadline": FAR_DATE},
            "deadline",
            "Deadline is at most 60 months away",
        ),
    ],
)
def test_create_validation_error_is_422_with_the_field_summary(
    stubbed: TestClient,
    db: sqlite3.Connection,
    _migrated: Settings,
    over: dict[str, str],
    field: str,
    message: str,
) -> None:
    _seed(db, "Vacation")
    r = stubbed.post("/goals", data=_form(**over), headers=HX)
    assert r.status_code == 422
    assert r.headers["HX-Retarget"] == "#modal-root"
    label = {"target_amount": "Target Amount"}.get(field, field.capitalize())
    assert _html.text_of(r.text, _error(field)).strip() == f"{label}: {message}"
    assert _html.text_of(r.text, STUB_VALUES_NAME).strip() == over.get("name", "Holiday").strip()
    assert db.execute("SELECT count(*) FROM goals").fetchone()[0] == 1
    assert audit_ops(_migrated, "goal") == [("create", 1)]


# --- edit --------------------------------------------------------------------------------------


@covers("POST /goals/{goal_id}")
def test_edit_updates_the_goal_and_audits_it_keeping_kind_and_currency(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid = _seed(db)
    r = stubbed.post(
        f"/goals/{gid}",
        data={
            "name": "Trip",
            "target_amount": "2,000.50",
            "deadline": FAR_DATE,
            "color": "blue",
            "note": "",
            "kind": "net_worth",
            "currency": "EUR",
        },
        headers=HX,
    )
    assert r.status_code == 200
    assert _triggers(r) == {"today-stale": True}
    row = _row(db, gid)
    assert (row["name"], row["target_amount"], row["deadline"]) == ("Trip", 200050, FAR_DATE)
    assert (row["kind"], row["currency"], row["color"], row["note"]) == (
        "envelope",
        "PLN",
        "blue",
        None,
    )
    assert audit_ops(_migrated, "goal") == [("create", gid), ("update", gid)]


@covers("POST /goals/{goal_id}")
@pytest.mark.parametrize(
    ("over", "field", "message"),
    [
        ({"name": ""}, "name", "Name is required"),
        ({"name": "other"}, "name", "You already have a goal with this name"),
        ({"target_amount": "-5"}, "target_amount", "Target must be greater than zero"),
        ({"deadline": "2000-01-01"}, "deadline", "Deadline cannot be in the past"),
    ],
)
def test_edit_validation_error_is_422_and_changes_nothing(
    stubbed: TestClient,
    db: sqlite3.Connection,
    _migrated: Settings,
    over: dict[str, str],
    field: str,
    message: str,
) -> None:
    gid = _seed(db)
    _seed(db, "Other", sort_order=1)
    r = stubbed.post(f"/goals/{gid}", data=_form(**over), headers=HX)
    assert r.status_code == 422
    label = {"target_amount": "Target Amount"}.get(field, field.capitalize())
    assert _html.text_of(r.text, _error(field)).strip() == f"{label}: {message}"
    assert _html.text_of(r.text, STUB_GOAL_ID).strip() == str(gid)
    row = _row(db, gid)
    assert (row["name"], row["target_amount"]) == ("Vacation", 100000)
    assert audit_ops(_migrated, "goal") == [("create", 1), ("create", 2)]


# --- order -------------------------------------------------------------------------------------


@covers("POST /goals/order")
def test_order_stores_the_new_positions_and_audits(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    a, b, c = (
        _seed(db, "A", sort_order=0),
        _seed(db, "B", sort_order=1),
        _seed(db, "C", sort_order=2),
    )
    r = stubbed.post("/goals/order", data={"order": f"{c},{a},{b}"}, headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"today-stale": True}
    stored = {r["id"]: r["sort_order"] for r in db.execute("SELECT id, sort_order FROM goals")}
    assert stored == {c: 0, a: 1, b: 2}
    assert [op for op, _ in audit_ops(_migrated, "goal")].count("update") == 3


@covers("POST /goals/order")
def test_order_without_htmx_redirects_back_to_the_tab(
    stubbed: TestClient, db: sqlite3.Connection
) -> None:
    a, b = _seed(db, "A", sort_order=0), _seed(db, "B", sort_order=1)
    r = stubbed.post("/goals/order", data={"order": f"{b},{a}"}, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/plan?tab=goals"
    assert _row(db, b)["sort_order"] == 0


@covers("POST /goals/order")
@pytest.mark.parametrize("order", ["", "1,x", "0"])
def test_order_with_bad_ids_is_422(stubbed: TestClient, db: sqlite3.Connection, order: str) -> None:
    gid = _seed(db)
    r = stubbed.post("/goals/order", data={"order": order}, headers=HX)
    assert r.status_code == 422
    assert _row(db, gid)["sort_order"] == 0


# --- archive, bring back, delete ---------------------------------------------------------------


@covers("POST /goals/{goal_id}/archive", "POST /goals/{goal_id}/unarchive")
def test_archive_then_bring_back(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid = _seed(db)
    _seed(db, "Other", sort_order=3)
    r = stubbed.post(f"/goals/{gid}/archive", headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"today-stale": True}
    assert _row(db, gid)["archived_at"] is not None
    r = stubbed.post(f"/goals/{gid}/unarchive", headers=HX)
    assert r.status_code == 200
    toast = _triggers(r)["toast"]
    assert toast == {
        "variant": "success",
        "message": "Vacation is back. Nothing is allocated yet.",
        "action_url": f"/goals/{gid}/allocate",
        "action_label": "allocate",
    }
    row = _row(db, gid)
    assert (row["archived_at"], row["sort_order"]) == (None, 4)
    ops = [op for op, entity in audit_ops(_migrated, "goal") if entity == gid]
    assert ops == ["create", "update", "update"]


@covers("POST /goals/{goal_id}/delete")
def test_delete_soft_deletes_audits_and_toasts_without_undo(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    gid = _seed(db)
    r = stubbed.post(f"/goals/{gid}/delete", headers=HX)
    assert r.status_code == 200
    assert _triggers(r)["toast"] == {"variant": "success", "message": "Vacation deleted."}
    assert _row(db, gid)["deleted_at"] is not None
    assert audit_ops(_migrated, "goal")[-1] == ("delete", gid)
    assert stubbed.get(f"/goals/{gid}", headers=HX).status_code == 404


# --- another user's goal -----------------------------------------------------------------------


@covers(
    "GET /goals/{goal_id}",
    "GET /goals/{goal_id}/edit",
    "GET /goals/{goal_id}/archive",
    "GET /goals/{goal_id}/delete",
    "POST /goals/{goal_id}",
    "POST /goals/{goal_id}/archive",
    "POST /goals/{goal_id}/unarchive",
    "POST /goals/{goal_id}/delete",
    "POST /goals/order",
)
@pytest.mark.parametrize(
    ("method", "suffix"),
    [
        ("get", ""),
        ("get", "/edit"),
        ("get", "/archive"),
        ("get", "/delete"),
        ("post", ""),
        ("post", "/archive"),
        ("post", "/unarchive"),
        ("post", "/delete"),
    ],
)
def test_another_users_goal_is_404_and_untouched(
    stubbed: TestClient,
    db: sqlite3.Connection,
    _migrated: Settings,
    method: str,
    suffix: str,
) -> None:
    seed_other_user(_migrated)
    foreign = _seed(db, "Foreign", user_id=OTHER_USER_ID)
    before = tuple(_row(db, foreign))
    audit_before = audit_ops(_migrated, "goal")
    r = stubbed.request(
        method.upper(), f"/goals/{foreign}{suffix}", data=_form(name="Hacked"), headers=HX
    )
    assert r.status_code == 404
    assert tuple(_row(db, foreign)) == before
    assert audit_ops(_migrated, "goal") == audit_before


@covers("POST /goals/order")
def test_order_with_another_users_goal_is_404_and_changes_nothing(
    stubbed: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    mine = _seed(db, "Mine", sort_order=0)
    seed_other_user(_migrated)
    foreign = _seed(db, "Foreign", user_id=OTHER_USER_ID, sort_order=7)
    r = stubbed.post("/goals/order", data={"order": f"{foreign},{mine}"}, headers=HX)
    assert r.status_code == 404
    assert (_row(db, mine)["sort_order"], _row(db, foreign)["sort_order"]) == (0, 7)


@covers("GET /plan")
def test_goal_without_a_colour_has_no_swatch(client: TestClient, db: sqlite3.Connection) -> None:
    _seed(db, "Plain")
    coloured = _seed(db, "Coloured", sort_order=1)
    db.execute("UPDATE goals SET color = 'teal' WHERE id = ?", (coloured,))
    db.commit()
    soup = BeautifulSoup(client.get("/plan?tab=goals").text, "html.parser")
    tags = {t.get_text(strip=True): t for t in soup.select(".rd-goal-tag")}
    assert len(tags["Plain"].select(".rd-goal-tag__cell")) == 0
    assert len(tags["Coloured"].select(".rd-goal-tag__cell")) == 1
