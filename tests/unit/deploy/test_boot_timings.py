"""Boot-stage timings parsed from `systemctl show` output (T-MT31)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("boot_timings", ROOT / "scripts/ci/boot_timings.py")
assert _spec is not None and _spec.loader is not None
boot_timings = importlib.util.module_from_spec(_spec)
sys.modules["boot_timings"] = boot_timings
_spec.loader.exec_module(boot_timings)

FIXTURE = """Id=cloud-final.service
ExecMainStartTimestampMonotonic=60000000
ExecMainExitTimestampMonotonic=300500000
ActiveEnterTimestampMonotonic=300500000

Id=docker.service
ExecMainStartTimestampMonotonic=80000000
ExecMainExitTimestampMonotonic=0
ActiveEnterTimestampMonotonic=82500000

Id=cloud-init-local.service
ExecMainStartTimestampMonotonic=5000000
ExecMainExitTimestampMonotonic=9000000
ActiveEnterTimestampMonotonic=9000000

Id=bp-bogus.service
ExecMainStartTimestampMonotonic=0
ExecMainExitTimestampMonotonic=0
ActiveEnterTimestampMonotonic=0
"""


def test_stages_are_ordered_by_start_and_never_started_units_are_skipped() -> None:
    stages = boot_timings.parse(FIXTURE)
    assert [(s.unit, s.start_s, s.duration_s) for s in stages] == [
        ("cloud-init-local.service", 5.0, 4.0),
        ("cloud-final.service", 60.0, 240.5),
        ("docker.service", 80.0, 2.5),
    ]


def test_render_is_a_markdown_table_with_exact_values() -> None:
    table = boot_timings.render(boot_timings.parse(FIXTURE)).splitlines()
    assert table[2] == "| cloud-init-local.service | 5.0 | 4.0 |"
    assert table[3] == "| cloud-final.service | 60.0 | 240.5 |"
    assert len(table) == 5


def test_garbage_gives_no_stages() -> None:
    assert boot_timings.parse("not systemctl output") == []
