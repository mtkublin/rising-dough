"""Contract tests for the overlay tours: starter drawer, paid by, new entry, feedback (#599)."""

from __future__ import annotations

import sqlite3
from datetime import timedelta

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain import guide
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    transactions as transactions_repo,
)
from tests.contract.conftest import covers
from tests.contract.ledger.support import USER_ID
from tests.ui_map import _html, guide as guide_map
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, _migrated

pytestmark = pytest.mark.usefixtures("pinned_default_clock")

CARD = by_id("guide-card")
_TABLES = ("guide_state", "guide_steps", "guide_tours_seen", "audit_log", "users")

STARTER_LINES = [
    "1 Levi's mood. Rises when you keep the app up to date, sinks when it's left alone. "
    "Never because of how much you spend.",
    "2 Recent feeds. What fed Levi lately.",
    "3 Getting set up. First things to do in the app. The guide walks you through them.",
    "4 Milestones. Bigger moments, like the first goal you reach.",
]
PAID_BY_LINES = [
    "1 Find it. Search the entries you already logged.",
    "2 Pick one. Entries closest in amount, then date, come first. Linking marks this item "
    "paid, so nothing counts twice.",
    "3 Not logged yet? Close this and promote the item instead.",
]
NEW_ENTRY_LINES = [
    "1 Kind. Happened is money that already moved. Planned is a one-off still to come. "
    "Repeats saves a rule, like rent.",
    "2 Direction. The category sets it: expense, income, or Transit for a transfer between "
    "your accounts.",
    "3 The amount. Type it as a plain number; the category decides in or out. Press N on any "
    "page to open this dialog.",
]
FEEDBACK_LINES = [
    "1 Type. A bug, or a feature you'd like.",
    "2 Where. Filled in with the page you came from; change it if needed.",
    "3 Attach this page. A picture of the page with amounts, names and notes masked. Replies "
    "show in Settings \u203a Feedback.",
]


