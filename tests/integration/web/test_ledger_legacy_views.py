"""T-LU22: bookmarks of the removed Ledger planned and recurring views reach Upcoming."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("query", "location"),
    [
        ("view=planned", "/ledger?view=upcoming&type=planned"),
        ("view=recurring", "/ledger?view=upcoming&type=recurring"),
        (
            "view=planned&account_id=3&q=rent&junk=1",
            "/ledger?view=upcoming&type=planned&account_id=3&q=rent",
        ),
        (
            "view=recurring&category_id=7&all=1",
            "/ledger?view=upcoming&all=1&type=recurring&category_id=7",
        ),
    ],
)
def test_removed_views_redirect_to_upcoming_of_that_type(
    client: TestClient, query: str, location: str
) -> None:
    r = client.get(f"/ledger?{query}", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == location


def test_an_unknown_view_is_still_rejected(client: TestClient) -> None:
    assert client.get("/ledger?view=nope", follow_redirects=False).status_code == 422
