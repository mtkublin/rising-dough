"""The guide card's announcement (#763): the aside is not live, one status region says the step."""

from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id, by_testid

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

CARD = by_id("guide-card")
LIVE = by_id("guide-live")
TITLE = by_id("guide-card-title")
TOP = by_testid("guide-top-line")
HX = {"HX-Request": "true", "HX-Current-URL": "https://testserver/today"}


def _start(client: TestClient) -> None:
    resp = client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    assert resp.status_code == 303


@covers("GET /guide/card")
def test_card_swap_carries_the_live_line_out_of_band_and_the_aside_is_not_live(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start(client)
    resp = client.get("/guide/card", headers=HX)
    aside = _html.resolve_one(resp.text, CARD).find("aside")
    assert aside is not None
    assert not aside.has_attr("aria-live")
    live = _html.resolve_one(resp.text, LIVE)
    top = _html.text_of(resp.text, TOP)
    title = _html.text_of(resp.text, TITLE)
    assert live.get("hx-swap-oob") == "true"
    assert live.get("role") == "status"
    assert _html.text_of(resp.text, LIVE) == f"{top}. {title}"
    assert top.startswith("1 of ")


def test_page_renders_the_live_region_outside_the_card_with_the_same_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _start(client)
    page = client.get("/today").text
    top = _html.text_of(page, TOP)
    title = _html.text_of(page, TITLE)
    live = _html.resolve_one(page, LIVE)
    assert not live.has_attr("hx-swap-oob")
    assert live.find_parent(id="guide-root") is None
    assert _html.text_of(page, LIVE) == f"{top}. {title}"
    assert _html.resolve_one(page, TITLE).get("tabindex") == "-1"
    assert _html.count(page, LIVE) == 1
