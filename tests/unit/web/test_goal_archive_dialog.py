"""Archive and delete goal dialogs (T-GS06g, G1.8): the real goal-archive and goal-delete templates.

Rendered through the app (templates, routes, ``services.goal_views`` and ``services.goals``);
bodies are read only through ``tests.ui_map``. The suite clock is 2026-11-21.
"""

from __future__ import annotations

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import accounts as accounts_repo, goals as goals_repo
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html
from tests.ui_map.locator import role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

pytestmark = pytest.mark.usefixtures("pinned_default_clock")

DIALOG = role("alertdialog")
ACTIONS = role("button").inside(DIALOG)


def _goal(
    db: sqlite3.Connection,
    name: str,
    *,
    target: int = 600_000,
    kind: GoalKind = GoalKind.ENVELOPE,
    user_id: int = 1,
) -> int:
    goal = goals_repo.insert_goal(
        db,
        user_id,
        NewGoal(
            kind=kind,
            name=name,
            target_amount=target,
            currency="PLN",
            deadline=None,
            color=None,
        ),
    )
    db.commit()
    return goal.id


def _account(db: sqlite3.Connection, name: str, currency: str = "PLN") -> int:
    return accounts_repo.create(
        db, 1, NewAccount(name=name, currency=currency, opening_balance=5_000_000)
    ).id


def _allocate(db: sqlite3.Connection, goal_id: int, account_id: int, amount: int) -> None:
    db.execute(
        "INSERT INTO goal_allocations (user_id, goal_id, account_id, op_date, amount) "
        "VALUES (1, ?, ?, '2026-11-01', ?)",
        (goal_id, account_id, amount),
    )
    db.commit()


def _copy(html: str) -> str:
    return " ".join(_html.all_text(html, DIALOG).split())


def _buttons(html: str) -> list[str]:
    return [" ".join(t.split()) for t in _html.texts(html, ACTIONS)]


def _allocations(db: sqlite3.Connection, goal_id: int) -> list[tuple[int, int, str | None]]:
    rows = db.execute(
        "SELECT account_id, amount, deleted_at FROM goal_allocations WHERE goal_id = ? ORDER BY id",
        (goal_id,),
    )
    return [(r["account_id"], r["amount"], r["deleted_at"]) for r in rows]


def _audit(db: sqlite3.Connection, entity: str, entity_id: int) -> list[tuple[str, int]]:
    rows = db.execute(
        "SELECT operation, user_id FROM audit_log "
        "WHERE entity_type = ? AND entity_id = ? ORDER BY id",
        (entity, entity_id),
    )
    return [(r["operation"], r["user_id"]) for r in rows]


@pytest.fixture
def laptop(db: sqlite3.Connection) -> tuple[int, int]:
    """New laptop (not reached) holding 1,200.00 PLN in mBank Savings; returns (goal, account)."""
    mbank = _account(db, "mBank Savings")
    gid = _goal(db, "New laptop", target=600_000)
    _allocate(db, gid, mbank, 120_000)
    return gid, mbank


@pytest.fixture
def vacation(db: sqlite3.Connection) -> tuple[int, int, int]:
    """Vacation (reached) holding 5,000.00 PLN in mBank Savings and 1,000.00 EUR in Revolut."""
    mbank = _account(db, "mBank Savings")
    revolut = _account(db, "Revolut", "EUR")
    gid = _goal(db, "Vacation", target=500_000)
    _allocate(db, gid, mbank, 500_000)
    _allocate(db, gid, revolut, 100_000)
    return gid, mbank, revolut


def test_open_variant_names_the_release_from_the_service(
    client: TestClient, laptop: tuple[int, int]
) -> None:
    r = client.get(f"/goals/{laptop[0]}/archive", headers=HX)
    assert r.status_code == 200
    assert _copy(r.text) == (
        "Set this goal down? Archiving releases 1,200.00 PLN back to free balance "
        "in mBank Savings. "
        "The goal and its history stay under archived; you can bring it back. "
        "keep it archive and release"
    )
    assert _buttons(r.text) == ["keep it", "archive and release"]


