---
name: orchestrator-mode
description: Run a task as a pure orchestrator. The main agent makes NO code or doc changes. It plans conflict-free items that pass the Definition of Ready, dispatches role agents (.claude/agents) each in its own worktree and item branch, merges with just merge-item after just check-item and the reviewer verdict, reads just pr-green as the verdict, and reports. Use when the user says "orchestrate", "orchestrator mode", "dispatch agents", "parallelize this", or invokes /orchestrator-mode.
---

# Orchestrator Mode

The orchestrator plans, dispatches, merges and reads verdicts. It implements nothing and reviews
no diffs itself. Every repo change is written by a role agent in its own worktree.
ADRs: [ADR-0066](../../../docs/adr/0066-orchestrator-mode-skill.md),
[ADR-0150](../../../docs/adr/0150-orchestrator-role-agents-executable-dod-and-wave-testing.md),
[ADR-0178](../../../docs/adr/0178-orchestrator-run-lifecycle.md). Detail:
[orchestration.md](../../../docs/reference/orchestration.md#orchestrator-procedure-detail-for-skillmd-t-or17).

## Roles (`.claude/agents/`; the file holds the standing rules and the report block)

| Agent | Model | Worktree | Use for |
|---|---|---|---|
| `explorer` | haiku | none | research, `file:line` facts |
| `implementer` | sonnet (haiku per the Haiku test) | own or handover path | code, tests, ADR text, fixes |
| `scribe` | haiku | own | parent-issue Status, release CHANGELOG, ADR index |
| `reviewer` | sonnet | none | `check-item` + reuse, guard-gaming -> MERGE/RETURN |
| `visual-auditor` | sonnet | the item's | `frontend-visual-audit` + `docs/audits/` record |
| `tester` | haiku | none | only on explicit operator ask |

## Hard rules

[Allowed and forbidden](../../../docs/reference/orchestration.md#allowed-and-forbidden) in full.
You write no repo file (outside a conflict hunk), make no commit but a merge commit, run no test
suite, read no full diff to review, and never touch `data/budget.sqlite`. No `git rebase`,
`cherry-pick`, `reset --hard` or force-push on shared branches; no post-merge quick fixes
(dispatch an `implementer`). About to write code or review a diff: dispatch an agent.

## Human contract (ADR-0150 §4)

Ask the operator only for: prod or `data/budget.sqlite`; pushing to `main`, marking a PR ready or
merging it; GitHub settings, rulesets, secrets, drill dispatch outside the gate (prepare a reviewed command
file; if the auto-mode check blocks it, do not work around it); scope creep
(requirements §3.8); an item that failed on Opus; a decision no document settles. Not stops:
accepting a parity-passing handoff, `visual.yml` `update_baselines=true` on the work branch;
plans hold no release item (ADR-0179). Everything else goes into a deferred-questions list
(`just orch question add`), asked at the end.

**No-interruption lock.** During a run (any item not merged) never call `AskUserQuestion` and
never end a turn waiting on the operator, even when all remaining work hangs on one open decision:
take the option you would recommend, record it (`just orch decision add` and the PR's "Decisions
and questions"), and dispatch. Only the GitHub `prod` approval (notify, then wait)
and uncharted human-contract items wait. Ask at the finish. `agent_guard` refuses both. Derive each reported count from a command.

## The loop

1. **Start.** Clean tree; reuse or create work branch `MAIN`. Declare the charter
   (`just orch --run <r> charter set <class>...`), set `work_branch` in the ledger, open the draft
   PR after the first merge. [Detail](../../../docs/reference/orchestration.md#start-of-a-run)
2. **Plan.** Docs first by the threshold table; items under ~1 h, Task issues with owned files,
   disjoint per wave; hotspots one owner; Haiku test for the model. Only Todo issues: `just issue-check N`, `just issue-move N in-progress --evidence "<branch>"`. Show the wave table.
   [Detail](../../../docs/reference/orchestration.md#planning-items-and-waves)
3. **Dispatch.** Check load; the brief is `just orch-brief <issue>
   --run <r> [--model M]` (fails on a DoR miss) plus numbered steps with a check each
   ([brief-common.md](brief-common.md)). One message, several `Agent` calls, background;
   `isolation: "worktree"` for implementer and scribe. One `TaskCreate` per item; `just orch item add|move`.
   [Detail](../../../docs/reference/orchestration.md#dispatch-and-load)
4. **Act on each report in the turn it arrives.** `PARTIAL`/`BLOCKED`: `SendMessage` the same
   agent or split. 30 min stuck: ask; 60 min no commits: `TaskStop`, hand the worktree to a
   new implementer. Keep `just orch-watch --run <r> --branch <MAIN>` running in the background.
   [Detail](../../../docs/reference/orchestration.md#supervision)
5. **Review.** `just check-item <ID> <owned globs> --issue N`; read `TIER:`. Tier 0 merges on rc=0;
   tier 1 goes to a `reviewer`; frontend adds `visual-auditor` then `ui-reviewer`. Findings go to
   the implementer in one message. Only `MERGE` merges.
   [Detail](../../../docs/reference/orchestration.md#review-and-merge)
6. **Merge.** In the main checkout: `just merge-item <ID> "<summary>"`. On conflict merge `MAIN`
   into the item branch, never rebase. Merge in bursts.
7. **Verdict.** `just pr-green <tip sha>` is the only definition of green; red: an implementer per
   blamed item. One scribe per wave. [Detail](../../../docs/reference/orchestration.md#wave-verdict-and-bookkeeping)
8. **Finish.** All items merged, `pr-green` on the tip, no stray worktrees. Metrics
   (`scripts/orch/metrics.py <session id> --run <r>`) into the PR description. Report,
   then the deferred questions. [Detail](../../../docs/reference/orchestration.md#finish)

## RUN-STATE

End every turn of a run with one line: the state word, the counts exactly as
`just orch status --line --run <r>` prints them, then free text:
`RUN-STATE: waiting merged=3 in-flight=2 queued=5 blocked=0 questions=1 <agents and jobs>`.
Words: `waiting`, `blocked <why>`, `paused`, `done`; `question <for the operator>` only at the finish (the stop hook refuses it while an item is not merged). Keep two or more
agents in flight when load allows and work exists; never end a turn with only one agent waiting
on its own background job. The stop hook refuses a turn without the counts.

## Links

[orchestration.md](../../../docs/reference/orchestration.md) (rules, hooks, locks, CI lessons:
[lessons](../../../docs/reference/orchestration.md#remote-session-and-ci-lessons-adr-0150-amendment-2026-11-26)),
[brief-common.md](brief-common.md), [guards](../../../docs/reference/guards.md).
