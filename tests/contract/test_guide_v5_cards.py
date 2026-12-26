"""Guide v5 card states (#805): the skipped-step card, the finish rows, the entry phone line."""

from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.repositories import categories as categories_repo
from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id, by_testid, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")

HX_LEDGER = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger"}
HX_TODAY = {"HX-Request": "true", "HX-Current-URL": "https://testserver/today"}
CARD = by_id("guide-card")
TITLE = by_id("guide-card-title")
BUTTONS = role("button").inside(CARD)
ITEMS = role("listitem").inside(CARD)
PHONE = by_testid("guide-phone-line")
SKIPPED_TITLE = "You skipped this step."
SKIPPED_BODY = "Do it now, or go on."
PHONE_LINE = "On a phone, new entry is the + at the bottom."
ARROW = "\N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK}"
PASSKEY_HINT = (
    "Signing in on your phone too? "
    + f"Add a passkey in Settings {ARROW} Security and skip the password."
)


def _guide_on(db: sqlite3.Connection, step: str, user_id: int = 1) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (?, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET"
        " status = 'in_progress', current_step = excluded.current_step",
        (user_id, step),
    )
    db.commit()


def _skip(db: sqlite3.Connection, step: str, user_id: int = 1) -> None:
    db.execute(
        "INSERT INTO guide_steps (user_id, step, status) VALUES (?, ?, 'skipped')",
        (user_id, step),
    )
    db.commit()


def _buttons(body: str) -> list[str]:
    return [t.strip() for t in _html.texts(body, BUTTONS)]


@covers("GET /guide/card", "POST /guide/task")
def test_a_skipped_step_shows_the_v5_card_and_do_it_now_brings_back_the_step(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    _guide_on(db, "entry")
    _skip(db, "entry")
    _guide_on(db, "bill", user_id=2)  # a second user's progress never reaches user 1
    _skip(db, "bill", user_id=2)

    card = client.get("/guide/card", headers=HX_LEDGER).text
    assert _html.text_of(card, TITLE) == SKIPPED_TITLE
    assert SKIPPED_BODY in _html.all_text(card, CARD)
    assert [b for b in _buttons(card) if b in ("do it now", "back", "skip")] == [
        "do it now",
        "back",
        "skip",
    ]
    assert not _html.exists(card, PHONE)  # the skipped card is not the step's own card

    again = client.post(
        "/guide/task", data={"step": "entry", "task": "redo"}, headers=HX_LEDGER
    ).text
    assert _html.text_of(again, TITLE) == "Something that happened"
    assert _html.text_of(again, PHONE) == PHONE_LINE
    assert "do it now" not in _buttons(again)
    stored = db.execute(
        "SELECT tasks_json FROM guide_steps WHERE user_id = 1 AND step = 'entry'"
    ).fetchone()
    assert stored[0] == '["redo"]'
    assert db.execute("SELECT count(*) FROM guide_steps WHERE user_id = 2").fetchone()[0] == 1


@covers("GET /guide/card")
def test_a_step_the_user_never_skipped_has_no_skipped_card(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    _guide_on(db, "entry")
    _guide_on(db, "entry", user_id=2)
    _skip(db, "entry", user_id=2)  # user 2 skipped the same step; user 1 did not
    card = client.get("/guide/card", headers=HX_LEDGER).text
    assert _html.text_of(card, TITLE) == "Something that happened"
    assert _html.text_of(card, PHONE) == PHONE_LINE
    assert "do it now" not in _buttons(card)


@covers("POST /guide/finish")
def test_finish_rows_split_by_part_and_the_passkey_hint_sits_under_them(
    client: TestClient, db: sqlite3.Connection
) -> None:
    for name in ("mBank Checking", "Cash"):
        assert client.post(
            "/accounts", data={"name": name, "currency": "PLN", "opening_balance": "0.00"}
        ).is_success
    _guide_on(db, "today")
    resp = client.post("/guide/finish", headers=HX_TODAY).text
    rows = [" ".join(t.split()) for t in _html.texts(resp, ITEMS)]
    assert rows == [
        "✓ mBank Checking and 1 more accounts",
        "○ categories settings",
        "○ an entry, a transfer, your pay, a bill ledger",
        "○ a planned item ledger",
        "○ a budget plan",
        "○ a goal goals",
    ]
    assert PASSKEY_HINT in _html.all_text(resp, CARD)
    hint = _html.resolve_one(resp, by_testid("guide-hint"))
    assert (hint.name, hint.get("class")) == (
        "p",
        ["rd-muted"],
    )  # muted, not the step label
    assert _html.text_of(resp, TITLE) == "You're set up."


@covers("POST /guide/finish")
@pytest.mark.parametrize(("count", "row"), [(1, "1 category"), (3, "3 categories")])
def test_finish_categories_row_is_singular_for_one(
    client: TestClient, db: sqlite3.Connection, count: int, row: str
) -> None:
    for n in range(count):
        categories_repo.create(db, 1, NewCategory(name=f"Cat{n}", direction=Direction.EXPENSE))
    db.commit()
    _guide_on(db, "today")
    resp = client.post("/guide/finish", headers=HX_TODAY).text
    rows = [" ".join(t.split()) for t in _html.texts(resp, ITEMS)]
    assert f"\u2713 {row} settings" in rows


HX_UPCOMING = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger?view=upcoming"}
HX_FORECAST = {"HX-Request": "true", "HX-Current-URL": "https://testserver/plan?tab=forecast"}


def _tasks(body: str) -> list[str]:
    return [" ".join(t.split()) for t in _html.texts(body, ITEMS) if "promote it" in t]


@covers("GET /guide/card", "POST /guide/task")
def test_the_planned_step_offers_the_optional_promote_task(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    _guide_on(db, "planned")
    _guide_on(db, "planned", user_id=2)
    assert _tasks(client.get("/guide/card", headers=HX_UPCOMING).text) == ["○ promote it optional"]
    ticked = client.post(
        "/guide/task", data={"step": "planned", "task": "promote"}, headers=HX_UPCOMING
    )
    assert _tasks(ticked.text) == ["✓ promote it optional"]
    assert (
        db.execute(
            "SELECT count(*) FROM guide_steps WHERE user_id = 2 AND tasks_json IS NOT NULL"
        ).fetchone()[0]
        == 0
    )  # a second user's row is untouched


@covers("GET /guide/card")
def test_the_ripple_step_lives_on_the_forecast_tab(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "ripple")
    card = client.get("/guide/card", headers=HX_FORECAST).text
    assert _html.text_of(card, TITLE) == "The ripple"
    assert "continue" not in " ".join(_buttons(card))  # on path: no off-path card