def test_reached_variant_keeps_the_record_and_names_every_account(
    client: TestClient, vacation: tuple[int, int, int], db: sqlite3.Connection
) -> None:
    r = client.get(f"/goals/{vacation[0]}/archive", headers=HX)
    assert r.status_code == 200
    assert _copy(r.text) == (
        "Archive Vacation? Archiving keeps Vacation in your record as reached and releases "
        "5,000.00 PLN in mBank Savings and 1,000.00 EUR in Revolut back to free balance. "
        "keep it [ archive ]"
    )
    assert _buttons(r.text) == ["keep it", "[ archive ]"]


def test_net_worth_archive_dialog_has_no_release_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid = _goal(db, "Net worth", target=10_000_000, kind=GoalKind.NET_WORTH)
    r = client.get(f"/goals/{gid}/archive", headers=HX)
    assert r.status_code == 200
    assert _copy(r.text) == (
        "Set this goal down? The goal and its history stay under archived; you can bring it back. "
        "keep it archive and release"
    )


def test_confirm_writes_the_release_rows_and_archived_at_then_bring_back_allocates_nothing(
    client: TestClient, laptop: tuple[int, int], db: sqlite3.Connection
) -> None:
    gid, mbank = laptop
    r = client.post(f"/goals/{gid}/archive", headers=HX)
    assert r.status_code == 200
    assert _html.page_text(r.text) == "● New laptop archived"
    assert _allocations(db, gid) == [(mbank, 120_000, None), (mbank, -120_000, None)]
    row = db.execute("SELECT archived_at FROM goals WHERE id = ?", (gid,)).fetchone()
    assert row["archived_at"] is not None
    assert ("update", 1) in _audit(db, "goal", gid)

    back = client.post(f"/goals/{gid}/unarchive", headers=HX)
    assert back.status_code == 200
    toast = json.loads(back.headers["HX-Trigger"])["toast"]
    assert toast["message"] == "New laptop is back. Nothing is allocated yet."
    assert toast["action_label"] == "allocate"
    assert toast["action_url"] == f"/goals/{gid}/allocate"
    assert db.execute("SELECT archived_at FROM goals WHERE id = ?", (gid,)).fetchone()[0] is None
    assert _allocations(db, gid) == [(mbank, 120_000, None), (mbank, -120_000, None)]


def test_delete_reached_names_the_release_per_account_and_the_loaf(
    client: TestClient, vacation: tuple[int, int, int], db: sqlite3.Connection
) -> None:
    gid = vacation[0]
    db.execute(
        "UPDATE goals SET first_reached_at = '2026-11-14T10:00:00+00:00' WHERE id = ?", (gid,)
    )
    db.commit()
    r = client.get(f"/goals/{gid}/delete", headers=HX)
    assert r.status_code == 200
    assert _copy(r.text) == (
        "Delete Vacation? Deleting removes the goal and its allocation history, and releases "
        "5,000.00 PLN in mBank Savings and 1,000.00 EUR in Revolut back to free balance. "
        "Its loaf leaves the shelf. To keep it in your record, archive it instead. "
        "keep it delete goal"
    )
    assert _buttons(r.text) == ["keep it", "delete goal"]


def test_delete_not_reached_has_no_loaf_sentence(
    client: TestClient, laptop: tuple[int, int]
) -> None:
    r = client.get(f"/goals/{laptop[0]}/delete", headers=HX)
    assert _copy(r.text) == (
        "Delete New laptop? Deleting removes the goal and its allocation history, and releases "
        "1,200.00 PLN in mBank Savings back to free balance. "
        "To keep it in your record, archive it instead. keep it delete goal"
    )


