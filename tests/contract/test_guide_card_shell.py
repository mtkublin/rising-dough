"""Contract tests for the guide card in the page shell (#338, ADR-0192)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

CARD = by_id("guide-card")
HOST = by_id("guide-root")
HX = {"HX-Request": "true"}


@covers("GET /today")
def test_shell_has_the_refetching_host_and_no_card_before_the_guide(client: TestClient) -> None:
    client.post("/guide/tours/auto", data={"tours": "off"})  # a first-visit tour is not the guide
    body = client.get("/today").text
    assert _html.exists(body, HOST)
    assert not _html.exists(body, CARD)


@covers("GET /today")
def test_shell_renders_the_running_card_on_a_full_page(client: TestClient) -> None:
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    body = client.get("/today").text
    assert _html.exists(body, CARD)
    assert 'data-guide-step="account"' in body  # v2 opens on step 1, the account
    assert 'hx-get="/guide/card"' in body


@covers("GET /today")
def test_paused_guide_shows_no_card(client: TestClient) -> None:
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    client.post("/guide/pause", headers=HX)
    assert not _html.exists(client.get("/today").text, CARD)


@pytest.mark.parametrize("route", ["/accounts", "/ledger"])
@covers("GET /accounts", "GET /ledger")
def test_card_shows_on_other_pages(client: TestClient, route: str) -> None:
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    assert _html.exists(client.get(route).text, CARD)


@pytest.mark.parametrize(
    ("step", "ring"),
    [
        ("pay", "kind-repeats"),
        ("bill", "kind-repeats"),
        ("entry", "kind-happened"),
        ("planned", "kind-planned"),
    ],
)
@covers("GET /ledger", "POST /guide/skip")
def test_the_card_carries_the_kind_tab_the_dialog_rings(
    client: TestClient, step: str, ring: str
) -> None:
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    body = client.get("/ledger").text
    for _ in range(15):
        if f'data-guide-step="{step}"' in body:
            break
        client.post("/guide/skip", headers=HX)
        body = client.get("/ledger").text
    assert f'data-guide-step="{step}"' in body
    assert f'data-guide-dialog-ring="{ring}"' in body
