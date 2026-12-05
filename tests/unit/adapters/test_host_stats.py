"""ADR-0174: host stats reader against a fixture /proc."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from budget_planner.adapters.host_stats import HostStatsUnavailable, read_host_stats

_MEMINFO = "MemTotal:        1000000 kB\nMemFree:          100000 kB\nMemAvailable:     250000 kB\n"
_LOADAVG = "0.10 0.50 1.25 1/200 12345\n"


def _proc(tmp_path: Path, meminfo: str = _MEMINFO, loadavg: str = _LOADAVG) -> Path:
    root = tmp_path / "proc"
    root.mkdir()
    (root / "meminfo").write_text(meminfo, encoding="ascii")
    (root / "loadavg").write_text(loadavg, encoding="ascii")
    return root


def test_reads_fixture_numbers(tmp_path: Path) -> None:
    stats = read_host_stats(str(tmp_path), proc_root=str(_proc(tmp_path)))
    vfs = os.statvfs(tmp_path)
    assert stats.mem_total_kb == 1_000_000
    assert stats.mem_available_kb == 250_000
    assert stats.load15 == 1.25
    assert stats.disk_blocks == vfs.f_blocks
    assert stats.cpu_count == os.cpu_count()


def test_missing_meminfo_key_raises(tmp_path: Path) -> None:
    root = _proc(tmp_path, meminfo="MemTotal: 10 kB\n")
    with pytest.raises(HostStatsUnavailable):
        read_host_stats(str(tmp_path), proc_root=str(root))


def test_malformed_loadavg_raises(tmp_path: Path) -> None:
    root = _proc(tmp_path, loadavg="0.1 0.2\n")
    with pytest.raises(HostStatsUnavailable):
        read_host_stats(str(tmp_path), proc_root=str(root))


def test_non_numeric_load_raises(tmp_path: Path) -> None:
    root = _proc(tmp_path, loadavg="a b c d e\n")
    with pytest.raises(HostStatsUnavailable):
        read_host_stats(str(tmp_path), proc_root=str(root))


def test_missing_proc_root_raises(tmp_path: Path) -> None:
    with pytest.raises(HostStatsUnavailable):
        read_host_stats(str(tmp_path), proc_root=str(tmp_path / "nope"))


def test_missing_disk_path_raises(tmp_path: Path) -> None:
    with pytest.raises(HostStatsUnavailable):
        read_host_stats(str(tmp_path / "nope"), proc_root=str(_proc(tmp_path)))
