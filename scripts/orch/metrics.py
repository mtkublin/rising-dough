"""Orchestrator run metrics (T-OR23, plan orchestrator-remediation).

Reads a Claude Code session transcript, its subagent transcripts and (optionally) the run
ledger, and prints one Markdown table ``| Metric | Value | Target | Met |`` for the PR
description. Reads only; writes nothing. Stdlib only.

Layout read (Claude Code):
  ``<projects-dir>/<project-slug>/<session>.jsonl``                 main transcript
  ``<projects-dir>/<project-slug>/<session>/subagents/agent-<id>.jsonl`` + ``.meta.json``

Usage: ``uv run python scripts/orch/metrics.py <session id> [--run NAME | --state FILE]``.
Targets are the #200 acceptance thresholds; "-" means the metric is informational.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

Record = dict[str, Any]

# Operator status question: a short human message containing one of these (case-insensitive).
STATUS_RE = re.compile(r"how many|status|done\?|remaining", re.IGNORECASE)
STATUS_MAX_LEN = 500
ALIVE_AFTER_S = 300
# Targets from the #200 acceptance criteria.
MAX_NOTES_PER_ITEM = 6
MAX_REVIEWS_PER_ITEM = 0.6
MAX_MERGE_TO_READY_MIN = 120


@dataclass(frozen=True)
class Subagent:
    agent_id: str
    agent_type: str
    records: tuple[Record, ...]


@dataclass(frozen=True)
class Session:
    main: tuple[Record, ...]
    subagents: tuple[Subagent, ...]


@dataclass(frozen=True)
class LedgerItem:
    id: str
    stage: str
    tier: str | None
    merged_at: datetime | None


@dataclass(frozen=True)
class Row:
    metric: str
    value: str
    target: str = "-"
    met: str = "-"


def _read_jsonl(path: Path) -> tuple[Record, ...]:
    out: list[Record] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return tuple(out)


def find_session(projects_dir: Path, session_id: str) -> Path | None:
    direct = projects_dir / f"{session_id}.jsonl"
    if direct.is_file():
        return direct
    hits = sorted(projects_dir.glob(f"*/{session_id}.jsonl"))
    return hits[0] if hits else None


def load_session(projects_dir: Path, session_id: str) -> Session:
    path = find_session(projects_dir, session_id)
    if path is None:
        raise FileNotFoundError(session_id)
    subs: list[Subagent] = []
    for sub in sorted((path.parent / session_id / "subagents").glob("agent-*.jsonl")):
        meta_path = sub.with_suffix("").with_suffix(".meta.json")
        meta: Record = json.loads(meta_path.read_text()) if meta_path.is_file() else {}
        subs.append(
            Subagent(
                agent_id=sub.stem.removeprefix("agent-"),
                agent_type=str(meta.get("agentType", "")),
                records=_read_jsonl(sub),
            )
        )
    return Session(main=_read_jsonl(path), subagents=tuple(subs))


def _load_ledger_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "orch_ledger", Path(__file__).with_name("ledger.py")
    )
    assert spec is not None and spec.loader is not None  # sibling file always exists
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("orch_ledger", mod)
    spec.loader.exec_module(mod)
    return mod


def load_state(path: Path) -> tuple[LedgerItem, ...] | None:
    """Items of a ledger state.json; ``merged_at`` is read when the ledger records it."""
    if not path.is_file():
        return None
    raw = json.loads(path.read_text())
    return tuple(
        LedgerItem(
            id=i["id"],
            stage=i.get("stage", "queued"),
            tier=i.get("tier"),
            merged_at=_ts(i["merged_at"]) if i.get("merged_at") else None,
        )
        for i in raw.get("items", [])
    )


def _ts(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _blocks(record: Record) -> list[Record]:
    content = (record.get("message") or {}).get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _text(record: Record) -> str:
    content = (record.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    return "\n".join(str(b.get("text", "")) for b in _blocks(record) if b.get("type") == "text")


def _tool_uses(records: Iterable[Record], name: str) -> list[tuple[Record, Record]]:
    return [
        (r, b)
        for r in records
        if r.get("type") == "assistant"
        for b in _blocks(r)
        if b.get("type") == "tool_use" and b.get("name") == name
    ]


def notifications(main: Sequence[Record]) -> int:
    """Task notifications delivered to the orchestrator.

    The queue records (``queue-operation`` enqueue) are the delivery log; user messages
    carrying the tag are used only when the transcript has no queue records.
    """
    queued = sum(
        1
        for r in main
        if r.get("type") == "queue-operation"
        and r.get("operation") == "enqueue"
        and "<task-notification>" in str(r.get("content", ""))
    )
    if queued:
        return queued
    return sum(1 for r in main if r.get("type") == "user" and "<task-notification>" in _text(r))


def _compaction_markers(main: Sequence[Record]) -> list[int]:
    boundaries = [
        i
        for i, r in enumerate(main)
        if r.get("type") == "system" and r.get("subtype") == "compact_boundary"
    ]
    if boundaries:
        return boundaries
    return [i for i, r in enumerate(main) if r.get("isCompactSummary")]


def _context(record: Record) -> int | None:
    usage = (record.get("message") or {}).get("usage")
    if record.get("type") != "assistant" or not isinstance(usage, dict):
        return None
    return sum(
        int(usage.get(k) or 0)
        for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    )


def context_sizes(main: Sequence[Record]) -> tuple[int | None, int | None, int]:
    """(peak context, max first-context-after-compaction, compactions)."""
    sizes = [(i, c) for i, r in enumerate(main) if (c := _context(r)) is not None]
    peak = max((c for _, c in sizes), default=None)
    markers = _compaction_markers(main)
    post = [next((c for i, c in sizes if i > m), None) for m in markers]
    known = [c for c in post if c is not None]
    return peak, (max(known) if known else None), len(markers)


def agent_calls(main: Sequence[Record]) -> list[Record]:
    return [b["input"] for _, b in _tool_uses(main, "Agent")]


def brief_bytes(main: Sequence[Record]) -> int:
    return sum(len(str(c.get("prompt", "")).encode("utf-8")) for c in agent_calls(main))


def return_messages(main: Sequence[Record]) -> int:
    return sum(
        1
        for _, b in _tool_uses(main, "SendMessage")
        if "RETURN" in str(b["input"].get("message", ""))
    )


def handover_spawns(main: Sequence[Record]) -> int:
    return sum(1 for c in agent_calls(main) if "Handover:" in str(c.get("prompt", "")))


def final_report(sub: Subagent) -> tuple[str, datetime | None]:
    """The agent's last SubagentHandback message (else last assistant text) and its time."""
    handbacks = _tool_uses(sub.records, "SubagentHandback")
    if handbacks:
        rec, block = handbacks[-1]
        return str(block["input"].get("message", "")), _opt_ts(rec)
    texts = [(r, _text(r)) for r in sub.records if r.get("type") == "assistant" and _text(r)]
    if texts:
        return texts[-1][1], _opt_ts(texts[-1][0])
    return "", None


