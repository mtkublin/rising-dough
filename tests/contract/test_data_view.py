"""Every full page renders its feedback location key as ``<html data-view>`` (T-FB17a, #256).

The feedback dialog pre-fills "where" from this attribute; the keys are the registry in
``domain.feedback``. Ledger fragment ``data-view`` attributes (``actual``/``upcoming``) are
a different, older hook and stay as they are.
"""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.domain.feedback import LOCATION_KEYS
from tests.contract.conftest import covers

pytest_plugins = ["tests.contract.web_support_t_ut04b"]  # client, anon_client, raw_client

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


@covers("GET /login")
def test_auth_page_renders_app_auth(anon_client: TestClient) -> None:
    r = anon_client.get("/login")
    assert r.status_code == 200
    assert _data_view(r.text) == "app.auth"
    assert "app.auth" in LOCATION_KEYS


@covers("GET /ledger")
def test_ledger_fragment_keeps_its_own_data_view(client: TestClient) -> None:
    r = client.get("/ledger?view=actual", headers={"HX-Request": "true"})
    assert r.status_code == 200
    assert 'data-view="actual"' in r.text
