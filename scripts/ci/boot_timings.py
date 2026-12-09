"""Per-stage boot timings of a drill VM from `systemctl show` output (T-MT31, #502).

The drill's seed job runs `systemctl show <units> -p Id -p ExecMainStartTimestampMonotonic
-p ExecMainExitTimestampMonotonic -p ActiveEnterTimestampMonotonic` over ssh right after
the baseline is up and feeds the output here. Each unit is one boot stage (cloud-init
stages, tailscaled, docker, bp-converge = image pull + restore + compose up). Monotonic
timestamps are microseconds since boot. Best effort: unparseable blocks are skipped.

Usage: python3 boot_timings.py < systemctl-show-output   (markdown table on stdout)
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

UNITS = (
    "cloud-init-local.service",
    "cloud-init.service",
    "cloud-config.service",
    "cloud-final.service",
    "tailscaled.service",
    "docker.service",
    "bp-converge.service",
)
SHOW_PROPS = (
    "Id",
    "ExecMainStartTimestampMonotonic",
    "ExecMainExitTimestampMonotonic",
    "ActiveEnterTimestampMonotonic",
)


@dataclass(frozen=True)
class Stage:
    unit: str
    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def _blocks(text: str) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    for raw in text.strip().split("\n\n"):
        pairs = (line.partition("=") for line in raw.splitlines() if "=" in line)
        block = {key: value for key, _, value in pairs}
        if block:
            blocks.append(block)
    return blocks


def _us(block: dict[str, str], key: str) -> int:
    value = block.get(key, "0").strip()
    return int(value) if value.isdigit() else 0


def parse(text: str) -> list[Stage]:
    """Stages in start order; a unit without a start timestamp never ran and is skipped."""
    stages: list[Stage] = []
    for block in _blocks(text):
        start = _us(block, "ExecMainStartTimestampMonotonic")
        end = _us(block, "ExecMainExitTimestampMonotonic")
        if end <= start:  # long-running service: ready when it became active
            end = _us(block, "ActiveEnterTimestampMonotonic")
        if start <= 0 or end < start or not block.get("Id"):
            continue
        stages.append(Stage(block["Id"], start / 1_000_000, end / 1_000_000))
    return sorted(stages, key=lambda s: s.start_s)


def render(stages: list[Stage]) -> str:
    lines = ["| stage | starts at (s since boot) | takes (s) |", "|---|---:|---:|"]
    lines += [f"| {s.unit} | {s.start_s:.1f} | {s.duration_s:.1f} |" for s in stages]
    return "\n".join(lines)


def main() -> int:
    stages = parse(sys.stdin.read())
    if not stages:
        print("no boot stages found", file=sys.stderr)
        return 1
    print(render(stages))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
