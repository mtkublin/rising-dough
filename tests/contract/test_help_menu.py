"""The header ? is a help menu with three rows and an extendable block (T-FB20, #260)."""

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
    assert button["aria-keyshortcuts"] == "?"


@covers("GET /ledger")
def test_menu_and_sheet_share_the_three_rows(client: TestClient) -> None:
    html = client.get("/ledger?view=actual").text
    menu = _html.resolve_one(html, rd_shell.help_menu)
    sheet = _html.resolve_one(html, rd_shell.help_sheet)
    for container in (menu, sheet):
        rows = [" ".join(el.get_text().split()) for el in container.select('[role="menuitem"]')]
        assert rows == ["keyboard shortcuts?", "send feedbackf", "your reports"]
    reports = menu.select_one('a[role="menuitem"]')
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
