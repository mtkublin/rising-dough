"""T-FB18: ``POST /feedback`` alone takes a snapshot-sized body; CSRF still guards it."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.limits import FEEDBACK_MAX_BODY_BYTES, MAX_BODY_BYTES
from budget_planner.web.middleware.body_limit import body_limit_middleware
from budget_planner.web.middleware.csrf import CSRF_FORM_FIELD, csrf_middleware

_KIB = 1024


async def _ok(request: Request) -> PlainTextResponse:
    await request.body()
    return PlainTextResponse("ok")


@pytest.fixture
def body_client() -> Iterator[TestClient]:
    app = Starlette(
        routes=[Route("/feedback", _ok, methods=["POST"]), Route("/x", _ok, methods=["POST"])]
    )
    app.add_middleware(body_limit_middleware)
    with TestClient(app) as c:
        yield c


def test_other_path_413_at_limit_plus_one(body_client: TestClient) -> None:
    assert body_client.post("/x", content=b"a" * MAX_BODY_BYTES).status_code == 200
    r = body_client.post("/x", content=b"a" * (MAX_BODY_BYTES + 1))
    assert r.status_code == 413
    assert r.json() == {"detail": f"request body exceeds {MAX_BODY_BYTES} bytes"}


def test_300_kib_other_path_413(body_client: TestClient) -> None:
    assert body_client.post("/x", content=b"a" * (300 * _KIB)).status_code == 413


def test_feedback_accepts_up_to_600_kib(body_client: TestClient) -> None:
    assert FEEDBACK_MAX_BODY_BYTES == 600 * _KIB
    assert body_client.post("/feedback", content=b"a" * FEEDBACK_MAX_BODY_BYTES).status_code == 200


def test_feedback_413_above_limit(body_client: TestClient) -> None:
    r = body_client.post("/feedback", content=b"a" * (FEEDBACK_MAX_BODY_BYTES + 1))
    assert r.status_code == 413
    assert r.json() == {"detail": f"request body exceeds {FEEDBACK_MAX_BODY_BYTES} bytes"}


def test_feedback_413_when_chunked(body_client: TestClient) -> None:
    def chunks() -> Iterator[bytes]:
        yield b"a" * FEEDBACK_MAX_BODY_BYTES
        yield b"a"

    assert body_client.post("/feedback", content=chunks()).status_code == 413


def test_non_post_feedback_keeps_default_limit() -> None:
    app = Starlette(routes=[Route("/feedback", _ok, methods=["PUT"])])
    app.add_middleware(body_limit_middleware)
    with TestClient(app) as c:
        assert c.put("/feedback", content=b"a" * (MAX_BODY_BYTES + 1)).status_code == 413


@pytest.fixture
def csrf_client() -> Iterator[TestClient]:
    app = Starlette(routes=[Route("/feedback", _ok, methods=["GET", "POST"])])
    app.add_middleware(csrf_middleware)
    app.add_middleware(body_limit_middleware)
    app.state.settings = Settings(_env_file=None, env="dev", cookie_secret="x" * 32)
    with TestClient(app, base_url="http://testserver") as c:
        yield c


def _multipart(client: TestClient, token: str | None) -> int:
    data = {CSRF_FORM_FIELD: token} if token is not None else {}
    files = {"snapshot": ("snapshot.json", b"x" * (550 * _KIB), "application/json")}
    return client.post("/feedback", data=data, files=files).status_code


def test_csrf_accepts_token_with_550_kib_part(csrf_client: TestClient) -> None:
    csrf_client.get("/feedback")
    token = csrf_client.cookies.get("csrf")
    assert token
    assert _multipart(csrf_client, token) == 200


def test_csrf_rejects_missing_token_with_403(csrf_client: TestClient) -> None:
    csrf_client.get("/feedback")
    assert _multipart(csrf_client, None) == 403
