"""The header ⋮ is a menu: help rows, separator, settings, sign out (T-FB20, T-MT82)."""

from __future__ import annotations

from bs4 import BeautifulSoup, Tag
from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html, rd_shell

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

_MENU_NAMES = [
    "tour this page",
    "take the guide",
    "keyboard shortcuts",
    "send feedback",
    "your reports",
    "settings",
    "sign out",
]


def _accessible_name(row: Tag) -> str:
    """The name a screen reader reads: aria-hidden subtrees (the kbd chips) drop out."""
    copy = BeautifulSoup(str(row), "html.parser")
    for hidden in copy.select('[aria-hidden="true"]'):
        hidden.decompose()
    root = copy.find(True)
    assert isinstance(root, Tag)
    return _html.accessible_name(root)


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
        items = container.select('[role="menuitem"]')
        assert [_accessible_name(el) for el in items] == _MENU_NAMES
        for name in ("keyboard shortcuts", "send feedback", "settings"):
            row = next(el for el in items if _accessible_name(el) == name)
            chip = row.select_one("kbd.rd-kbd")
            assert chip is not None
            assert chip.get("aria-hidden") == "true"
            assert chip.get_text() in {"?", "f", "g s"}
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
    shortcuts_row = menu.select_one('[data-js="shortcuts-open"]')
    assert shortcuts_row is not None
    assert shortcuts_row["aria-keyshortcuts"] == "?"
    settings_row = menu.select_one('a[role="menuitem"][href="/settings"]')
    assert settings_row is not None
    assert settings_row["aria-keyshortcuts"] == "g s"


@covers("GET /ledger")
def test_shortcut_sheet_lists_the_feedback_key(client: TestClient) -> None:
    html = client.get("/ledger?view=actual").text
    keys = _html.resolve_one(html, rd_shell.shortcuts)
    keys_col = [" ".join(el.get_text().split()) for el in keys.select("dt")]
    names_col = [" ".join(el.get_text().split()) for el in keys.select("dd")]
    assert dict(zip(keys_col, names_col, strict=True))["f"] == "Send feedback"
