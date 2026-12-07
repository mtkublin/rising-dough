"""Host resource reader for ``/health/host`` (T-PR10, ADR-0174).

The effect edge: ``statvfs`` plus two ``/proc`` files. Returns raw numbers; the
verdict is :mod:`budget_planner.services.host_health`. Any read or parse error
is one exception type so the router can fail closed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


class HostStatsUnavailable(Exception):  # noqa: N818 - domain name reads better than ...Error
    """The host numbers could not be read or parsed."""


@dataclass(frozen=True, slots=True, kw_only=True)
class HostStats:
    """Raw host numbers. ``cpu_count`` is ``None`` when the OS cannot say."""

    disk_blocks: int
    disk_avail_blocks: int
    mem_total_kb: int
    mem_available_kb: int
    load15: float
    cpu_count: int | None


def _meminfo_kb(text: str, key: str) -> int:
    for line in text.splitlines():
        name, _, rest = line.partition(":")
        if name == key:
            return int(rest.split()[0])
    raise ValueError(f"{key} missing from meminfo")


def read_host_stats(disk_path: str, *, proc_root: str = "/proc") -> HostStats:
    """Read disk, memory and 15-minute load. Raises :class:`HostStatsUnavailable`."""
    try:
        vfs = os.statvfs(disk_path)
        root = Path(proc_root)
        meminfo = (root / "meminfo").read_text(encoding="ascii")
        loadavg = (root / "loadavg").read_text(encoding="ascii")
        return HostStats(
            disk_blocks=vfs.f_blocks,
            disk_avail_blocks=vfs.f_bavail,
            mem_total_kb=_meminfo_kb(meminfo, "MemTotal"),
            mem_available_kb=_meminfo_kb(meminfo, "MemAvailable"),
            load15=float(loadavg.split()[2]),
            cpu_count=os.cpu_count(),
        )
    except (OSError, ValueError, IndexError) as exc:
        raise HostStatsUnavailable(str(exc)) from exc
