"""Today starter card: states, check-in and undo, hidden, rename, one view per request (T-GS17).

Bodies are read through ``tests.ui_map``; stored rows and the audit log pin the writes. The card
copy is COPY-DECK (check-in, last fed, state lines); a second user's check-ins never show.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.starter import StarterState
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from budget_planner.services import preferences as preferences_svc, starter as starter_svc
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX, audit_ops
from tests.ui_map import _html, starter
from tests.ui_map.locator import by_id, role

CARD = role("region", "Levi", exact=True)  # the Today card section, labelled by its heading
LIVE = by_id("starter-live")  # the persistent announcer, outside the check-in swap target

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, _migrated


def _today(settings: Settings) -> date:
    return clock.today_local(settings)


def _checkin_rows(db: sqlite3.Connection, user_id: int = 1) -> list[tuple[str, bool]]:
    rows = db.execute(
        "SELECT day, deleted_at IS NOT NULL FROM starter_checkins WHERE user_id = ? ORDER BY day",
        (user_id,),
    ).fetchall()
    return [(r[0], bool(r[1])) for r in rows]


def _ledger_entry(db: sqlite3.Connection, day: date) -> None:
    acct = accounts_repo.create(
        db, 1, NewAccount(name="Cash", currency="PLN", opening_balance=0)
    ).id
    cat = categories_repo.create(db, 1, NewCategory(name="Food", direction=Direction.EXPENSE)).id
    transactions_repo.create(
        db, 1, NewTransaction(operation_date=day, category_id=cat, account_id=acct, amount=500)
    )
    db.commit()


def _force_state(monkeypatch: pytest.MonkeyPatch, state: StarterState) -> list[int]:
    """Make ``view`` answer ``state`` (the stored-data states are covered in services tests)."""
    calls: list[int] = []
    real = starter_svc.view

    def spy(*args: object, **kwargs: object) -> starter_svc.StarterOverview:
        calls.append(1)
        base = real(*args, **kwargs)  # type: ignore[arg-type]  # forwarded as received
        return starter_svc.StarterOverview(
            health=base.health,
            state=state,
            name=base.name,
            feeds=base.feeds,
            has_unseen_feed=base.has_unseen_feed,
        )

    monkeypatch.setattr(starter_svc, "view", spy)
    return calls


def test_a_rising_card_shows_name_state_line_and_the_open_check_in(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _force_state(monkeypatch, StarterState.RISING)
    html = client.get("/today").text
    assert _html.exists(html, starter.card_name)
    assert _html.exists(html, starter.state_line("rising"))
    card = _html.text_of(html, CARD)
    assert "◕ rising" in card
    assert "Rising nicely." in card
    assert _html.exists(html, starter.check_in)
    assert _html.exists(html, starter.earlier_day)
    assert not _html.exists(html, starter.checked_in)
    assert _html.exists(html, LIVE)


def test_last_fed_names_yesterdays_no_spend_day(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    _force_state(monkeypatch, StarterState.RISING)
    yesterday = _today(_migrated) - timedelta(days=1)
    _ledger_entry(db, yesterday - timedelta(days=1))  # a no-spend day needs a real entry nearby
    client.post("/starter/checkins", data={"day": yesterday.isoformat()}, headers=HX)
    card = _html.text_of(client.get("/today").text, CARD)
    assert "Last fed: no-spend day, yesterday." in card


def test_a_dormant_card_says_napping_with_the_wake_hint_and_no_last_fed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _force_state(monkeypatch, StarterState.DORMANT)
    html = client.get("/today").text
    assert _html.exists(html, starter.state_line("dormant"))
    card = _html.text_of(html, CARD)
    assert "○ dormant" in card
    assert "Levi's napping." in card
    assert "Log something, or check in, to wake it up." in card
    assert "Last fed" not in card
    assert _html.exists(html, starter.check_in)


def test_check_in_today_covers_the_card_and_undo_restores_it(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated)
    r = client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    assert _html.exists(r.text, starter.checked_in)
    assert "Last fed: checked in, just now." in _html.page_text(r.text)
    assert _html.text_of(r.text, LIVE) == "Today's covered."
    assert _checkin_rows(db) == [(today.isoformat(), False)]
    covered = client.get("/today").text
    assert _html.exists(covered, starter.checked_in)
    assert _html.exists(covered, starter.undo)
    assert not _html.exists(covered, starter.check_in)
    undone = client.post(f"/starter/checkins/{today.isoformat()}/delete", headers=HX)
    assert _html.exists(undone.text, starter.check_in)
    assert _html.text_of(undone.text, LIVE) == "Check-in undone."
    assert _checkin_rows(db) == [(today.isoformat(), True)]
    assert audit_ops(_migrated, "starter_checkin") == [("create", 1), ("delete", 1)]
    assert _html.exists(client.get("/today").text, starter.check_in)


def test_nothing_on_an_earlier_day_covers_that_day_next_to_the_open_button(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    earlier = _today(_migrated) - timedelta(days=1)
    weekday = earlier.strftime("%A").lower()
    r = client.post("/starter/checkins", data={"day": earlier.isoformat()}, headers=HX)
    assert _html.exists(r.text, starter.check_in)
    assert _html.exists(r.text, starter.undo_earlier(weekday))
    assert _html.text_of(r.text, LIVE) == f"{weekday.capitalize()}'s covered."
    assert _checkin_rows(db) == [(earlier.isoformat(), False)]


def test_a_hidden_starter_draws_no_card(client: TestClient, db: sqlite3.Connection) -> None:
    preferences_svc.set_starter_preferences(db, 1, show=False, name="Levi")
    db.commit()
    html = client.get("/today").text
    assert not _html.exists(html, CARD)
    assert not _html.exists(html, starter.card_name)
    assert not _html.exists(html, starter.check_in)
    assert not _html.exists(html, LIVE)


def test_renaming_the_starter_renames_the_card(
    client: TestClient, db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    _force_state(monkeypatch, StarterState.DORMANT)
    preferences_svc.set_starter_preferences(db, 1, show=True, name="Bob")
    db.commit()
    html = client.get("/today").text
    assert _html.exists(html, role("heading", "Bob", level=2, exact=True))
    assert _html.exists(html, starter.state_line("dormant", name="Bob"))


def test_one_starter_view_per_today_render(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _force_state(monkeypatch, StarterState.BUBBLY)
    assert client.get("/today").status_code == 200
    assert calls == [1]


def test_another_users_check_in_does_not_cover_my_card(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    other = seed_other_user(_migrated)
    assert other == OTHER_USER_ID
    starter_repo.insert_checkin(db, other, _today(_migrated))
    db.commit()
    html = client.get("/today").text
    assert _html.exists(html, starter.check_in)
    assert not _html.exists(html, starter.checked_in)


def test_a_day_logged_in_the_ledger_is_covered_with_the_logged_line_and_no_undo(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _ledger_entry(db, _today(_migrated))
    html = client.get("/today").text
    assert _html.exists(html, starter.checked_in)
    assert not _html.exists(html, starter.undo)
    assert "Logged, Levi's fed." in _html.text_of(html, CARD)


def test_a_check_in_response_refreshes_the_card_out_of_band(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, _migrated: Settings
) -> None:
    _force_state(monkeypatch, StarterState.DORMANT)
    day = _today(_migrated).isoformat()
    r = client.post("/starter/checkins", data={"day": day}, headers=HX)
    for ident in ("starter-art", "starter-label", "starter-line"):
        assert _html.exists(r.text, by_id(ident))
    assert _html.resolve_one(r.text, by_id("starter-label")).get("hx-swap-oob") == "true"
    assert _html.text_of(r.text, by_id("starter-label")) == "○ dormant"
    assert "Levi's napping." in _html.text_of(r.text, by_id("starter-line"))
    assert _html.exists(r.text, role("img", "Levi the starter, dormant", exact=True))


def test_a_refetch_never_announces_and_an_earlier_day_check_in_announces_once(
    client: TestClient, _migrated: Settings
) -> None:
    earlier = _today(_migrated) - timedelta(days=1)
    weekday = earlier.strftime("%A").lower()
    posted = client.post("/starter/checkins", data={"day": earlier.isoformat()}, headers=HX)
    assert _html.text_of(posted.text, LIVE) == f"{weekday.capitalize()}'s covered."
    plain = client.get("/starter/checkins/control", headers=HX)
    acted = client.get(f"/starter/checkins/control?acted={earlier.isoformat()}", headers=HX)
    assert not _html.exists(plain.text, LIVE)  # the live text stays as it was: no announcement
    assert not _html.exists(acted.text, LIVE)
    assert _html.exists(acted.text, starter.undo_earlier(weekday))


def test_last_fed_says_logged_for_a_ledger_day(
    client: TestClient,
    db: sqlite3.Connection,
    _migrated: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _force_state(monkeypatch, StarterState.RISING)
    _ledger_entry(db, _today(_migrated) - timedelta(days=1))
    card = _html.text_of(client.get("/today").text, CARD)
    assert "Last fed: logged, yesterday." in card
    assert "no-spend" not in card


def test_last_fed_says_no_spend_day_for_a_manual_check_in_without_an_entry(
    client: TestClient,
    db: sqlite3.Connection,
    _migrated: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _force_state(monkeypatch, StarterState.RISING)
    today = _today(_migrated)
    _ledger_entry(db, today - timedelta(days=3))  # a real entry nearby makes the check-in count
    client.post(
        "/starter/checkins", data={"day": (today - timedelta(days=1)).isoformat()}, headers=HX
    )
    card = _html.text_of(client.get("/today").text, CARD)
    assert "Last fed: no-spend day, yesterday." in card