def _snapshot(db: sqlite3.Connection) -> tuple[list[tuple[object, ...]], ...]:
    return tuple(
        [tuple(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()]  # noqa: S608  # fixed table names
        for t in _TABLES
    )


def _pins(body: str, scope: str = "") -> dict[str, str]:
    """Slot number -> the element's tag name, for every `data-guide-pin` inside `scope`."""
    soup = BeautifulSoup(body, "html.parser")
    return {
        str(el["data-guide-pin"]): el.name
        for el in soup.select(f"{scope} [data-guide-pin]".strip())
    }


def _lines(body: str) -> list[str]:
    soup = BeautifulSoup(body, "html.parser")
    return [" ".join(li.get_text(" ").split()) for li in soup.select("#guide-card ol li")]


def _hide_starter(client: TestClient) -> None:
    resp = client.post(
        "/settings/preferences/starter",
        data={"show_starter": "off", "starter_name": "Levi"},
        headers={"HX-Request": "true"},
    )
    assert resp.status_code == 200


@pytest.fixture
def planned(db: sqlite3.Connection, _migrated: Settings) -> int:
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    cat = categories_repo.create(db, USER_ID, NewCategory(name="Own", direction=Direction.EXPENSE))
    return planned_repo.create(
        db,
        USER_ID,
        NewPlannedTransaction(
            operation_date=clock.today_local(_migrated) + timedelta(days=2),
            category_id=cat.id,
            account_id=acc.id,
            amount=777,
            description="gas",
        ),
    ).id


def test_the_registry_lists_the_four_overlays() -> None:
    assert [(t.tour_id, t.kind, len(t.pins), t.needs_starter) for t in guide.GUIDE_OVERLAYS] == [
        ("starter-drawer", "overlay", 4, True),
        ("paid-by", "overlay", 3, False),
        ("new-entry", "overlay", 3, False),
        ("feedback", "overlay", 3, False),
    ]


@pytest.mark.parametrize(
    ("overlay", "top", "title", "step", "lines"),
    [
        (
            "starter-drawer",
            "your starter",
            "Levi, up close",
            "overlay_starter_drawer",
            STARTER_LINES,
        ),
        ("paid-by", "paid by existing", "Already paid it?", "overlay_paid_by", PAID_BY_LINES),
        (
            "new-entry",
            "new entry",
            "One dialog for every entry",
            "overlay_new_entry",
            NEW_ENTRY_LINES,
        ),
        ("feedback", "send feedback", "Tell us what you found", "overlay_feedback", FEEDBACK_LINES),
    ],
)
@covers("GET /guide/tour")
def test_overlay_card_has_the_exact_lines_and_writes_nothing(
    client: TestClient,
    db: sqlite3.Connection,
    *,
    overlay: str,
    top: str,
    title: str,
    step: str,
    lines: list[str],
) -> None:
    before = _snapshot(db)
    resp = client.get("/guide/tour", params={"overlay": overlay}, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    assert _html.exists(resp.text, CARD)
    assert f'data-guide-step="{step}"' in resp.text
    assert 'popover="manual"' in resp.text  # the top layer: above the dialog on every viewport
    assert title in _html.all_text(resp.text, CARD)
    assert top in _html.all_text(resp.text, CARD)
    assert _lines(resp.text) == lines
    soup = BeautifulSoup(resp.text, "html.parser")
    got_it = soup.select_one("#guide-card form[hx-post]")
    assert got_it is not None
    assert (got_it["hx-post"], got_it.get_text(strip=True)) == (
        f"/guide/tour/seen?overlay={overlay}",
        "got it",
    )
    button = got_it.find("button")
    assert button is not None
    assert sorted(button["class"]) == ["rd-btn", "rd-btn--sm"]  # the boards' outline button (#756)
    header = soup.select_one("[data-testid=guide-top-line]")
    assert header is not None
    assert header.get_text() == f"tour \N{MIDDLE DOT} {top}"
    assert _snapshot(db) == before
    assert db.execute("SELECT count(*) FROM guide_tours_seen").fetchone()[0] == 0  # nobody's row


@pytest.mark.parametrize("page", ["/accounts", "/settings?tab=categories", "/plan/rules"])
@covers("GET /guide/tour")
def test_page_tour_got_it_is_the_boards_outline_button(client: TestClient, page: str) -> None:
    resp = client.get("/guide/tour", params={"page": page}, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    link = next(
        a
        for a in BeautifulSoup(resp.text, "html.parser").select("#guide-card a")
        if a.get_text(strip=True) == "got it"
    )
    assert sorted(link["class"]) == ["rd-btn", "rd-btn--sm"]  # outline, not primary (#756)


@covers("POST /guide/tour/seen")
def test_got_it_records_the_tour_for_this_user_only(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.commit()
    url = "/guide/tour/seen?overlay=paid-by"
    resp = client.post(url, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    assert resp.text == ""  # the card closes
    rows = db.execute("SELECT user_id, tour_id FROM guide_tours_seen").fetchall()
    assert [tuple(r) for r in rows] == [(USER_ID, "paid-by")]
    audit_sql = "SELECT user_id, entity_type, operation FROM audit_log WHERE entity_type = ?"
    audit = db.execute(audit_sql, ("guide_tour_seen",)).fetchall()
    assert [tuple(r) for r in audit] == [(USER_ID, "guide_tour_seen", "create")]
    assert client.post(url, headers={"HX-Request": "true"}).status_code == 200  # a repeat
    assert db.execute("SELECT count(*) FROM guide_tours_seen").fetchone()[0] == 1
    assert len(db.execute(audit_sql, ("guide_tour_seen",)).fetchall()) == 1
    other = db.execute("SELECT count(*) FROM guide_tours_seen WHERE user_id = 2").fetchone()
    assert other[0] == 0


@covers("POST /guide/tour/seen")
def test_got_it_on_an_unknown_overlay_is_404(client: TestClient, db: sqlite3.Connection) -> None:
    assert client.post("/guide/tour/seen?overlay=nope").status_code == 404
    assert db.execute("SELECT count(*) FROM guide_tours_seen").fetchone()[0] == 0


@covers("GET /guide/tour")
def test_unknown_overlay_is_404(client: TestClient) -> None:
    assert client.get("/guide/tour", params={"overlay": "nope"}).status_code == 404


@covers("GET /starter")
def test_every_overlay_carries_its_tour_entry(client: TestClient, planned: int) -> None:
    drawer = client.get("/starter", headers={"HX-Request": "true"}).text
    new_entry = client.get("/add", params={"when": "happened"}, headers={"HX-Request": "true"}).text
    feedback = client.get("/today").text
    for body, overlay in (
        (drawer, "starter-drawer"),
        (new_entry, "new-entry"),
        (feedback, "feedback"),
    ):
        soup = BeautifulSoup(body, "html.parser")
        links = [a["hx-get"] for a in soup.select("a[data-guide-overlay-tour]")]
        assert f"/guide/tour?overlay={overlay}" in links


@covers("GET /guide/tour")
def test_hidden_starter_has_no_drawer_tour_the_others_stay(client: TestClient) -> None:
    _hide_starter(client)
    assert client.get("/guide/tour", params={"overlay": "starter-drawer"}).status_code == 404
    for overlay in ("paid-by", "new-entry", "feedback"):
        assert client.get("/guide/tour", params={"overlay": overlay}).status_code == 200


@covers("GET /guide/tour")
def test_a_second_users_tour_state_is_untouched(client: TestClient, db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.execute("INSERT INTO guide_tours_seen (user_id, tour_id) VALUES (2, 'starter-drawer')")
    db.commit()
    before = _snapshot(db)
    assert client.get("/guide/tour", params={"overlay": "starter-drawer"}).status_code == 200
    assert _snapshot(db) == before
    rows = db.execute("SELECT user_id, tour_id FROM guide_tours_seen").fetchall()
    assert [tuple(r) for r in rows] == [(2, "starter-drawer")]


@covers("GET /starter")
def test_starter_drawer_slots(client: TestClient) -> None:
    body = client.get("/starter", headers={"HX-Request": "true"}).text
    assert _pins(body, "#starter-drawer") == {"1": "h2", "2": "span", "3": "span", "4": "span"}
    assert 'data-guide-pin="2">RECENT FEEDS<' in body  # the caption exists with no feeds


@covers("GET /ledger")
def test_paid_by_dialog_slots(
    client: TestClient, db: sqlite3.Connection, planned: int, _migrated: Settings
) -> None:
    day = (clock.today_local(_migrated) + timedelta(days=2)).isoformat()
    resp = client.get(
        "/ledger/upcoming/paid-by",
        params={"planned_id": planned, "occurrence_date": day},
        headers={"HX-Request": "true"},
    )
    assert resp.status_code == 200
    assert _pins(resp.text, "#paid-by-dialog") == {
        "2": "div",
        "3": "a",
    }  # nothing logged: no search, promote offered
    found = client.get(
        "/ledger/upcoming/paid-by",
        params={"planned_id": planned, "occurrence_date": day, "q": "gas"},
        headers={"HX-Request": "true"},
    )
    assert _pins(found.text, "#paid-by-dialog") == {"1": "div", "2": "div", "3": "a"}
    accounts = accounts_repo.list_all(db, USER_ID)
    cats = categories_repo.list_all(db, USER_ID)
    transactions_repo.create(
        db,
        USER_ID,
        NewTransaction(
            operation_date=clock.today_local(_migrated),
            category_id=cats[0].id,
            account_id=accounts[0].id,
            amount=777,
            description="gas",
        ),
    )
    with_candidates = client.get(
        "/ledger/upcoming/paid-by",
        params={"planned_id": planned, "occurrence_date": day},
        headers={"HX-Request": "true"},
    )
    # a candidate is listed: search and the list are slotted, "promote instead" is not drawn
    assert _pins(with_candidates.text, "#paid-by-dialog") == {"1": "div", "2": "div"}


@covers("GET /add")
def test_new_entry_dialog_slots(client: TestClient, planned: int) -> None:
    assert planned  # an account and a category exist, so the dialog opens
    for when in ("happened", "planned", "repeats"):
        body = client.get(
            "/add", params={"when": when, "dialog": "1"}, headers={"HX-Request": "true"}
        ).text
        assert _pins(body, "#new-entry-dialog") == {"1": "div", "2": "div", "3": "div"}


@covers("GET /today")
def test_feedback_dialog_slots(client: TestClient) -> None:
    assert _pins(client.get("/today").text, "#feedback") == {"1": "div", "2": "div", "3": "div"}


@covers("GET /add")
def test_each_overlay_is_named_by_its_title_only(
    client: TestClient, planned: int, _migrated: Settings
) -> None:
    """The `tour` entry sits in the header but never in the dialog's accessible name."""
    day = (clock.today_local(_migrated) + timedelta(days=2)).isoformat()
    bodies = {
        "#starter-drawer": client.get("/starter", headers={"HX-Request": "true"}).text,
        "#paid-by-dialog": client.get(
            "/ledger/upcoming/paid-by",
            params={"planned_id": planned, "occurrence_date": day},
            headers={"HX-Request": "true"},
        ).text,
        "#new-entry-dialog": client.get(
            "/add", params={"when": "happened"}, headers={"HX-Request": "true"}
        ).text,
        "#feedback": client.get("/today").text,
    }
    names = {}
    for selector, body in bodies.items():
        soup = BeautifulSoup(body, "html.parser")
        dialog = soup.select_one(selector)
        assert dialog is not None
        title = soup.find(id=str(dialog["aria-labelledby"]))
        assert title is not None
        assert title.select_one("[data-guide-overlay-tour]") is None
        names[selector] = " ".join(title.get_text(" ").split())
    assert names["#new-entry-dialog"] == "new entry"
    assert names["#feedback"] == "send feedback"
    assert names["#starter-drawer"] == "Levi"
    assert names["#paid-by-dialog"] != "" and "tour" not in names["#paid-by-dialog"].split()


@covers("GET /guide/tour")
def test_overlay_card_close_button_has_its_accessible_name(client: TestClient) -> None:
    resp = client.get("/guide/tour", params={"overlay": "feedback"}, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    button = _html.resolve_one(resp.text, guide_map.card_close)
    assert _html.accessible_name(button) == "close"
