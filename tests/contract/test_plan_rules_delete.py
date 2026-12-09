"""Contract tests: the delete-rule dialog and action of Plan > Rules (T-LU21, ADR-0106).

Status, redirect and auth only; the soft delete, audit row and the second user's 404 are asserted in
``tests/integration/web/test_plan_rules_expanded.py``.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.contract.conftest import covers

pytest_plugins = ("tests.contract.test_plan_support",)


@covers("GET /plan/rules/{rule_id}/delete")
def test_delete_dialog_redirects_anonymous_visitors_to_login(anon_client: TestClient) -> None:
    r = anon_client.get("/plan/rules/1/delete", follow_redirects=False)

    assert r.status_code == 302
    assert r.headers["location"].startswith("/auth/login?next=")


@covers("POST /plan/rules/{rule_id}/delete")
@pytest.mark.parametrize("path", ["/plan/rules/1/delete"])
def test_delete_action_refuses_anonymous_visitors(anon_client: TestClient, path: str) -> None:
    r = anon_client.post(path, follow_redirects=False)

    assert r.status_code in {302, 403}


@covers("GET /plan/rules/{rule_id}/delete", "POST /plan/rules/{rule_id}/delete")
def test_delete_of_an_unknown_rule_is_404(client: TestClient) -> None:
    assert client.get("/plan/rules/99999/delete").status_code == 404
    assert client.post("/plan/rules/99999/delete").status_code == 404


@covers("POST /recurring/{rule_id}/restore")
def test_restore_refuses_anonymous_visitors_and_404s_an_unknown_rule(
    anon_client: TestClient, client: TestClient
) -> None:
    anon = anon_client.post("/recurring/1/restore", follow_redirects=False)

    assert anon.status_code in {302, 403}
    assert client.post("/recurring/99999/restore").status_code == 404
