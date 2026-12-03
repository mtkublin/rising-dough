"""T-PR10 / ADR-0155: GET /health/host and /health/host/warning."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from budget_planner.adapters.host_stats import HostStats, HostStatsUnavailable
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import apply_migrations
from budget_planner.web.app import create_app
from budget_planner.web.routers import health

_PATHS = {"critical": "/health/host", "warning": "/health/host/warning"}


def _client(tmp_path: Path, *, enabled: bool | None) -> TestClient:
    db_url = f"sqlite:///{(tmp_path / 'h.sqlite').as_posix()}"
    cfg = Settings(_env_file=None, database_url=db_url, host_health_enabled=enabled)
    conn = get_connection(cfg)
    try:
        apply_migrations(conn)
    finally:
        conn.close()
    return TestClient(create_app(settings=cfg))


def _stats(*, used_pct: int = 50, mem_avail_pct: int = 50, load15: float = 0.0) -> HostStats:
    return HostStats(
        disk_blocks=100,
        disk_avail_blocks=100 - used_pct,
        mem_total_kb=100,
        mem_available_kb=mem_avail_pct,
        load15=load15,
        cpu_count=1,
    )


def _patch(monkeypatch: pytest.MonkeyPatch, stats: HostStats) -> None:
    monkeypatch.setattr(health, "read_host_stats", lambda _path: stats)


def _no_read(_path: str) -> HostStats:
    raise AssertionError("disabled path must not read the host")


@pytest.mark.parametrize("level", ["critical", "warning"])
def test_disabled_is_200_and_does_not_read_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    monkeypatch.setattr(health, "read_host_stats", _no_read)
    r = _client(tmp_path, enabled=None).get(_PATHS[level])  # env=test -> derived off
    assert r.status_code == 200
    assert r.json()["status"] == "disabled"
    assert r.json()["level"] == level
    assert r.json()["failed"] == []
    assert r.headers["content-type"].startswith("application/json")


@pytest.mark.parametrize("level", ["critical", "warning"])
def test_ok_is_200(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: str) -> None:
    _patch(monkeypatch, _stats())
    r = _client(tmp_path, enabled=True).get(_PATHS[level], follow_redirects=False)
    assert r.status_code == 200
    body = r.json()
    assert (body["status"], body["level"], body["failed"]) == ("ok", level, [])
    assert set(body) == {"status", "level", "failed", "checked_at"}


def test_warning_level_trips_before_critical(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch(monkeypatch, _stats(used_pct=85, mem_avail_pct=10, load15=2.0))
    client = _client(tmp_path, enabled=True)
    warn = client.get("/health/host/warning")
    assert warn.status_code == 503
    assert warn.json()["failed"] == ["disk", "memory", "load"]
    assert warn.json()["status"] == "degraded"
    crit = client.get("/health/host")
    assert (crit.status_code, crit.json()["status"], crit.json()["failed"]) == (200, "ok", [])


def test_degraded_critical_is_503_with_names_and_no_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _patch(monkeypatch, _stats(used_pct=93, mem_avail_pct=50, load15=0.5))
    with caplog.at_level("WARNING"):
        r = _client(tmp_path, enabled=True).get("/health/host")
    assert r.status_code == 503
    assert r.json()["failed"] == ["disk"]
    assert r.json()["level"] == "critical"
    assert set(r.json()) == {"status", "level", "failed", "checked_at"}
    assert all(isinstance(v, str | list) for v in r.json().values())
    assert any("host_health_degraded" in m for m in caplog.messages)


@pytest.mark.parametrize("level", ["critical", "warning"])
def test_unreadable_is_503(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: str) -> None:
    def boom(_path: str) -> HostStats:
        raise HostStatsUnavailable("no proc")

    monkeypatch.setattr(health, "read_host_stats", boom)
    r = _client(tmp_path, enabled=True).get(_PATHS[level])
    assert (r.status_code, r.json()["status"], r.json()["failed"]) == (503, "unreadable", [])


@pytest.mark.parametrize("level", ["critical", "warning"])
def test_head_matches_get_with_empty_body(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    client = _client(tmp_path, enabled=True)
    _patch(monkeypatch, _stats())
    ok = client.head(_PATHS[level])
    assert ok.status_code == client.get(_PATHS[level]).status_code == 200
    assert ok.content == b""
    _patch(monkeypatch, _stats(used_pct=99))
    bad = client.head(_PATHS[level])
    assert bad.status_code == client.get(_PATHS[level]).status_code == 503
    assert bad.content == b""
