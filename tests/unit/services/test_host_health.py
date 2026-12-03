"""ADR-0155: pure host health decision, exact boundaries."""

from __future__ import annotations

from datetime import UTC, datetime

from budget_planner.adapters.host_stats import HostStats
from budget_planner.services import host_health
from budget_planner.services.host_health import HostThresholds

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
T = HostThresholds(
    disk_warn_pct=80.0,
    disk_crit_pct=90.0,
    mem_avail_warn_pct=15.0,
    mem_avail_crit_pct=5.0,
    load_warn_ratio=1.5,
    load_crit_ratio=3.0,
)


def _stats(
    *,
    used_blocks: int = 0,
    mem_avail_kb: int = 1000,
    load15: float = 0.0,
    cpus: int | None = 2,
) -> HostStats:
    """Disk 10000 blocks, memory 1000 kB total, so units are 0.01% and 0.1%."""
    return HostStats(
        disk_blocks=10_000,
        disk_avail_blocks=10_000 - used_blocks,
        mem_total_kb=1000,
        mem_available_kb=mem_avail_kb,
        load15=load15,
        cpu_count=cpus,
    )


def _failed(level: host_health.Level, stats: HostStats) -> tuple[str, ...]:
    return host_health.evaluate(stats, T, level, checked_at=NOW).failed


def test_healthy_host_is_ok_at_both_levels() -> None:
    for level in ("warning", "critical"):
        v = host_health.evaluate(
            _stats(used_blocks=5000, mem_avail_kb=500), T, level, checked_at=NOW
        )
        assert (v.ok, v.status, v.failed, v.level) == (True, "ok", (), level)
        assert v.checked_at == "2026-12-03T10:00:00+00:00"


def test_disk_boundary_is_at_or_past() -> None:
    assert _failed("warning", _stats(used_blocks=7999)) == ()
    assert _failed("warning", _stats(used_blocks=8000)) == ("disk",)
    assert _failed("critical", _stats(used_blocks=8999)) == ()
    assert _failed("critical", _stats(used_blocks=9000)) == ("disk",)


def test_memory_boundary_is_below() -> None:
    assert _failed("warning", _stats(mem_avail_kb=150)) == ()
    assert _failed("warning", _stats(mem_avail_kb=149)) == ("memory",)
    assert _failed("critical", _stats(mem_avail_kb=50)) == ()
    assert _failed("critical", _stats(mem_avail_kb=49)) == ("memory",)


def test_load_boundary_is_above() -> None:
    assert _failed("warning", _stats(load15=3.0)) == ()  # 1.5 per CPU
    assert _failed("warning", _stats(load15=3.02)) == ("load",)
    assert _failed("critical", _stats(load15=6.0)) == ()
    assert _failed("critical", _stats(load15=6.02)) == ("load",)


def test_levels_differ_for_same_stats() -> None:
    s = _stats(used_blocks=8500)
    assert _failed("warning", s) == ("disk",)
    assert _failed("critical", s) == ()


def test_multiple_failures_keep_stable_order() -> None:
    s = _stats(used_blocks=9500, mem_avail_kb=10, load15=10.0)
    v = host_health.evaluate(s, T, "critical", checked_at=NOW)
    assert (v.ok, v.status, v.failed) == (False, "degraded", ("disk", "memory", "load"))
    assert v.body() == {
        "status": "degraded",
        "level": "critical",
        "failed": ["disk", "memory", "load"],
        "checked_at": "2026-12-03T10:00:00+00:00",
    }


def test_unknown_or_zero_cpu_count_is_unreadable() -> None:
    for cpus in (None, 0):
        v = host_health.evaluate(_stats(cpus=cpus), T, "warning", checked_at=NOW)
        assert (v.ok, v.status, v.failed) == (False, "unreadable", ())


def test_empty_totals_are_unreadable() -> None:
    s = HostStats(
        disk_blocks=0,
        disk_avail_blocks=0,
        mem_total_kb=1000,
        mem_available_kb=500,
        load15=0.0,
        cpu_count=1,
    )
    assert host_health.evaluate(s, T, "warning", checked_at=NOW).status == "unreadable"


def test_disabled_and_unreadable_bodies() -> None:
    assert host_health.disabled("warning", NOW).body() == {
        "status": "disabled",
        "level": "warning",
        "failed": [],
        "checked_at": "2026-12-03T10:00:00+00:00",
    }
    assert host_health.disabled("critical", NOW).ok is True
    u = host_health.unreadable("critical", NOW)
    assert (u.ok, u.status, u.level) == (False, "unreadable", "critical")
