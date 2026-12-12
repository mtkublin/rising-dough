"""Settings → Preferences, Starter card: on / off render, the name, the error (T-GS19b, S1.9).

Bodies are read through ``tests.ui_map``; the stored values are the service values for the same
user. The handoff names resolve over the goals-starter pages.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

import pytest
from fastapi.testclient import TestClient

from budget_planner.services import preferences as svc
from budget_planner.web import settings_view
from tests.ui_map import _html, settings
from tests.ui_map.mockup import settings as mockup_settings
from tests.ui_map.mockup_routes import GOALS_ROOT

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, settings

PREFS = "/settings?tab=prefs"
STARTER_URL = "/settings/preferences/starter"
_PAGES = GOALS_ROOT / "pages" / "settings"


def _page(client: TestClient) -> str:
    response = client.get(PREFS)
    assert response.status_code == 200
    assert _html.count(response.text, settings.preferences_heading) == 1
    return response.text


def _name_value(body: str) -> str:
    return str(_html.resolve_one(body, settings.starter_name).get("value"))


def _checked(body: str, value: str) -> bool:
    return _html.resolve_one(body, settings.starter_option(value)).has_attr("checked")


def test_default_is_shown_with_the_name_levi(client: TestClient) -> None:
    body = _page(client)
    assert _html.count(body, settings.starter_form) == 1
    assert _checked(body, "shown") and not _checked(body, "hidden")
    assert _name_value(body) == "Levi"
    assert _html.text_of(body, settings.starter_group).split() == ["shown", "hidden"]


def test_hidden_render_has_no_name_field_but_keeps_the_name(
    client: TestClient, db: sqlite3.Connection
) -> None:
    svc.set_starter_preferences(db, 1, show=False, name="Bob")
    body = _page(client)
    assert _checked(body, "hidden") and not _checked(body, "shown")
    assert _html.count(body, settings.starter_name) == 0
    hidden = _html.resolve_one(body, settings.starter_form).find("input", {"name": "starter_name"})
    assert hidden is not None
    assert hidden.get("type") == "hidden"
    assert hidden.get("value") == "Bob"


def test_renamed_starter_shows_the_new_name(client: TestClient, db: sqlite3.Connection) -> None:
    saved = client.post(
        STARTER_URL,
        data={"show_starter": "on", "starter_name": "Bob"},
        headers={"HX-Request": "true"},
    )
    assert saved.status_code == 200
    body = _page(client)
    assert _name_value(body) == "Bob"
    assert _html.text_of(body, settings.starter_form).startswith("bob Goals and the bakery")
    assert svc.get_starter_name(db, 1) == "Bob"


def test_invalid_name_is_422_and_stored_value_unchanged(
    client: TestClient, db: sqlite3.Connection
) -> None:
    response = client.post(
        STARTER_URL, data={"show_starter": "on", "starter_name": ""}, headers={"HX-Request": "true"}
    )
    assert response.status_code == 422
    assert _html.text_of(response.text, settings.starter_name_error).startswith("▲ Name must be")
    assert svc.get_starter_name(db, 1) == "Levi"
    assert _name_value(_page(client)) == "Levi"


def test_field_error_is_rendered_under_the_name() -> None:
    context = settings_view.settings_page_context(
        {
            "active_tab": "prefs",
            "show_starter": True,
            "starter_name": "Levi",
            "starter_error": "starter name must be 1-24 characters",
        }
    )
    view = context["starter"]
    assert isinstance(view, settings_view.StarterPrefsView)
    assert view.error == "starter name must be 1-24 characters"
    assert view.caption == "levi"


def test_other_users_preferences_are_absent(client: TestClient, db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other') ON CONFLICT(id) DO NOTHING")
    db.commit()
    svc.set_starter_preferences(db, 2, show=False, name="Zed")
    body = _page(client)
    assert _name_value(body) == "Levi"
    assert "Zed" not in _html.page_text(body)
    assert _checked(body, "shown")


def test_other_tabs_have_no_starter_card(client: TestClient) -> None:
    response = client.get("/settings?tab=fx")
    assert _html.count(response.text, settings.starter_form) == 0


@pytest.mark.parametrize(
    ("page", "name_fields"),
    [("preferences.html", 1), ("preferences--starter-off.html", 0)],
)
def test_handoff_names_resolve(page: str, name_fields: int) -> None:
    html = (_PAGES / page).read_text(encoding="utf-8")
    assert _html.count(html, mockup_settings.starter_form) == 1
    assert _html.count(html, mockup_settings.starter_group) == 1
    for value in ("shown", "hidden"):
        assert _html.count(html, mockup_settings.starter_option(value)) == 1, value
    assert _html.count(html, mockup_settings.starter_name) == name_fields


def test_view_is_none_without_prefs_context() -> None:
    empty: Mapping[str, object] = {}
    assert settings_view.starter_prefs_view(empty) is None
