# ADR-0187: No-Stop Goal Runs: Precedence Rule, Fact-Based Stop Hook, Prework Entry Gate

- **Status**: Proposed (draft; numbered at merge with `just adr-number`)
- **Date**: 2026-12-13
- **Amends**: [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) §4 (human contract), [ADR-0178](0178-orchestrator-run-lifecycle.md) (watcher, Stop hook, ledger), [ADR-0175](0175-ui-reviewer-layered-design-references.md) §2 (the `ESCALATE` path), [ADR-0179](0179-fewer-operator-stops-handoffs-baselines-releases.md) (what still reaches the operator)
- **Relates to**: [ADR-0066](0066-orchestrator-mode-skill.md), [ADR-0099](0099-release-and-environment-policy.md)
- **Tasks**: plan `orch-autonomy`, parent #687, T-OA01 to T-OA06 (#688 to #693)

## Context

The operator forbids stops during a goal run ("green PR", "live on prod"), yet December runs lost about 47 idle hours (operator analysis of 28 orchestrator sessions, 18 Nov to 13 Dec, 2,095 turn-ends, 73 compactions).

| Run | Idle | Cause |
|-----|------|-------|
| D-DORMANT | ~10 h | `ui-reviewer` `ESCALATE`; 54 heartbeat turns answered "waits on your a or b" |
| licensing | 7.7 h | charter stop "LICENSE approved" |
| invite-emails | 6.8 h | merge question after all items merged, stop guard inactive |
| feedback | 6.2 h | implementer report lost, no watcher |
| starter-dev | 5.7 h | poller hung (rate limit), no wake source |
| docs-diet | 4.7 h | external timer became "resume on your ping" |
| orch-mode | 4.2 h | merge question after all items merged |
| goals T-GS32 | ~1.2 h | auto-mode denial, no fallback |

Compaction is not the cause. Stops per 100 turn-ends by compaction count: 7.8 (0), 8.9 (1), 11.6 (2), 7.2 (3), 6.6 (4+), no trend. 18% of stops fall within 60 min after a compaction against 31% of all turn-ends. All 13 compaction summaries checked kept the no-stop instruction verbatim. Compaction does lose detail (an old-run poller ran on after two compactions): that is for steering, not for splitting sessions. The causes are a lower-layer gate (`ESCALATE`, human contract, charter) outranking the no-stop lock, and a stop that no fact-based check refuses.

Claude Code facts used: the Stop hook input has `background_tasks`, `session_crons` and `stop_hook_active`; Claude Code ends the turn itself after 8 consecutive Stop-hook blocks (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`); PreCompact stdout becomes summary instructions.

## Decision

### 1. Precedence rule

> While a run with a no-stop goal is active (the operator set a goal such as "green PR" or "live on prod" and the prework is done), the only operator waits are the GitHub `prod` approval click, prod instance data (the prod VM DB and its bucket backups; was `data/budget.sqlite` until ADR-0189), and an action the harness denies with no allowed alternative. Every other decision, including a reviewer `ESCALATE`, an intent change, a decision no document settles, marking ready, merging the work PR to `main` and publishing a release the goal names, is closed by: apply the recommended option, record it (`just orch decision add` and the PR's "Decisions and questions"), and file a follow-up issue the operator can use to override it. That record closes the gate. When the harness denies the recommended option, take the next option that needs no denied action; if none exists, park that item, finish everything else, and file the follow-up. Never wait, never route around a denial.

The rule outranks every lower-layer gate below. Questions reach the operator only in the final report; mid-run the RUN-STATE shows the count, not the list.

| Situation | Today | During a no-stop run |
|-----------|-------|----------------------|
| `ui-reviewer` `ESCALATE` (ADR-0175 §2) | waits for the operator's answer | `Decision D-<n>: <choice> (follow-up #<N>)` closes it; reviewer cites it, may PASS |
| New design without `/designer` | `BLOCKED`, needs `/designer` | existing components and tokens only; the design question becomes the follow-up |
| Push to `main`, mark ready, merge, release the goal names | human contract (ADR-0150 §4) | the orchestrator does it, recorded; the `prod` approval click still waits |
| A decision no document settles | operator question | recommended option, recorded, follow-up |
| GitHub settings or secrets | operator | done before the run (prework) or an `operator` task outside it |
| Auto-mode denial | stop | next option needing no denied action; else park the item, follow-up |
| Item failed on Opus | operator | split or park, follow-up |

### 2. Fact-based Stop hook (`agent_guard`)

While the ledger run is active (an item not merged **or** phase not `done`; fail open on error) the hook refuses a stop when:

- the payload shows no running `background_tasks` and no `session_crons` (no wake source);
- the RUN-STATE is `question` or `blocked`, or the text asks the operator ("waits on your", "awaiting operator", "your a or b"), unless it names the `prod` approval **and** a wake source is live.

The refusal never suggests `blocked`: it says to apply the rule or start a wake source (`just orch-watch` in the background, a cron heartbeat). Refusals ignore `stop_hook_active`; the Claude Code cap of 8 blocks is the backstop. The missing-RUN-STATE format refusal keeps its single try. The ledger gains `goal` and `phase` (`items`, `release`, `done`), so the release phase after the last merge is guarded.

### 3. Liveness: `orch-watch` is the one wake source

`orch-watch` exits with an event line for each of: `gh-error` (3 failures in a row; a rate limit backs off instead), `item <ID> new-commit`, `item <ID> silent` (no commit for 45 min), and `timer` (`--until <UTC>`, for external waits). Start step: `orch-watch` plus a 10-minute cron heartbeat whose prompt applies the rule.

### 4. Compaction: steer, re-inject, do not split

A `PreCompact` hook (`just orch precompact`) tells the summarizer to keep verbatim the goal, charter and pre-approvals, the rule, open items with branch and agent ids, the last 5 decisions and known CI run ids. The SessionStart compact block adds the goal and a one-line rule.

### 5. Prework entry gate

The orchestrator refuses to start (a plain refusal, no question) when the parent Feature has no run charter, or an open `operator` task or charter stop the run would wait on. `/feature-prework` DoR: no planned item waits on a human after dispatch; legal, secret and settings steps are done before the run or split into a `T-xxNb` operator task outside it; no charter stops.

## Consequences

- Amends ADR-0150 §4: the human contract shrinks to the `prod` approval, prod DB and harness denials for goal runs; "a decision no document settles", "item failed on Opus" and push/ready/merge named by the goal leave it.
- Amends ADR-0178: Stop hook, ledger and watcher as above.
- Amends ADR-0175 §2 and ADR-0179: in a no-stop run a recorded orchestrator decision plus follow-up closes `ESCALATE`; `check_ui` and G33 accept such a record. Outside no-stop runs the operator still answers.
- A wrong recommended option ships until the operator overrides it through the follow-up; the PR's "Decisions and questions" is the review surface.
- Prework gets stricter: a run starts later, but cannot stall on a planted stop.

## Alternatives considered

- **Split runs at compaction**: rejected; stop rates show no trend with compaction count and summaries kept the instruction.
- **Automatic hand-over to a fresh session** (`claude --bg`): rejected; it loses live state and does not touch the causes (gate precedence, no wake source).
- **Raise `autoCompactWindow`**: rejected; compaction is not the cause.
- **Prompt text alone**: rejected; the no-stop text was already present in every stalled run, so enforcement is by hook facts.
