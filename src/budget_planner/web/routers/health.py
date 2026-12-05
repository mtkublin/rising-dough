"""Health & readiness endpoints (T-D01).

- ``GET /health`` → 200 iff the process is up. No DB, no auth.
- ``GET /ready``  → 200 iff the configured SQLite file opens and a trivial
  read succeeds; 503 otherwise (T-Q235: no per-probe ``integrity_check``).

- ``GET /health/fx`` → 200 iff every currency used by a live account has a
  recent cached rate (T-Q292, ADR-0146); 503 when stale, missing or unreadable,
  or when the refresh is disabled in production (T-Q307) or its task crashed
  (T-Q314, status ``refresh_crashed``).

- ``GET /health/replication`` → 200 iff the newest Litestream replica object is
  fresh (T-D144, ADR-0119); 503 when stale, missing or unreadable.

- ``GET /health/host`` and ``/health/host/warning`` → 200 unless disk, memory or
  15-min load is at the critical (resp. warning) threshold; 503 when degraded or
  unreadable, 200 ``disabled`` outside production (T-PR10, ADR-0155).

All routes stay outside any auth middleware (ADR-0033 §5) so Caddy, the
deploy pipeline, and the external uptime monitor can poll them without
credentials.
"""

from __future__ import annotations

import logging
import sqlite3
from typing import TYPE_CHECKING

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from budget_planner import clock
from budget_planner.adapters.host_stats import read_host_stats
from budget_planner.services import fx_health, host_health, replication_health
from budget_planner.services.connections import DB_ERRORS, get_connection, ping
from budget_planner.web import fx_refresh_task
from budget_planner.web.paths import GET_HEAD_METHODS

if TYPE_CHECKING:
    from budget_planner.config import Settings

router = APIRouter(tags=["health"])

_logger = logging.getLogger(__name__)


@router.api_route("/health", methods=list(GET_HEAD_METHODS), include_in_schema=False)
def health(request: Request) -> dict[str, str]:
    """Process liveness. Deliberately cheap — no DB, no logging."""
    return {"status": "ok", "version": request.app.version}


@router.api_route("/ready", methods=list(GET_HEAD_METHODS), include_in_schema=False)
def ready(request: Request) -> JSONResponse:
    """Readiness probe. 200 iff the DB opens and the schema answers a trivial read.

    Deliberately cheap (T-Q235, Q-035): no ``integrity_check`` per
    unauthenticated probe, and failures are logged, never echoed.
    """
    cfg: Settings = request.app.state.settings
    try:
        conn = get_connection(cfg)
        try:
            ping(conn)
        finally:
            conn.close()
    except DB_ERRORS as exc:
        _logger.warning("ready_probe_failed", exc_info=exc)
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "detail": "database unavailable"},
        )
    return JSONResponse(status_code=200, content={"status": "ready", "db": "ok"})


@router.api_route("/health/replication", methods=list(GET_HEAD_METHODS), include_in_schema=False)
def replication(request: Request) -> JSONResponse:
    """Replication freshness for the external monitor. No secrets in the body.

    Fail closed (503): the newest replica object is older than ``replication_max_age_hours``
    (default 26 h: the 24 h snapshot interval plus 2 h), or the probe status file is stale,
    missing or unreadable. 200 ``disabled`` when no status file is configured
    (ADR-0119, historical).
    """
    cfg: Settings = request.app.state.settings
    verdict = replication_health.check_status_file(
        cfg.replication_status_file,
        max_age_hours=cfg.replication_max_age_hours,
        now=clock.utc_now(),
    )
    return JSONResponse(status_code=200 if verdict.ok else 503, content=verdict.body())


@router.api_route("/health/fx", methods=list(GET_HEAD_METHODS), include_in_schema=False)
def fx_freshness(request: Request) -> JSONResponse:
    """FX cache freshness for the external monitor. Read-only, no user data.

    Counts the live accounts of all users (a host-level check, not a user view); 503 when a used
    currency has no rate or its newest rate is older than ``fx_max_rate_age_days`` (default 4:
    a weekend plus one holiday of NBP business-day tables) (ADR-0146, historical).
    """
    cfg: Settings = request.app.state.settings
    now = clock.utc_now()
    max_age = cfg.fx_max_rate_age_days
    if fx_refresh_task.TASK_NAME in getattr(request.app.state, "crashed_tasks", frozenset()):
        verdict = fx_health.crashed(max_age_days=max_age, now=now)
        return JSONResponse(status_code=503, content=verdict.body())
    try:
        conn = get_connection(cfg)
        try:
            verdict = fx_health.check(
                conn,
                base_currency=cfg.base_currency,
                refresh_active=cfg.daily_refresh_active(),
                refresh_required=cfg.env == "production",
                today=clock.today_local(cfg),
                max_age_days=max_age,
                now=now,
            )
        finally:
            conn.close()
    except (sqlite3.Error, OSError, ValueError) as exc:
        _logger.warning("fx_health_failed", exc_info=exc)
        verdict = fx_health.unavailable(max_age_days=max_age, now=now)
    return JSONResponse(status_code=200 if verdict.ok else 503, content=verdict.body())


@router.api_route("/health/host", methods=list(GET_HEAD_METHODS), include_in_schema=False)
def host_critical(request: Request) -> JSONResponse:
    """Host resources at the critical level for the external monitor (ADR-0155)."""
    verdict = host_health.check_for(
        request.app.state.settings, "critical", read=read_host_stats, checked_at=clock.utc_now()
    )
    return JSONResponse(status_code=200 if verdict.ok else 503, content=verdict.body())


@router.api_route("/health/host/warning", methods=list(GET_HEAD_METHODS), include_in_schema=False)
def host_warning(request: Request) -> JSONResponse:
    """Host resources at the warning level for the external monitor (ADR-0155)."""
    verdict = host_health.check_for(
        request.app.state.settings, "warning", read=read_host_stats, checked_at=clock.utc_now()
    )
    return JSONResponse(status_code=200 if verdict.ok else 503, content=verdict.body())