def _opt_ts(record: Record) -> datetime | None:
    value = record.get("timestamp")
    return _ts(value) if value else None


def tool_failures(sub: Subagent) -> tuple[int, int]:
    """(failed, total) tool results of one agent."""
    results = [
        b
        for r in sub.records
        if r.get("type") == "user"
        for b in _blocks(r)
        if b.get("type") == "tool_result"
    ]
    return sum(1 for b in results if b.get("is_error")), len(results)


def alive_after_report(sub: Subagent) -> bool:
    _, reported = final_report(sub)
    stamps = [t for r in sub.records if (t := _opt_ts(r)) is not None]
    return (
        reported is not None
        and bool(stamps)
        and (max(stamps) - reported).total_seconds() > ALIVE_AFTER_S
    )


def _load_guard_module() -> Any:
    path = Path(__file__).resolve().parents[1] / "ci" / "agent_guard.py"
    spec = importlib.util.spec_from_file_location("orch_agent_guard", path)
    assert spec is not None and spec.loader is not None  # sibling file always exists
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("orch_agent_guard", mod)
    spec.loader.exec_module(mod)
    return mod


def local_full_suites(sub: Subagent) -> int:
    """Bash commands whose runner kind (the agent guard's classifier) is full, e2e-suite or dir.

    The guard ignores quoted text, heredoc bodies and non-runner first words.
    """
    guard = _load_guard_module()
    suite_kinds = {guard.FULL, guard.E2E_SUITE, guard.DIR}
    return sum(
        1
        for _, b in _tool_uses(sub.records, "Bash")
        if guard.run_kind(guard.strip_heredocs(str(b["input"].get("command", "")))) in suite_kinds
    )


def status_questions(main: Sequence[Record]) -> int:
    """Operator messages (short, human-typed, not notifications or meta) matching STATUS_RE."""
    count = 0
    for r in main:
        if r.get("type") != "user" or r.get("isMeta") or r.get("isCompactSummary"):
            continue
        text = _text(r).strip()
        if not text or text.startswith("<") or len(text) > STATUS_MAX_LEN:
            continue
        if STATUS_RE.search(text):
            count += 1
    return count


def _pr_ready_time(main: Sequence[Record]) -> datetime | None:
    times = [
        t
        for r, b in _tool_uses(main, "Bash")
        if "gh pr ready" in str(b["input"].get("command", "")) and (t := _opt_ts(r)) is not None
    ]
    return max(times) if times else None


def _met(ok: bool) -> str:
    return "yes" if ok else "no"


def _pct(num: int, den: int) -> str:
    return f"{round(100 * num / den)}% ({num}/{den})" if den else "n/a"