def test_delete_confirm_soft_deletes_goal_and_allocations_with_audit_and_toast(
    client: TestClient, laptop: tuple[int, int], db: sqlite3.Connection
) -> None:
    gid, mbank = laptop
    r = client.post(f"/goals/{gid}/delete", headers=HX)
    assert r.status_code == 200
    assert json.loads(r.headers["HX-Trigger"])["toast"]["message"] == "New laptop deleted."
    assert db.execute("SELECT deleted_at FROM goals WHERE id = ?", (gid,)).fetchone()[0] is not None
    rows = _allocations(db, gid)
    assert [(a, amt) for a, amt, _ in rows] == [(mbank, 120_000)]
    assert rows[0][2] is not None
    assert ("delete", 1) in _audit(db, "goal", gid)
    assert client.get(f"/goals/{gid}/delete", headers=HX).status_code == 404


def test_archived_goal_delete_dialog_has_no_release_and_no_archive_link(
    client: TestClient, laptop: tuple[int, int]
) -> None:
    gid = laptop[0]
    client.post(f"/goals/{gid}/archive", headers=HX)
    r = client.get(f"/goals/{gid}/delete", headers=HX)
    assert _copy(r.text) == (
        "Delete New laptop? Deleting removes the goal and its allocation history. "
        "keep it delete goal"
    )


def test_second_users_goal_is_404_for_every_dialog_and_action(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    foreign = _goal(db, "Vacation", user_id=OTHER_USER_ID)
    for path in ("archive", "delete"):
        assert client.get(f"/goals/{foreign}/{path}", headers=HX).status_code == 404
        assert client.post(f"/goals/{foreign}/{path}", headers=HX).status_code == 404
    assert client.post(f"/goals/{foreign}/unarchive", headers=HX).status_code == 404
    row = db.execute(
        "SELECT archived_at, deleted_at FROM goals WHERE id = ?", (foreign,)
    ).fetchone()
    assert (row["archived_at"], row["deleted_at"]) == (None, None)


def test_delete_from_the_detail_page_redirects_to_the_goals_tab(
    client: TestClient, laptop: tuple[int, int], db: sqlite3.Connection
) -> None:
    gid = laptop[0]
    r = client.post(
        f"/goals/{gid}/delete", headers={**HX, "HX-Current-URL": f"http://testserver/goals/{gid}"}
    )
    assert r.status_code == 200
    assert r.headers["HX-Redirect"] == "/plan?tab=goals"
    assert db.execute("SELECT deleted_at FROM goals WHERE id = ?", (gid,)).fetchone()[0] is not None


def test_delete_redirect_matches_whole_path_segments(
    client: TestClient, laptop: tuple[int, int], db: sqlite3.Connection
) -> None:
    gid = laptop[0]
    other = f"http://testserver/goals/{gid}2"
    r = client.post(f"/goals/{gid}/delete", headers={**HX, "HX-Current-URL": other})
    assert r.status_code == 200
    assert "HX-Redirect" not in r.headers


def test_delete_from_the_detail_page_with_a_query_redirects(
    client: TestClient, laptop: tuple[int, int]
) -> None:
    gid = laptop[0]
    url = f"http://testserver/goals/{gid}?x=y"
    r = client.post(f"/goals/{gid}/delete", headers={**HX, "HX-Current-URL": url})
    assert r.headers["HX-Redirect"] == "/plan?tab=goals"


def test_delete_from_the_goals_tab_stays_in_place(
    client: TestClient, laptop: tuple[int, int], db: sqlite3.Connection
) -> None:
    gid = laptop[0]
    r = client.post(
        f"/goals/{gid}/delete",
        headers={**HX, "HX-Current-URL": "http://testserver/plan?tab=goals"},
    )
    assert r.status_code == 200
    assert "HX-Redirect" not in r.headers
    assert json.loads(r.headers["HX-Trigger"])["toast"]["message"] == "New laptop deleted."
    assert db.execute("SELECT deleted_at FROM goals WHERE id = ?", (gid,)).fetchone()[0] is not None
