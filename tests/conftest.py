"""Root pytest conftest — environment pinning for the suite.

Pytest imports ``budget_planner.web.app`` through transitive imports in
most test modules. That module instantiates ``create_app()`` which in
turn calls ``get_settings()``. Under the default (``BUDGET_ENV=dev``)
the config emits a ``UserWarning`` about the dev cookie-secret fallback,
and the pytest ``filterwarnings = ["error"]`` policy turns that into a
collection-time error.

Pin ``BUDGET_ENV=test`` at import time so test runs stay quiet. Tests
that need to assert on dev / production behaviour override via
``monkeypatch`` in their own body.
"""

from __future__ import annotations

import os

# G10: unconditional (not setdefault): an inherited BUDGET_ENV=prod must never reach the suite.
os.environ["BUDGET_ENV"] = "test"
# T-Q291: the web-edge bcrypt provider reads its cost from Settings; production stays 12.
os.environ["BUDGET_BCRYPT_ROUNDS"] = "4"

# Imported after the env pin: ``tests.db_template`` pulls in the app config.
import functools
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import fastapi.dependencies.utils as fastapi_dependency_utils
import pytest
from fastapi.testclient import TestClient

from budget_planner import clock, config as config_module
from budget_planner.config import Settings, get_settings
from budget_planner.db.connection import get_connection
from tests.auth_support import FAST_ROUNDS
from tests.db_template import build_template, copy_template, db_path_of, sqlite_url
from tests.e2e.mockup_target import pytest_addoption as _mockup_addoption
from tests.worker_cap import auto_workers

# T-CS08: every web test builds a fresh app, and FastAPI re-analyses every
# endpoint signature on that app's first request (~35% of ~87 ms CPU per app).
# The analysis is a pure function of the endpoint callable, so cache it for the
# test process. Production keeps FastAPI's own behaviour.
fastapi_dependency_utils.get_typed_signature = functools.cache(
    fastapi_dependency_utils.get_typed_signature
)


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register ``--target`` (T-UT09) for every test; the e2e fixtures read it."""
    _mockup_addoption(parser)


_PROD_DB = (Path(__file__).resolve().parents[1] / "data" / "budget.sqlite").resolve()
_REAL_CONNECT = sqlite3.connect


def _is_prod_db(database: object) -> bool:
    if not isinstance(database, str | Path):
        return False
    target = str(database)
    return not target.startswith(("file:", ":memory:")) and Path(target).resolve() == _PROD_DB


def _guarded_connect(database: Any, *args: Any, **kwargs: Any) -> sqlite3.Connection:
    """G10 tripwire: refuse ``<repo>/data/budget.sqlite`` (cwd-independent, any spelling)."""
    if _is_prod_db(database):
        raise RuntimeError(
            "tests must never open the production database data/budget.sqlite "
            "(CLAUDE.md Databases, ADR-0130 G10)"
        )
    connection: sqlite3.Connection = _REAL_CONNECT(database, *args, **kwargs)
    return connection


@pytest.fixture(scope="session", autouse=True)
def _prod_db_tripwire() -> Iterator[None]:
    """G10: wrap ``sqlite3.connect`` for the session so no test can open the production file."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sqlite3, "connect", _guarded_connect)
        yield


@pytest.fixture(scope="session", autouse=True)
def _session_db_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """T-Q231: default every test to a session temp DB, never the production DB.

    Sets ``BUDGET_DATABASE_URL`` to a session scratch path, unsets the
    ``BUDGET_PLANNER_ADMIN_*`` bootstrap vars, and fails loudly if the settings
    still resolve to the production file. Tests with their own temp DB override
    via ``monkeypatch`` as before.
    """
    scratch = tmp_path_factory.mktemp("session_db") / "session.sqlite"
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("BUDGET_DATABASE_URL", sqlite_url(scratch))
        for key in [k for k in os.environ if k.startswith("BUDGET_PLANNER_ADMIN_")]:
            mp.delenv(key)
        get_settings.cache_clear()
        resolved = db_path_of(Settings()).resolve()
        if resolved == _PROD_DB:
            pytest.exit(
                f"T-Q231: test settings resolve to the production DB {_PROD_DB} "
                "(CLAUDE.md Databases); refusing to run the suite.",
                returncode=2,
            )
        yield
        get_settings.cache_clear()


# T-Q311 (ADR-0140 amendment 2026-11-23): every test runs under a frozen app clock.
DEFAULT_TEST_NOW = "2026-11-21T12:00:00Z"
TEST_NOW_ENV = "BUDGET_TEST_NOW"


def suite_now() -> datetime:
    """The suite-wide frozen instant: ``BUDGET_TEST_NOW`` (ISO, UTC) or the stable default."""
    raw = os.environ.get(TEST_NOW_ENV) or DEFAULT_TEST_NOW
    instant = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=UTC)
    return instant.astimezone(UTC)


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_auto_num_workers(config: pytest.Config) -> int | None:
    """``-n auto`` in a linked git worktree runs 2 workers (ADR-0150 §6); else xdist decides."""
    return auto_workers(config.rootpath)


