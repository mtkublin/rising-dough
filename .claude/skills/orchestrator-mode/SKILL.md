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
suite, read no full diff to review, and never touch prod instance data. No `git rebase`,
`cherry-pick`, `reset --hard` or force-push on shared branches; no post-merge quick fixes
(dispatch an `implementer`). About to write code or review a diff: dispatch an agent.

## Human contract (ADR-0150 §4)

Ask the operator only for: prod or its data; pushing to `main`, marking a PR ready or
merging it, unless the run's goal names it; GitHub settings, rulesets, secrets, drill dispatch outside the gate
(prepare a reviewed command file); scope creep (requirements §3.8). A failed-on-Opus item is
split or parked with a follow-up issue. Not stops: a parity-passing handoff, `visual.yml`
`update_baselines=true` on the work branch (ADR-0179). Else: `just orch question add`, asked at the end.

**Precedence rule.** While a run with a no-stop goal is active (the
operator set a goal such as "green PR" or "live on prod" and the prework is done), the only operator
waits are the GitHub `prod` approval click, prod instance data, and an action the harness denies with
no allowed alternative. Every other decision, including a reviewer `ESCALATE`, an intent change, a
decision the documents leave open, marking ready, merging the work PR to `main` and publishing a release the
goal names, is closed by: apply the recommended option, record it (`just orch decision add` and the PR's
"Decisions and questions"), and file a follow-up issue the operator can use to override it. That record
closes the gate. When the harness denies the recommended option (auto-mode), take the next option that
needs no denied action; if none exists, park that item, finish everything else, file the follow-up.
A new allowlist entry or suppression an item needs (the cause is unfixable without breaking another guard) is the same kind of call, not a harness denial: take the best judgement (the entry, named in the brief, with its ADR-0130 amendment in the same commit; or a code alternative), record it, file an `operator` follow-up to override or park it with `just orch question add` for the finish (before the PR merge or the release, per the goal).
Never wait, never route around a denial. No `AskUserQuestion`, no turn ending on a wait (`agent_guard` refuses both). Counts come from a command.

## The loop

1. **Start.** Entry gate: no run charter in the parent Feature's Status, or an open `operator`
   sub-issue the run would wait on: refuse in plain text naming the `/feature-prework` step (ad-hoc
   tasks with no parent Feature are exempt). Clean
   tree; reuse or create work branch `MAIN`. Declare the charter
   (`just orch --run <r> charter set <class>...`), set `work_branch` in the ledger, set the goal and
   phase (`just orch --run <r> goal set "..."`, `phase set items`), start `just orch-watch --run <r>
   --branch <MAIN>` in the background and a 10-minute `CronCreate` heartbeat whose prompt is "apply
   the precedence rule; never wait on the operator"; open the draft
   PR after the first merge. [Detail](../../../docs/reference/orchestration.md#start-of-a-run)
2. **Plan.** Docs first by the threshold table; items under ~1 h, Task issues with owned files,
   disjoint per wave; hotspots one owner; Haiku test for the model. Only Todo issues: `just issue-check N`, `just issue-move N in-progress --evidence "<branch>"`. Show the wave table.
   [Detail](../../../docs/reference/orchestration.md#planning-items-and-waves)
3. **Dispatch.** Check load; the brief is `just orch-brief <issue>
   --run <r> [--model M]` (fails on a DoR miss) plus numbered steps with a check each
   ([brief-common.md](brief-common.md)). One message, several `Agent` calls, background;
   `isolation: "worktree"` for implementer and scribe. One `TaskCreate` per item; `just orch item add|move <n>`.
   The issue number is the work id: branch `wi/<work>/<n>`, subjects `<type>(#<n>): ...`; T-ids stay valid.
   [Detail](../../../docs/reference/orchestration.md#dispatch-and-load)
4. **Act on each report in the turn it arrives.** `PARTIAL`/`BLOCKED`: `SendMessage` the same
   agent or split. 30 min stuck: ask; 60 min no commits: `TaskStop`, hand the worktree to a
   new implementer. Keep the watcher running.
   [Detail](../../../docs/reference/orchestration.md#supervision)
5. **Review.** `just check-item <n> <owned globs> --issue N`; read `TIER:`. Tier 0 merges on rc=0;
   tier 1 goes to a `reviewer`; frontend adds `visual-auditor` then `ui-reviewer`. Findings go to
   the implementer in one message. Only `MERGE` merges.
   [Detail](../../../docs/reference/orchestration.md#review-and-merge)
6. **Merge.** In the main checkout: `just merge-item <n> "<summary>"`. On conflict merge `MAIN`
   into the item branch, never rebase. Merge in bursts. `merge-item` closes the item issue (refused: tick the AC, `just issue-move <n> closed --evidence <sha>`).
7. **Verdict.** `just pr-green <tip sha>` is the only definition of green; red: an implementer per
   blamed item. One scribe per wave. [Detail](../../../docs/reference/orchestration.md#wave-verdict-and-bookkeeping)
8. **Finish.** `phase set done`; all items merged, `pr-green` on the tip, no stray worktrees. Metrics
   (`scripts/orch/metrics.py <session id> --run <r>`) into the PR description. Report,
   then the deferred questions. [Detail](../../../docs/reference/orchestration.md#finish)

## RUN-STATE

End every turn of a run with one line: the state word, the counts exactly as
`just orch status --line --run <r>` prints them, then free text:
`RUN-STATE: waiting merged=3 in-flight=2 queued=5 blocked=0 questions=1 <agents and jobs>`.
Words: `waiting`, `blocked <why>` (only a harness denial with no alternative), `paused`, `done`; `question <for the operator>` only at the finish; mid-run, deferred questions appear only as the count, never listed. Keep two or more
agents in flight when load allows and work exists; never end a turn with only one agent waiting
on its own background job. The stop hook refuses a turn without the counts.

## Links

[orchestration.md](../../../docs/reference/orchestration.md) (rules, hooks, locks, CI lessons:
[lessons](../../../docs/reference/orchestration.md#remote-session-and-ci-lessons-adr-0150-amendment-2026-11-26)),
[brief-common.md](brief-common.md), [guards](../../../docs/reference/guards.md).
