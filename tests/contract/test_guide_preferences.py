"""Contract tests for the Guide section of Settings > preferences (#341, ADR-0192)."""

from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.repositories import guide as guide_repo
from budget_planner.services import guide as guide_svc
from tests.contract.conftest import covers
from tests.ui_map import _html, settings as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

PREFS = "/settings?tab=prefs"
_FIRST_THREE = ("make_it_yours", "account", "accounts_tour")


def _section_text(client: TestClient) -> str:
    resp = client.get(PREFS)
    assert resp.status_code == 200
    return _html.all_text(resp.text, ui.guide_section)


@covers("GET /settings")
def test_counts_for_steps_one_to_three_and_a_second_user_differs(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.commit()
    guide_svc.start(db, 1, clock.utc_now(), scope=None, done_steps=_FIRST_THREE)
    guide_svc.start(db, 2, clock.utc_now(), scope=None, done_steps=("make_it_yours",))
    text = _section_text(client)
    assert "3 of 12 steps done" in text
    assert "\u2713 make it yours \u00b7 settings 1 of 1 done" in text
    assert "\u2713 where the money is \u00b7 accounts 2 of 2 done" in text
    assert "3 give it a shape \u00b7 categories \u00b7 salary \u00b7 budget 0 of 3" in text
    assert "6 your daily page \u00b7 today 0 of 1" in text
    assert guide_svc.progress(db, 2).done == 1


@covers("GET /settings")
def test_take_and_again_buttons_and_no_resume_while_running(
    client: TestClient, db: sqlite3.Connection
) -> None:
    guide_svc.start(db, 1, clock.utc_now(), scope=None, done_steps=_FIRST_THREE)
    page = client.get(PREFS).text
    assert _html.count(page, ui.guide_again) == 2
    assert _html.count(page, ui.guide_take) == 4
    assert _html.count(page, ui.guide_start_over) == 1
    assert _html.count(page, ui.guide_resume) == 0


@covers("GET /settings")
def test_never_started_guide_offers_start_not_start_over(
    client: TestClient, db: sqlite3.Connection
) -> None:
    page = client.get(PREFS).text
    assert _html.count(page, ui.guide_start) == 1
    assert _html.count(page, ui.guide_start_over) == 0

    guide_svc.start(db, 1, clock.utc_now(), scope=None)
    page = client.get(PREFS).text
    assert _html.count(page, ui.guide_start) == 0
    assert _html.count(page, ui.guide_start_over) == 1


@covers("GET /settings")
def test_paused_run_offers_resume_at_its_step(client: TestClient, db: sqlite3.Connection) -> None:
    now = clock.utc_now()
    guide_svc.start(db, 1, now, scope=None, done_steps=_FIRST_THREE)
    guide_svc.pause(db, 1, now)
    assert "resume at step 4" in _section_text(client)


@covers("POST /guide/start")
def test_start_over_resets_skipped_and_drops_done_steps_without_a_true_rule(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.commit()
    now = clock.utc_now()
    guide_svc.start(db, 1, now)
    guide_svc.start(db, 2, now)
    guide_repo.save_step(
        db, 1, "account", status="skipped", done_at=None, reason=None, tasks_json=None
    )
    guide_repo.save_step(
        db, 1, "accounts_tour", status="done", done_at=now, reason=None, tasks_json=None
    )
    other = [(s.step, s.status) for s in guide_repo.list_steps(db, 2)]
    resp = client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    assert resp.status_code == 303
    mine = {s.step: s.status for s in guide_repo.list_steps(db, 1)}
    assert mine["account"] == "todo"
    assert mine["accounts_tour"] == "todo"
    assert guide_svc.state_for(db, 1).current_step == "make_it_yours"
    assert [(s.step, s.status) for s in guide_repo.list_steps(db, 2)] == other


@covers("POST /guide/start")
def test_take_chapter_three_lands_on_its_first_open_step(
    client: TestClient, db: sqlite3.Connection
) -> None:
    assert "0 of 12 steps done" in _section_text(client)
    resp = client.post("/guide/start", data={"scope": "3"}, follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/settings?tab=categories"
    row = db.execute("SELECT scope, current_step FROM guide_state WHERE user_id = 1").fetchone()
    assert (row["scope"], row["current_step"]) == ("3", "categories")


@covers("POST /guide/start")
def test_bad_scope_from_the_boosted_form_shows_a_visible_error(
    client: TestClient, db: sqlite3.Connection
) -> None:
    before = db.execute("SELECT COUNT(*) FROM guide_state").fetchone()[0]
    resp = client.post(
        "/guide/start", data={"scope": "99"}, headers={"HX-Request": "true", "HX-Boosted": "true"}
    )
    assert resp.status_code == 422
    assert resp.headers["HX-Reswap"] == "none"
    assert "scope must be one of 1, 2, 3, 4, 5, 6" in _html.all_text(
        resp.text, ui.flash_error_region
    )
    assert db.execute("SELECT COUNT(*) FROM guide_state").fetchone()[0] == before
