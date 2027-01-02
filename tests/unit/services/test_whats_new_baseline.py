"""New-user baseline (#713): each user-creating path writes ``seen_version`` in its transaction."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from budget_planner.config import Settings
from budget_planner.repositories import whats_new as repo
from budget_planner.services import users as users_service
from budget_planner.services.setup import SetupDraft, complete_setup, hash_token
from tests.auth_support import FAKE_HASHER, TEST_PASSWORD, FakeTokenSource

NOW = datetime(2027, 1, 2, 10, 0, tzinfo=UTC)
TOKEN = "-".join(("tok", "baseline", "test", "value"))
ADMIN_ID = 1


def _seen(conn: sqlite3.Connection, user_id: int) -> str | None:
    row = repo.get_seen(conn, user_id)
    assert row is not None, "baseline row missing"
    return row.seen_version


def test_admin_add_writes_running_version(conn: sqlite3.Connection) -> None:
    draft = users_service.build_draft(email="new@example.test", name="New", is_admin=False)
    user, _pw = users_service.create_user(
        conn,
        ADMIN_ID,
        draft,
        tokens=FakeTokenSource(),
        hasher=FAKE_HASHER,
        app_version="v3.11.0",
    )
    assert _seen(conn, user.id) == "3.11.0"


def test_admin_add_on_dev_version_writes_null(conn: sqlite3.Connection) -> None:
    draft = users_service.build_draft(email="dev@example.test", name="Dev", is_admin=False)
    user, _pw = users_service.create_user(
        conn, ADMIN_ID, draft, tokens=FakeTokenSource(), hasher=FAKE_HASHER, app_version="dev"
    )
    assert _seen(conn, user.id) is None


def test_invited_user_writes_running_version(conn: sqlite3.Connection) -> None:
    draft = users_service.build_draft(email="inv@example.test", name="Inv", is_admin=False)
    user = users_service.create_invited_user(
        conn, draft, password=TEST_PASSWORD, hasher=FAKE_HASHER, app_version="v3.11.0"
    )
    assert _seen(conn, user.id) == "3.11.0"


def test_failed_create_leaves_no_row(conn: sqlite3.Connection) -> None:
    draft = users_service.build_draft(email="inv2@example.test", name="Inv", is_admin=False)
    before = conn.execute("SELECT COUNT(*) FROM whats_new_state").fetchone()[0]
    with pytest.raises(users_service.UserInputError):
        users_service.create_invited_user(
            conn, draft, password="", hasher=FAKE_HASHER, app_version="v3.11.0"
        )
    assert conn.execute("SELECT COUNT(*) FROM whats_new_state").fetchone()[0] == before


def test_first_admin_setup_writes_running_version(conn: sqlite3.Connection) -> None:
    settings = Settings(
        _env_file=None,
        env="test",
        cookie_secret="x" * 32,
        webauthn_rp_id="budget.example.test",
        webauthn_origin="https://budget.example.test",
        planner_setup_token_hash=hash_token(TOKEN),
    )
    draft = SetupDraft(
        email="boss@example.test",
        name="Boss",
        password=TEST_PASSWORD,
        password_confirm=TEST_PASSWORD,
    )
    admin = complete_setup(
        conn, settings, token=TOKEN, draft=draft, hasher=FAKE_HASHER, app_version="v3.11.0"
    )
    assert _seen(conn, admin.id) == "3.11.0"
