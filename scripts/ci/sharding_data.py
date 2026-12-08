"""Regenerate the CI sharding data from one run (T-CR08, #464).

``.test_durations`` (pytest-split, ci.yml shards) comes from the run's ``test-durations``
artifact; ``tests/e2e/shard_weights.json`` (e2e Chromium shards) from the ``--durations``
lines of that run's Chromium shard job logs. Parsing and formatting are pure; ``gh`` is
called only in ``main``.

The two sources may be different runs: the artifact is uploaded by ci.yml runs on main and
dispatches only, the shard logs come from any pr.yml run.

Usage: sharding_data.py <run-id> [--durations-run ID] [--repo o/r] [--threshold SECONDS]
                        [--root DIR]   (--durations-run defaults to <run-id>)
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess  # nosec B404 - runs the gh CLI with a fixed argument list
import tempfile
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path

E2E_JOB_PREFIX = "e2e / tests/e2e (Chromium shard "
# Files whose summed time exceeds this are weighed per test (see tests/e2e/sharding.py).
DEFAULT_CHUNK_THRESHOLD_S = 60.0
_DEAD_KEY_PREFIXES = ("tests/e2e/", "tests/visual/")
_DURATION_LINE = re.compile(r"(\d+(?:\.\d+)?)s (?:call|setup|teardown)\s+(tests/\S.*?)\s*$")


def clean_test_durations(raw: str) -> str:
    """The committed ``.test_durations`` text: shard keys only, 3 dp, strict JSON."""
    data = json.loads(raw)
    kept = {k: round(float(v), 3) for k, v in data.items() if not k.startswith(_DEAD_KEY_PREFIXES)}
    return json.dumps(kept, indent=4, sort_keys=True, ensure_ascii=True) + "\n"


def parse_durations(log: str) -> dict[str, float]:
    """Node id -> seconds (setup + call + teardown) from pytest ``--durations`` lines."""
    totals: dict[str, float] = defaultdict(float)
    for line in log.splitlines():
        match = _DURATION_LINE.search(line)
        if match:
            totals[match.group(2)] += float(match.group(1))
    return dict(totals)


def build_shard_weights(
    per_test: Mapping[str, float], threshold: float = DEFAULT_CHUNK_THRESHOLD_S
) -> dict[str, float]:
    """Weights: whole seconds per file; per-test seconds (1 dp) for files above ``threshold``."""
    by_file: dict[str, dict[str, float]] = defaultdict(dict)
    for nodeid, seconds in per_test.items():
        by_file[nodeid.split("::", 1)[0]][nodeid] = seconds
    weights: dict[str, float] = {}
    for path, tests in by_file.items():
        if sum(tests.values()) > threshold:
            weights.update({nodeid: round(sec, 1) for nodeid, sec in tests.items()})
        else:
            weights[path] = max(1, round(sum(tests.values())))
    return weights


def format_shard_weights(weights: Mapping[str, float]) -> str:
    return json.dumps(dict(weights), indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def chromium_shard_job_ids(jobs: Sequence[Mapping[str, object]]) -> list[int]:
    """Database ids of the e2e Chromium shard jobs (not the e2e-browsers workflow's)."""
    return sorted(
        int(str(job["databaseId"])) for job in jobs if str(job["name"]).startswith(E2E_JOB_PREFIX)
    )


def _gh(args: Sequence[str], repo: str | None) -> str:
    cmd = ["gh", *args, *(["-R", repo] if repo else [])]
    proc = subprocess.run(  # noqa: S603  # nosec B603  # fixed argv, no shell
        cmd, check=True, capture_output=True, text=True
    )
    return proc.stdout


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", help="run whose Chromium shard logs give shard_weights.json")
    parser.add_argument("--durations-run", default=None, help="run holding test-durations")
    parser.add_argument("--repo", default=None)
    parser.add_argument("--threshold", type=float, default=DEFAULT_CHUNK_THRESHOLD_S)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)

    with tempfile.TemporaryDirectory() as tmp:
        _gh(
            [
                "run",
                "download",
                args.durations_run or args.run_id,
                "-n",
                "test-durations",
                "-D",
                tmp,
            ],
            args.repo,
        )
        raw = (Path(tmp) / ".test_durations").read_text(encoding="utf-8")
    (args.root / ".test_durations").write_text(clean_test_durations(raw), encoding="utf-8")

    jobs = json.loads(_gh(["run", "view", args.run_id, "--json", "jobs"], args.repo))["jobs"]
    per_test: dict[str, float] = {}
    for job_id in chromium_shard_job_ids(jobs):
        log = _gh(["run", "view", args.run_id, "--job", str(job_id), "--log"], args.repo)
        per_test.update(parse_durations(log))
    weights = build_shard_weights(per_test, args.threshold)
    out = args.root / "tests/e2e/shard_weights.json"
    out.write_text(format_shard_weights(weights), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
