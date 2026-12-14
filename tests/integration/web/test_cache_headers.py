"""T-MT95 — exact Cache-Control per response class (ADR-0078 §2)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration

CSS = "/static/rd/css/app.bundle.css"


def test_versioned_static_is_immutable(client: TestClient) -> None:
    r = client.get(f"{CSS}?v=3.8.1")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_unversioned_static_revalidates(client: TestClient) -> None:
    r = client.get(CSS)
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=0, must-revalidate"


def test_authenticated_page_is_no_store(client: TestClient) -> None:
    r = client.get("/today", follow_redirects=False)
    assert r.status_code < 400
    assert r.headers["cache-control"] == "no-store"


def test_login_page_is_not_given_a_static_policy(anon_client: TestClient) -> None:
    r = anon_client.get("/auth/login", follow_redirects=False)
    assert r.status_code == 200
    cc = r.headers.get("cache-control", "")
    assert "immutable" not in cc
    assert "max-age=31536000" not in cc


def test_non_static_route_with_version_query_is_never_immutable(
    client: TestClient, anon_client: TestClient
) -> None:
    page = client.get("/today?v=abc", follow_redirects=False)
    assert page.headers["cache-control"] == "no-store"
    login = anon_client.get("/auth/login?v=abc", follow_redirects=False)
    cc = login.headers.get("cache-control", "")
    assert "immutable" not in cc
    assert "max-age=31536000" not in cc


def test_static_404_with_version_query_is_not_long_lived(client: TestClient) -> None:
    r = client.get("/static/rd/css/does-not-exist.css?v=3.8.1")
    assert r.status_code == 404
    cc = r.headers.get("cache-control", "")
    assert "immutable" not in cc
    assert "max-age=31536000" not in cc
