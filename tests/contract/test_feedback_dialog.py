"""The global feedback dialog renders on a page with its copy and fields (T-FB21, #261)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from tests.contract.conftest import covers
from tests.ui_map import _html, feedback

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

PUBLIC_NOTICE = (
    "Title and details are posted as a public GitHub issue. Your e-mail and name are not."
)
PUBLIC_HINT = "Amounts, names and notes are masked. The page layout goes public with your report."
PRIVATE_NOTICE = (
    "Title and details go to the developers as a GitHub issue. Your e-mail and name are not sent."
)
PRIVATE_HINT = (
    "Amounts, names and notes are masked. The page layout goes to the developers with your report."
)


@pytest.fixture(params=[True, False], ids=["public", "private"])
def repo_public(request: pytest.FixtureRequest) -> bool:
    return bool(request.param)


@pytest.fixture
def settings(tmp_path: Path, repo_public: bool) -> Settings:
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{(tmp_path / 'web.sqlite').as_posix()}",
        feedback_repo_public=repo_public,
    )


@covers("GET /ledger")
def test_dialog_copy_follows_repo_visibility(client: TestClient, repo_public: bool) -> None:
    html = client.get("/ledger?view=actual").text
    notice, hint = (PUBLIC_NOTICE, PUBLIC_HINT) if repo_public else (PRIVATE_NOTICE, PRIVATE_HINT)
    assert _html.text_of(html, feedback.public_notice) == notice
    assert _html.text_of(html, feedback.attach_hint) == hint


@covers("GET /ledger")
def test_dialog_fields_and_defaults(client: TestClient) -> None:
    html = client.get("/ledger?view=actual").text
    soup_dialog = _html.resolve_one(html, feedback.dialog)
    assert soup_dialog.name == "dialog"
    assert _html.resolve_one(html, feedback.type_bug).has_attr("checked")
    assert not _html.resolve_one(html, feedback.type_feature).has_attr("checked")
    assert _html.resolve_one(html, feedback.title)["maxlength"] == "120"
    assert _html.resolve_one(html, feedback.details)["maxlength"] == "4000"
    assert not _html.resolve_one(html, feedback.attach).has_attr("checked")
    assert _html.resolve_one(html, feedback.where)["value"] == "ledger · actual"
    selected = [
        o for o in _html.resolve(html, feedback.where_options) if o["aria-selected"] == "true"
    ]
    assert [o["data-value"] for o in selected] == ["ledger.actual"]
    keys = [o["data-value"] for o in _html.resolve(html, feedback.where_options)]
    assert "today.goals" not in keys  # unshipped locations are not offered
    assert "app.other" in keys
    assert _html.text_of(html, feedback.send) == "[ send ]"


@covers("GET /ledger")
def test_discard_confirm_sits_where_the_package_draws_it(client: TestClient) -> None:
    """The confirm carries the package's desktop modifier (discard.html: 200 px from the top)."""
    html = client.get("/ledger?view=actual").text
    confirm = _html.resolve_one(html, feedback.discard_dialog)
    assert confirm["class"] == [
        "rd-dialog",
        "rd-dialog--confirm",
        "rd-fb-confirm",
        "rd-fb-confirm--desk",
    ]
