"""scripts/ci/sharding_data.py: pure parsing of durations and logs (T-CR08). No network."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "sharding_data", ROOT / "scripts/ci/sharding_data.py"
)
assert _spec is not None and _spec.loader is not None
sd = importlib.util.module_from_spec(_spec)
sys.modules["sharding_data"] = sd
_spec.loader.exec_module(sd)

PFX = "e2e / tests/e2e (Chromium shard 1/4)\tUNKNOWN STEP\t2026-12-07T22:00:37.18Z"
LOG = f"""{PFX} ============ slowest durations ============
{PFX} 36.30s call     tests/e2e/test_crawl.py::test_crawl_page[accounts]
{PFX} 23.43s call     tests/e2e/test_crawl.py::test_crawl_page[plan]
{PFX} 2.50s setup    tests/e2e/test_crawl.py::test_crawl_page[plan]
{PFX} 1.20s call     tests/e2e/test_csp_buttons.py::test_a
{PFX} 3.40s teardown tests/e2e/test_csp_buttons.py::test_b
{PFX} (3 durations < 1.0s hidden.  Use -vv to show these durations.)
"""


def test_parse_durations_sums_phases_per_test() -> None:
    assert sd.parse_durations(LOG) == {
        "tests/e2e/test_crawl.py::test_crawl_page[accounts]": 36.30,
        "tests/e2e/test_crawl.py::test_crawl_page[plan]": 23.43 + 2.50,
        "tests/e2e/test_csp_buttons.py::test_a": 1.20,
        "tests/e2e/test_csp_buttons.py::test_b": 3.40,
    }


def test_build_weights_chunks_only_files_above_threshold() -> None:
    per_test = sd.parse_durations(LOG)
    assert sd.build_shard_weights(per_test, threshold=60.0) == {
        "tests/e2e/test_crawl.py::test_crawl_page[accounts]": 36.3,
        "tests/e2e/test_crawl.py::test_crawl_page[plan]": 25.9,
        "tests/e2e/test_csp_buttons.py": 5,
    }
    whole = sd.build_shard_weights(per_test, threshold=100.0)
    assert whole == {"tests/e2e/test_crawl.py": 62, "tests/e2e/test_csp_buttons.py": 5}


def test_format_weights_is_sorted_two_space_json_with_newline() -> None:
    assert sd.format_shard_weights({"b.py": 2, "a.py": 1}) == '{\n  "a.py": 1,\n  "b.py": 2\n}\n'


def test_clean_test_durations_drops_dead_keys_rounds_and_sorts() -> None:
    raw = json.dumps(
        {
            "tests/unit/b.py::t": 1.23456,
            "tests/e2e/x.py::t": 9.0,
            "tests/visual/y.py::t": 9.0,
            "tests/integration/a.py::t": 0.0004,
        }
    )
    assert sd.clean_test_durations(raw) == (
        '{\n    "tests/integration/a.py::t": 0.0,\n    "tests/unit/b.py::t": 1.235\n}\n'
    )


def test_chromium_shard_job_ids_excludes_browser_workflow_and_other_jobs() -> None:
    jobs = [
        {"databaseId": 3, "name": "e2e / tests/e2e (Chromium shard 2/4, Playwright container)"},
        {"databaseId": 1, "name": "e2e / tests/e2e (Chromium shard 1/4, Playwright container)"},
        {"databaseId": 9, "name": "e2e-browsers / tests/e2e (Chromium shard 1/4, Playwright)"},
        {"databaseId": 7, "name": "ci / pytest shard 1/4"},
    ]
    assert sd.chromium_shard_job_ids(jobs) == [1, 3]