def compute_rows(session: Session, items: Sequence[LedgerItem] | None) -> list[Row]:
    main = session.main
    merged = [i for i in items if i.stage == "merged"] if items is not None else []
    n_merged = len(merged)
    peak, post, compactions = context_sizes(main)
    rows: list[Row] = []

    notes = notifications(main)
    rows.append(
        Row(
            "Notifications per merged item",
            f"{notes / n_merged:.1f}",
            "<= 6",
            _met(notes / n_merged <= MAX_NOTES_PER_ITEM),
        )
        if n_merged
        else Row("Notifications per merged item", "n/a", "<= 6")
    )
    rows.append(Row("Compactions", str(compactions), "<= 1", _met(compactions <= 1)))
    rows.append(Row("Peak context (tokens)", "n/a" if peak is None else str(peak)))
    rows.append(Row("Post-compaction context (tokens)", "n/a" if post is None else str(post)))

    total_bytes = brief_bytes(main)
    rows.append(
        Row(
            "Brief bytes per item",
            f"{total_bytes / n_merged:.1f} ({total_bytes} B / {n_merged} items)",
        )
        if n_merged
        else Row("Brief bytes per item", "n/a")
    )

    reviews = [c for c in agent_calls(main) if c.get("subagent_type") == "reviewer"]
    if n_merged:
        tiers: dict[str, int] = {}
        for call in reviews:
            tier = next(
                (i.tier for i in merged if i.tier and i.id in str(call.get("prompt", ""))), None
            )
            if tier:
                tiers[tier] = tiers.get(tier, 0) + 1
        by_tier = (
            f" ({', '.join(f'tier {t}: {n}' for t, n in sorted(tiers.items()))})" if tiers else ""
        )
        per = len(reviews) / n_merged
        rows.append(
            Row(
                "Review spawns per item",
                f"{per:.1f}{by_tier}",
                "<= 0.6",
                _met(per <= MAX_REVIEWS_PER_ITEM),
            )
        )
    else:
        rows.append(Row("Review spawns per item", f"n/a ({len(reviews)} spawns)", "<= 0.6"))

    implementers = [s for s in session.subagents if s.agent_type == "implementer"]
    partial = sum(1 for s in implementers if "STATUS: PARTIAL" in final_report(s)[0])
    rows.append(
        Row(
            "Implementer PARTIAL rate",
            _pct(partial, len(implementers)),
            "<= 10%",
            _met(partial * 10 <= len(implementers)) if implementers else "-",
        )
    )

    recovery = handover_spawns(main) + return_messages(main)
    base = len(agent_calls(main)) + return_messages(main)
    rows.append(Row("Recovery-agent share", _pct(recovery, base)))

    fails = [(s.agent_id, *tool_failures(s)) for s in session.subagents]
    fails = [f for f in fails if f[2]]
    if fails:
        agent, failed, total = max(fails, key=lambda f: (f[1] / f[2], f[1]))
        rows.append(
            Row(
                "Failed tool calls per agent (worst)",
                f"{100 * failed / total:.1f}% ({agent}: {failed}/{total})",
                "<= 2%",
                _met(failed * 50 <= total),
            )
        )
    else:
        rows.append(Row("Failed tool calls per agent (worst)", "n/a", "<= 2%"))

    alive = sum(1 for s in session.subagents if alive_after_report(s))
    rows.append(Row("Agents alive > 5 min after final report", str(alive), "0", _met(alive == 0)))
    suites = sum(local_full_suites(s) for s in session.subagents)
    rows.append(Row("Local full suites by role agents", str(suites), "0", _met(suites == 0)))

    last_merge = max((i.merged_at for i in merged if i.merged_at), default=None)
    ready = _pr_ready_time(main)
    if last_merge and ready:
        minutes = max(0, round((ready - last_merge).total_seconds() / 60))
        rows.append(
            Row(
                "Last merge to PR ready",
                f"{minutes} min",
                "<= 120 min",
                _met(minutes <= MAX_MERGE_TO_READY_MIN),
            )
        )
    else:
        rows.append(Row("Last merge to PR ready", "n/a", "<= 120 min"))

    asked = status_questions(main)
    rows.append(Row("Operator status questions", str(asked), "0", _met(asked == 0)))
    return rows


def render(rows: Iterable[Row]) -> str:
    lines = ["| Metric | Value | Target | Met |", "|---|---|---|---|"]
    lines += [f"| {r.metric} | {r.value} | {r.target} | {r.met} |" for r in rows]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Orchestrator run metrics table (T-OR23).")
    ap.add_argument("session", help="Claude Code session id")
    ap.add_argument("--run", help="ledger run name (reads ~/.cache/budget-orch/<run>/state.json)")
    ap.add_argument("--state", type=Path, help="ledger state.json path (overrides --run)")
    ap.add_argument("--projects-dir", type=Path, default=Path.home() / ".claude" / "projects")
    args = ap.parse_args(argv)
    try:
        session = load_session(args.projects_dir, args.session)
    except FileNotFoundError:
        print(f"session {args.session} not found under {args.projects_dir}", file=sys.stderr)
        return 2
    state_file = args.state or (_load_ledger_module().state_path(args.run) if args.run else None)
    items = load_state(state_file) if state_file else None
    print(render(compute_rows(session, items)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
