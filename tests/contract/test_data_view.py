"""Every full page renders its feedback location key as ``<html data-view>`` (T-FB17a, #256).

The feedback dialog pre-fills "where" from this attribute; the keys are the registry in
``domain.feedback``. Ledger fragment ``data-view`` attributes (``actual``/``upcoming``) are
a different, older hook and stay as they are.
"""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup
from fastapi import FastAPI
from fastapi.testclient import TestClient

from budget_planner.domain.feedback import LOCATION_KEYS
from tests.contract.conftest import covers
from tests.contract.route_inventory import collect_routes

pytest_plugins = [
    "tests.contract.web_support_t_ut04b",
    "tests.contract.admin_support",
]  # client, anon_client, admin_client

PAGES = [
    ("/today", "today"),
    ("/ledger?view=actual", "ledger.actual"),
    ("/ledger?view=upcoming", "ledger.planned"),
    ("/ledger/recently-deleted", "ledger.recently_deleted"),
    ("/plan?tab=budget", "plan.budget"),
    ("/plan?tab=year", "plan.year"),
    ("/plan?tab=forecast", "plan.forecast"),
    ("/plan?tab=analytics", "plan.analytics"),
    ("/plan/rules", "ledger.recurring"),
    ("/accounts", "accounts.list"),
    ("/settings?tab=categories", "settings.categories"),
    ("/settings?tab=fx", "settings.currency_fx"),
    ("/settings?tab=prefs", "settings.preferences"),
    ("/settings/security", "settings.security"),
]


def _data_view(html: str) -> str | None:
    root = BeautifulSoup(html, "html.parser").find("html")
    value = root.get("data-view") if root is not None else None
    return value if isinstance(value, str) else None


@covers("GET /today")
@pytest.mark.parametrize(("path", "key"), PAGES)
def test_page_renders_its_location_key(client: TestClient, path: str, key: str) -> None:
    r = client.get(path)
    assert r.status_code == 200
    assert _data_view(r.text) == key
    assert key in LOCATION_KEYS


@covers("GET /auth/login")
def test_auth_page_renders_app_auth(anon_client: TestClient) -> None:
    r = anon_client.get("/auth/login")
    assert r.status_code == 200
    assert _data_view(r.text) == "app.auth"
    assert "app.auth" in LOCATION_KEYS


@covers("GET /ledger")
def test_ledger_fragment_keeps_its_own_data_view(client: TestClient) -> None:
    r = client.get("/ledger?view=actual", headers={"HX-Request": "true"})
    assert r.status_code == 200
    assert 'data-view="actual"' in r.text


# Routes that cannot render a page on their own: path parameters need a record id.
# Dev-only pages are not shipped. Everything else GET + "page" is rendered.
_EXEMPT_PREFIXES = ("/dev", "/debug", "/docs", "/redoc")  # dev-only and FastAPI framework pages


def _page_paths(app: FastAPI) -> list[tuple[str, str]]:
    return [
        (r.path, r.auth)
        for r in collect_routes(app)
        if r.method == "GET"
        and r.kind == "page"
        and "{" not in r.path
        and not r.path.startswith(_EXEMPT_PREFIXES)
    ]


def test_every_routed_html_page_renders_a_registered_key(
    admin_client: TestClient, anon_client: TestClient
) -> None:
    seen: dict[str, str] = {}
    for path, auth in _page_paths(admin_client.app):  # type: ignore[arg-type]  # TestClient.app is typed as ASGI
        c = anon_client if auth == "public" else admin_client
        r = c.get(path, follow_redirects=False)
        if "text/html" not in r.headers.get("content-type", "") or "<html" not in r.text:
            continue  # redirect, JSON, file or error body: not an HTML page
        key = _data_view(r.text)
        assert key in LOCATION_KEYS, (path, key)
        assert key is not None
        seen[path] = key
    assert seen["/today"] == "today"
    assert seen["/settings/users"] == "settings.users"
    assert len(seen) >= 8
