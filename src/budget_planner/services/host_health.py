"""Host resource health decision (T-PR10, ADR-0174).

Pure: the adapter reads the numbers, this module judges them. Fail closed: a
host that cannot say how many CPUs it has is ``unreadable``. The body never
carries measured values (the path is public); the router logs them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Protocol

from budget_planner.adapters.host_stats import HostStats, HostStatsUnavailable

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

_logger = logging.getLogger(__name__)

#: Denominator of the ``*_pct`` settings (a share of a whole, not money).
PERCENT_DENOMINATOR = 100

Level = Literal["warning", "critical"]

CHECK_ORDER = ("disk", "memory", "load")


class HostHealthSettings(Protocol):
    """The ``Settings`` slice the host check needs (keeps services off ``config``)."""

    @property
    def host_disk_warn_pct(self) -> float: ...

    @property
    def host_disk_crit_pct(self) -> float: ...

    @property
    def host_mem_avail_warn_pct(self) -> float: ...

    @property
    def host_mem_avail_crit_pct(self) -> float: ...

    @property
    def host_load_warn_ratio(self) -> float: ...

    @property
    def host_load_crit_ratio(self) -> float: ...

    @property
    def host_disk_path(self) -> str: ...

    def host_health_active(self) -> bool: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class HostThresholds:
    """Warning and critical limits (ADR-0174 §2). Disk in %, memory-available in %."""

    disk_warn_pct: float
    disk_crit_pct: float
    mem_avail_warn_pct: float
    mem_avail_crit_pct: float
    load_warn_ratio: float
    load_crit_ratio: float


@dataclass(frozen=True, slots=True, kw_only=True)
class HostHealth:
    """Verdict for ``GET /health/host[/warning]``. ``ok`` maps to HTTP 200."""

    ok: bool
    status: str
    level: Level
    failed: tuple[str, ...]
    checked_at: str

    def body(self) -> dict[str, object]:
        return {
            "status": self.status,
            "level": self.level,
            "failed": list(self.failed),
            "checked_at": self.checked_at,
        }


def disabled(level: Level, checked_at: datetime) -> HostHealth:
    """Not production (or switched off): nothing to alert on."""
    return HostHealth(
        ok=True, status="disabled", level=level, failed=(), checked_at=checked_at.isoformat()
    )


def unreadable(level: Level, checked_at: datetime) -> HostHealth:
    """The host numbers could not be read: fail closed."""
    return HostHealth(
        ok=False, status="unreadable", level=level, failed=(), checked_at=checked_at.isoformat()
    )


def measures(stats: HostStats) -> dict[str, float] | None:
    """The three measures (disk used %, memory available %, load per CPU), or ``None``."""
    if (
        not stats.cpu_count
        or stats.cpu_count < 1
        or stats.disk_blocks <= 0
        or stats.mem_total_kb <= 0
    ):
        return None
    return {
        "disk": (1 - stats.disk_avail_blocks / stats.disk_blocks) * PERCENT_DENOMINATOR,
        "memory": stats.mem_available_kb / stats.mem_total_kb * PERCENT_DENOMINATOR,
        "load": stats.load15 / stats.cpu_count,
    }


def evaluate(
    stats: HostStats, thresholds: HostThresholds, level: Level, *, checked_at: datetime
) -> HostHealth:
    """Judge the stats at ``level``. Unusable stats (no CPU count, empty totals) are unreadable."""
    values = measures(stats)
    if values is None:
        return unreadable(level, checked_at)
    crit = level == "critical"
    disk_limit = thresholds.disk_crit_pct if crit else thresholds.disk_warn_pct
    mem_limit = thresholds.mem_avail_crit_pct if crit else thresholds.mem_avail_warn_pct
    load_limit = thresholds.load_crit_ratio if crit else thresholds.load_warn_ratio
    tripped = {
        "disk": values["disk"] >= disk_limit,
        "memory": values["memory"] < mem_limit,
        "load": values["load"] > load_limit,
    }
    failed = tuple(name for name in CHECK_ORDER if tripped[name])
    return HostHealth(
        ok=not failed,
        status="degraded" if failed else "ok",
        level=level,
        failed=failed,
        checked_at=checked_at.isoformat(),
    )


def check(
    *,
    enabled: bool,
    level: Level,
    thresholds: HostThresholds,
    read: Callable[[], HostStats],
    checked_at: datetime,
) -> HostHealth:
    """Disabled: no read. Read error: unreadable. Else judge, and log values on failure."""
    if not enabled:
        return disabled(level, checked_at)
    try:
        stats = read()
    except HostStatsUnavailable as exc:
        _logger.warning("host_health_unreadable", exc_info=exc)
        return unreadable(level, checked_at)
    verdict = evaluate(stats, thresholds, level, checked_at=checked_at)
    if not verdict.ok:
        _logger.warning(
            "host_health_degraded level=%s failed=%s measures=%s",
            level,
            ",".join(verdict.failed),
            measures(stats),
        )
    return verdict


def check_for(
    cfg: HostHealthSettings,
    level: Level,
    *,
    read: Callable[[str], HostStats],
    checked_at: datetime,
) -> HostHealth:
    """:func:`check` with the switch and thresholds taken from the settings."""
    return check(
        enabled=cfg.host_health_active(),
        level=level,
        thresholds=HostThresholds(
            disk_warn_pct=cfg.host_disk_warn_pct,
            disk_crit_pct=cfg.host_disk_crit_pct,
            mem_avail_warn_pct=cfg.host_mem_avail_warn_pct,
            mem_avail_crit_pct=cfg.host_mem_avail_crit_pct,
            load_warn_ratio=cfg.host_load_warn_ratio,
            load_crit_ratio=cfg.host_load_crit_ratio,
        ),
        read=lambda: read(cfg.host_disk_path),
        checked_at=checked_at,
    )
