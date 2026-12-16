"""The header ⋮ is a menu: help rows, separator, settings, sign out (T-FB20, T-MT82)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html, rd_shell

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db


@covers("GET /ledger")
def test_header_help_button_is_a_menu_button(client: TestClient) -> None:
    html = client.get("/ledger?view=actual").text
    button = _html.resolve_one(html, rd_shell.help_button)
    assert button["data-js"] == "help-menu"
    assert button["aria-haspopup"] == "menu"
    assert button["aria-controls"] == "help-menu"
    assert button.get("aria-keyshortcuts") is None
    assert button["aria-label"] == "Menu"


@covers("GET /ledger")
def test_menu_and_sheet_share_the_rows(client: TestClient) -> None:
    html = client.get("/ledger?view=actual").text
    menu = _html.resolve_one(html, rd_shell.help_menu)
    sheet = _html.resolve_one(html, rd_shell.help_sheet)
    for container in (menu, sheet):
        rows = [" ".join(el.get_text().split()) for el in container.select('[role="menuitem"]')]
        assert rows == [
            "tour this page",
            "take the guide",
            "keyboard shortcuts?",
            "send feedbackf",
            "your reports",
            "settingsg s",
            "sign out",
        ]
        assert len(container.select("hr.rd-menu__sep")) == 1
        logout = container.select_one('form[action="/auth/logout"]')
        assert logout is not None
        assert logout["method"] == "post"
        assert logout.select_one('input[name="_csrf_token"]') is not None
    caption = _html.resolve_one(html, rd_shell.help_sheet_caption)
    assert caption.get_text() == "MENU"
    reports = menu.select_one('a[role="menuitem"][href="/settings/feedback"]')
    assert reports is not None
    assert reports["href"] == "/settings/feedback"
    feedback_row = menu.select_one('[data-js="feedback-open"]')
    assert feedback_row is not None
    assert feedback_row["aria-keyshortcuts"] == "f"


@covers("GET /ledger")
def test_shortcut_sheet_lists_the_feedback_key(client: TestClient) -> None:
    html = client.get("/ledger?view=actual").text
    keys = _html.resolve_one(html, rd_shell.shortcuts)
    keys_col = [" ".join(el.get_text().split()) for el in keys.select("dt")]
    names_col = [" ".join(el.get_text().split()) for el in keys.select("dd")]
    assert dict(zip(keys_col, names_col, strict=True))["f"] == "Send feedback"
