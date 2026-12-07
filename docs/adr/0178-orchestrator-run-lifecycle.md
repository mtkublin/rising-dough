# ADR-0178: Orchestrator Run Lifecycle: Ledger, Watcher, DONE Means Pushed, Tiered Review and `pr-green`

- **Status**: Proposed (draft; numbered at merge with `just adr-number`)
- **Date**: 2026-12-07
- **Supersedes**: parts of [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) (listed under "Supersedes")
- **Amends**: [ADR-0120](0120-pre-commit-is-the-local-gate.md) (pytest hook on `wi/*`), [ADR-0066](0066-orchestrator-mode-skill.md) (orchestrator turn discipline)
- **Relates to**: [ADR-0099](0099-release-and-environment-policy.md), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md), [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md)
- **Tasks**: #200 (plan `orchestrator-remediation`), T-OR01 to T-OR23

## Context

A retro of the five orchestrator v2 runs (#200) shows runs that are slow and noisy, not unsafe:

- In run 508e007f the 19 planned items merged in about 2 h 40 min; about 22 h then went to a WebKit regression, full-suite failures, a visual-harness break and drill failures that per-item gates missed.
- Orchestrator context peaks at about 366k tokens in every run and compacts 2 to 6 times; 283 to 1,295 task notifications per run (about 19 per merged item).
- Implementer `PARTIAL` rate 25% (38 of 61 hand-backs cite pending e2e or CI); reviewer `RETURN` 55 of 218; 0.68 to 1.15 reviewers per implementer.
- About 9% of agent tool calls fail: about 790 worktree refusals of `cd ... && git ...`, 505 `agent_guard` denials, 170 blocked foreground sleeps. Agents committing without `SKIP=pytest-fast` started full local suites (load about 11).
- The operator asked for status counts 8 times in one run; unrelated threads and risky changes share one run.

Rules written as prose did not prevent these (ADR-0150 already said so). Each decision below names the mechanism that enforces it and the task that builds it. `docs/reference/orchestration.md` marks a mechanism not merged yet with its task id.

## Decision

### 1. Run ledger, one watcher, state re-injection, counts

- **Ledger (T-OR14).** Run state (items, agents, shas, verdicts, PR) is kept outside the repo by `just orch` (`orch item`, `orch status`). The orchestrator reads the ledger, not its context.
- **One watcher (T-OR15).** A single run watcher replaces the 20-minute heartbeat of the ADR-0150 amendment 2026-11-25. It wakes the orchestrator on agent exit, PR check changes and a stalled agent.
- **Re-injection (T-OR16).** A `SessionStart` hook with matcher `compact` prints the run state and the main-thread rules after each compaction (documented hook behaviour, T-OR01 finding 3).
- **Counts (T-OR22).** The `RUN-STATE:` line carries counts from the ledger (items merged, in flight, blocked), so the operator need not ask.

### 2. DONE means pushed; no agent waits on CI; reviewer after e2e (T-OR04)

An implementer reports `DONE` once its branch is pushed and its single test files pass. It does not wait for, poll or watch any CI run and reports no "pending CI" `PARTIAL`. The reviewer is dispatched after the e2e run of the pushed sha has concluded, and reads it with `gh run list --branch`.

### 3. The pytest-fast hook is a no-op on `wi/*` branches (D3, T-OR03)

On a branch named `wi/*` the `pytest-fast` pre-commit hook exits 0 without running tests; every other hook runs unchanged. This replaces `SKIP=pytest-fast` in item commits (ADR-0150 §5, ADR-0120 amendment 2026-11-24): no env var, no agent can forget it, no full local suite starts. Elsewhere the hook is unchanged (ADR-0120 §1: single-agent work keeps it). `--no-verify` stays banned. CI keeps `SKIP=pytest-fast` plus the full suite (ADR-0130 §8). ADR-0120 is frozen (status line only, `frozen_adrs.toml`), so this section is the amendment and ADR-0120's status line points here.

### 4. One-call heavy lock (T-OR05)

`scripts/ci/heavy.py` takes, runs under and releases a heavy lock in one call, with a timeout and release on every exit path. It replaces the `until mkdir ...; do sleep` loop. Single-file pytest still takes no lock.

### 5. Guard rules

- **Worktree git (T-OR06).** A role agent's `cd <path> && git <args>` is denied with the exact `git -C <path> <args>` command in the reason (the #201 decision: no `updatedInput` rewrite, T-OR01 finding 2).
- **Copy-ready denies (T-OR07).** Every `agent_guard` deny reason names the allowed command to paste; known misreads are fixed.
- **Report block (T-OR08).** A `SubagentStop` hook checks each role agent's final report block (`STATUS`, `BRANCH`, `SHA` ...) in `agent_transcript_path`, blocks once, and passes when `stop_hook_active` is true (T-OR01 finding 1).
- **Main thread (T-OR09).** Rules for the orchestrator main thread (no `agent_id`), read from `tool_input.subagent_type` on the `Agent` matcher; an absent field allows (the guard fails open).

### 6. Tiered review (D1, T-OR18)

`check-item` prints `TIER 0` or `TIER 1`. Tier 0 (docs and tests only, no new definitions, no suppression change) merges on a green `check-item` without a reviewer agent. Tier 1 keeps the `reviewer` (ADR-0150 §1, §2). Review spawns per tier are measured for two runs, then the tier rules are revisited.

### 7. `pr-green` is the only definition of green (T-OR10 to T-OR12, T-OR19)

- `pr-green` (T-OR10) reports green only when every required check of the PR head is complete and successful, e2e included; a cancelled or missing run is no verdict.
- `drill-gate` (T-OR11) and `run-cancel` (T-OR12) are wrappers that refuse unsafe calls: a drill dispatch while another drill-group run is queued or running, a cancel during `terraform apply`. The operator go per drill (ADR-0099) is unchanged; a wrapper never grants it.
- **Draft PR at run start (D2).** The orchestrator opens a draft PR from the work branch once the plan is approved, so branch CI runs from the first merge.
- **Wave verdict (T-OR19).** The wave verdict is `pr-green` on the branch tip. There is no local wave tester and no `tester` per wave (operator decision 2026-11-26 made binding); merges burst, then one read of the tip.

### 8. Run charter, risk classes, system model (D6, T-OR20, T-OR21)

- **Run charter (T-OR20).** A run starts from a charter in the draft PR: one goal, the item list, the risk class. Items outside it are refused.
- **Risk classes** (CSP and security headers; terraform, drills and workflows; migrations; auth) get their own PR, never mixed with other work.
- **System model (T-OR21).** Before an infra task (terraform, drill, release, workflow) the planner writes the system model it relies on (states, locks, timeouts, who can cancel) into the issue; no such item is dispatched without it.

### 9. Briefs, skill size, metrics, compaction (T-OR13, T-OR17, T-OR23, D4)

- Briefs are generated from the issue (T-OR17); the skill core stays at most 6 KB (T-OR13 corrects its text); role rules stay in `.claude/agents/`.
- `scripts/orch/metrics.py` writes the run metrics table into the PR description (T-OR23).
- `autoCompactWindow: 400000` is kept (D4); the fix is less inflow (2, 9) and re-injection (1).

## T-OR01 findings

From the [#201 comment](https://github.com/mtkublin/rising-dough/issues/201#issuecomment-7493102723):

1. `SubagentStop` input has `agent_transcript_path`, `agent_type` and `stop_hook_active`; it can block once. YES.
2. `PreToolUse` `updatedInput` is documented, its effect on the subagent worktree check is not. PARTLY: no item relies on a rewrite.
3. `SessionStart` supports matcher `compact` and plain-stdout context injection. YES.
4. `gh event listen` exists in gh 2.105.0, but on this account it returns `HTTP 403: Event subscriptions are not enabled for this account` (preview). The run watcher polls `gh run list` instead. NO.

## Operator decisions

Taken by the orchestrator under the operator's 2026-12-07 instruction, recorded on [#200](https://github.com/mtkublin/rising-dough/issues/200):

| # | Decision | Outcome |
|---|---|---|
| D1 | Tiered review (Tier 0 without a reviewer) | Yes; measured per tier for two runs (6) |
| D2 | Draft PR at run start | Yes (7) |
| D3 | pytest hook no-op on `wi/*` replaces the SKIP rule | Yes; no SKIP-deny fallback in the guard (3) |
| D4 | Keep `autoCompactWindow: 400000` | Keep (9) |
| D5 | Frontend `wi/**` pushes run all three browsers | Yes; asked on #194 by T-OR19, no workflow edit here |
| D6 | Risk classes get their own PR | Yes (8); this feature touches none |
| D7 | Delivery | Changed: the whole feature in one orchestrated run on `orch-remediation`, one PR |

## Supersedes

Of ADR-0150 (which changes only in its status line):

- **§5** "One test run per wave": the `SKIP=pytest-fast` rule (replaced by 3), the wave tester and its blame step (replaced by 7). §5 "Item agents run only the files their steps name" stays.
- **§1**: the reviewer verdict is read only for Tier 1 (6).
- **§2**: the `tester` role (no wave tester). The other roles stay.
- **§7**: the `docs/runs/` run log (replaced by the ledger and PR metrics, 1, 9).
- **Amendment 2026-11-25 "no idle turns"**: the 20-minute heartbeat (replaced by the watcher, 1).
- **Amendment 2026-11-25 hook-enforced rules**: §5 "Locks" (`mkdir` loop; replaced by 4) and "the next wave does not wait for the tester" (no tester).
- **Amendment 2026-11-26** items 1 and 2: `SKIP=pytest-fast` in the pre-push checklist (replaced by 3); "wait for the tip's CI" (becomes `pr-green`, 7).

All other ADR-0150 sections stay in force: §3 sizing and the Haiku test, §4 contracts and `check-item`, §6 worker cap, §8, the report schema and the guard's runtime budgets.

## Consequences

- Fewer notifications and compactions (ledger, watcher, re-injection); fewer failed tool calls (copy-ready denies, `git -C`, one-call lock); fewer `PARTIAL` hand-backs (DONE means pushed).
- No local full suite starts by mistake in a `wi/*` commit; the first full-suite result is PR CI on the tip, as today.
- Tier 0 merges lose a second pair of eyes; the guards, `check-item` and `pr-green` stay, and the tier is measured before it is kept.
- Guards are guardrails, not security boundaries, and fail open.

## Gates unchanged

The prod-DB rule (`data/budget.sqlite` hands-off); ADR-0099 (operator go per drill, `drill` concurrency group, release only from GitHub Actions); ADR-0130 (guards, shrink-only allowlists, CI and pre-commit parity); full suite and e2e on every PR to `main`; `merge-item` guards; visual audits for frontend items; no `.github/workflows/*` edit in this feature (CI cost is #191).
