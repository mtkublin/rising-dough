"""Fail-closed verdict of a drill run (T-CR09).

A reusable workflow concludes `success` when its jobs were SKIPPED, so a drill whose
upgrade jobs never ran (an implicit `success()` that saw the skipped `ci`/`build`
ancestors) would still let `release.yml` reach the prod approval gate. The final
`drill verdict` job feeds `toJSON(needs)` here and exits 1 unless the phases this mode
requires really ended `success`.

Usage: python3 drill_verdict.py --mode upgrade|explore --needs '<toJSON(needs)>'
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence

_UPGRADE_ALWAYS = (
    "lint",
    "baseline",
    "apply-baseline",
    "smoke-baseline",
    "seed",
    "detect",
    "apply-upgrade",
    "converge",
    "verify",
)
_ROLLBACK = ("apply-rollback", "verify-rollback")
_EXPLORE = ("apply", "smoke")


def _result(needs: Mapping[str, Mapping[str, object]], job: str) -> str:
    entry = needs.get(job)
    return str(entry.get("result", "missing")) if entry else "missing"


def _output(needs: Mapping[str, Mapping[str, object]], job: str, key: str) -> str:
    entry = needs.get(job) or {}
    outputs = entry.get("outputs")
    if isinstance(outputs, Mapping):
        return str(outputs.get(key, ""))
    return ""


def problems(mode: str, needs: Mapping[str, Mapping[str, object]]) -> list[str]:
    """Return why the drill did not really run; empty = every required phase passed."""
    if mode == "explore":
        required: tuple[str, ...] = _EXPLORE
    elif mode == "upgrade":
        required = _UPGRADE_ALWAYS
    else:
        return [f"unknown drill mode '{mode}'"]
    found = [
        f"{job} is {_result(needs, job)}, expected success"
        for job in required
        if _result(needs, job) != "success"
    ]
    if mode == "upgrade":
        replaced = (
            _output(needs, "detect", "replaced") == "true"
            and _output(needs, "apply-upgrade", "server_replaced") == "true"
        )
        results = {_result(needs, job) for job in _ROLLBACK}
        both_ok = all(_result(needs, job) == "success" for job in _ROLLBACK)
        both_skipped = all(_result(needs, job) == "skipped" for job in _ROLLBACK)
        if not (both_ok or (both_skipped and replaced)):
            found.append(
                "rollback phases must both succeed (in place) or both be skipped "
                f"(replaced host); got {sorted(results)}, replaced={replaced}"
            )
    return found


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True)
    parser.add_argument("--needs", required=True)
    args = parser.parse_args(argv)
    found = problems(args.mode, json.loads(args.needs))
    for line in found:
        print(f"::error::drill did not fully run: {line}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
