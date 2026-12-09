"""T-LU22: the palette "New entry" follows the page's ``new_entry_url`` like the top bar."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.ui_map import _html
from tests.ui_map.locator import role

pytestmark = pytest.mark.integration

_PALETTE_NEW = role("option", "New entry")


@pytest.mark.parametrize(
    ("url", "href"),
    [
        ("/ledger", "/add?when=happened&dialog=1"),
        ("/ledger?view=upcoming", "/add?when=planned&dialog=1"),
        ("/plan/rules", "/add?when=repeats&dialog=1"),
    ],
)
def test_palette_new_entry_uses_the_pages_entry_url(
    client: TestClient, url: str, href: str
) -> None:
    option = _html.resolve_one(client.get(url).text, _PALETTE_NEW)
    assert option["data-href"] == href
    assert option["data-hx-get"] == href