def pytest_configure(config: pytest.Config) -> None:
    """Fail fast on an unparseable ``BUDGET_TEST_NOW`` instead of per test."""
    suite_now()


@pytest.fixture(autouse=True)
def _frozen_clock(request: pytest.FixtureRequest) -> Iterator[None]:
    """Run each test with ``clock.frozen(suite_now())`` unless it is marked ``real_clock``."""
    if request.node.get_closest_marker("real_clock") is not None:
        yield
        return
    with clock.frozen(suite_now()):
        yield


@pytest.fixture
def pinned_default_clock() -> Iterator[None]:
    """Pin the app clock to ``DEFAULT_TEST_NOW`` for a test whose fixtures hard-code dates.

    Use it as ``pytestmark = pytest.mark.usefixtures("pinned_default_clock")``: the dates are
    relative to that day, so the shifted-clock CI matrix must not move them.
    """
    instant = datetime.fromisoformat(DEFAULT_TEST_NOW.replace("Z", "+00:00"))
    with clock.frozen(instant):
        yield


@pytest.fixture(scope="session")
def migrated_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One fully migrated DB per pytest process (T-CS02); copy, never open it."""
    return build_template(tmp_path_factory.mktemp("template") / "migrated.sqlite")


@pytest.fixture
def migrated_db(migrated_template: Path, tmp_path: Path) -> Path:
    """Path to this test's own copy of the migrated template (``tmp_path/db.sqlite``)."""
    return copy_template(migrated_template, tmp_path / "db.sqlite")


@pytest.fixture(autouse=True)
def _suite_bcrypt_floor(monkeypatch: pytest.MonkeyPatch) -> None:
    """T-Q291: the suite pins ``BUDGET_BCRYPT_ROUNDS=4`` for speed, so lower the production floor.

    ``tests/unit/test_config.py`` restores the real floor to assert it.
    """
    monkeypatch.setattr(config_module, "PRODUCTION_MIN_BCRYPT_ROUNDS", FAST_ROUNDS)


# #411: a git hook (pre-commit) runs the suite with git's repository-local variables exported,
# GIT_INDEX_FILE among them in a worktree. A test's scratch `git init` repo inherited them and
# wrote its paths into the real index. The union of `git rev-parse --local-env-vars` lists.
GIT_LOCAL_ENV_VARS = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_CONFIG",
    "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_COUNT",
    "GIT_OBJECT_DIRECTORY",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_GRAFT_FILE",
    "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_SHALLOW_FILE",
    "GIT_COMMON_DIR",
)


def clear_git_local_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Drop git's repository-local variables, so every ``git`` finds its repo from its cwd."""
    for name in GIT_LOCAL_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _no_inherited_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_git_local_env(monkeypatch)


# T-Q312 (ADR-0065 amendment 2026-11-23): unsafe requests must be same-origin. Starlette's
# TestClient sends neither ``Origin`` nor ``Sec-Fetch-Site``, so every client defaults to
# the app's configured public origin. A test that needs the header absent passes
# ``headers={NO_ORIGIN_HEADER: "1"}``; one that sets ``Origin`` or ``Sec-Fetch-Site`` wins.
NO_ORIGIN_HEADER = "X-Test-No-Origin"
_ORIGIN_HEADERS = frozenset({"origin", "sec-fetch-site"})
_REAL_CLIENT_REQUEST = TestClient.request


def _app_settings(app: Any) -> Any:
    """``app.state.settings`` of the FastAPI app, looking through wrapping ASGI middleware."""
    for _ in range(8):
        settings = getattr(getattr(app, "state", None), "settings", None)
        if settings is not None:
            return settings
        app = getattr(app, "app", None)
    return None


def _request_with_origin(self: TestClient, method: str, url: Any, *args: Any, **kwargs: Any) -> Any:
    headers = {str(k): v for k, v in dict(kwargs.get("headers") or {}).items()}
    skip = headers.pop(NO_ORIGIN_HEADER, None) is not None
    settings = _app_settings(self.app)
    if not skip and settings is not None and not _ORIGIN_HEADERS & {k.lower() for k in headers}:
        headers["Origin"] = settings.webauthn_origin
    kwargs["headers"] = headers
    return _REAL_CLIENT_REQUEST(self, method, url, *args, **kwargs)


@pytest.fixture(scope="session", autouse=True)
def _default_same_origin() -> Iterator[None]:
    """T-Q312: give every TestClient request the app's public ``Origin`` unless it sets one."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(TestClient, "request", _request_with_origin)
        yield


@pytest.fixture
def conn(migrated_db: Path) -> Iterator[sqlite3.Connection]:
    """T-Q259: one connection to this test's own migrated DB copy (``migrated_db``)."""
    settings = Settings(_env_file=None, database_url=sqlite_url(migrated_db))
    c = get_connection(settings)
    try:
        yield c
    finally:
        c.close()
