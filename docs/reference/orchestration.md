# Orchestration: role agents, DoD and wave testing

Current rules. Why and history: [ADR-0150](../adr/0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) and [ADR-0066](../adr/0066-orchestrator-mode-skill.md) (both frozen). The flow lives in `.claude/skills/orchestrator-mode/SKILL.md`, role rules in `.claude/agents/`, the item brief template in `.claude/skills/orchestrator-mode/brief-common.md`.

## Work branches and worktrees

- A main work branch is mandatory: created at start unless the session already is on a non-default work branch (ADR-0066 §2).
- Work is split into waves of conflict-free items; shared sequence numbers (ADR, migration) are pre-assigned by the orchestrator (ADR-0066 §3).
- Each item runs in its own worktree on branch `wi/<main>/<id>` and gets a brief carrying the `CLAUDE.md` repo rules (prod DB hands-off, docs first) (ADR-0066 §4).
- Conflicts are resolved by merging the main work branch into the item branch, never by rebase; the item then merges with `--no-ff` (ADR-0066 §5).
- Merged worktrees and branches are pruned immediately; `just merge-item` runs guards, `lint-imports`, ruff and mypy before the push and prunes only on success, because merges skip hooks (ADR-0066 §6, amendment 2026-11-22).
- Heavy runs (full e2e, full suite, visual baselines, mutation) go to a GitHub workflow where one exists; item agents are sized under about 1 h. Merge review rejects guard-gaming: a syntactic dodge goes back to the agent (ADR-0066 amendment 2026-11-22).
- The brief is the shared `brief-common.md` plus the item part (ADR-0066 amendment 2026-11-22, T-Q303).

## Roles

- The orchestrator plans, dispatches, merges and reads verdicts; it writes no repo files and reviews no diffs. Per item it reads the `scripts/ci/check_item.py` output and the `reviewer` verdict (ADR-0150 §1). Merging is `just merge-item`; trivial conflict hunks stay with the orchestrator, semantic ones go to an `implementer`.
- Roles (`.claude/agents/`): `explorer` (haiku, read-only), `implementer` (sonnet, full), `scribe` (haiku, docs), `reviewer` (sonnet, read-only plus Bash), `tester` (haiku, no edits), `visual-auditor` (sonnet, full; commits `docs/audits/<date>-<id>.md`, fixes no templates). The model on the Agent call overrides the frontmatter (ADR-0150 §2).
- No layer agents, no devops agent: prod, GitHub settings and drills are operator-gated (ADR-0150 §2).
- Frontend item: implementer, then `visual-auditor` and `reviewer` dispatched together; the orchestrator reruns `just check-item` on the final sha before merging (ADR-0150 amendment 2026-11-25, §5).

## Items and contracts

- One item is one coherent change under about 1 h, one page or at most two dialogs; an item over twice its estimate is split along the same seam next time (ADR-0150 §3, amendments 2026-11-25).
- Haiku test for an `implementer` item: at most 2 source files plus tests; no new public function, schema, SQL or migration; each step copies a named `file:line` pattern; acceptance criteria are commands. Escalation: Haiku fails once, retry on Sonnet; Sonnet fails twice, Opus (ADR-0150 §3).
- Definition of Ready: goal and task id; owned and forbidden files; pre-assigned ADR and migration numbers; numbered steps with a check each; acceptance criteria as commands (single test files only); base sha, heavy-lock name, model (ADR-0150 §4, amendment 2026-11-25 §5).
- Definition of Done is `just check-item <ID> <globs>` (`scripts/ci/check_item.py`): branch ahead of the work branch, changed files inside the owned list, hotspots untouched, commit subjects `type(<ID>...):` with the id exactly as written, allowlist totals not risen, added suppressions listed, template or CSS change has a `docs/audits/*.md` record, new top-level definitions listed (ADR-0150 §4, amendment 2026-11-26 item 9).
- Report block (every role): `STATUS`, `BRANCH`, `SHA`, `STEPS`, `CHECKS`, `SEARCHED/REUSED/NEW_HELPER`, `ALLOWLISTS`, `LEFT`, `QUESTIONS`. A subagent's `SubagentHandback` is its only final report (ADR-0150 §4, amendment 2026-11-26 item 4).
- The orchestrator stops for the operator only for: prod or `data/budget.sqlite`; push to `main`, opening or readying a PR; GitHub settings, rulesets, secrets, drill dispatch outside the gate; scope creep into later work; an item that failed on Opus; a decision no document settles. Other questions go to a deferred list asked at the end. Counts reported to the operator come from a command (ADR-0150 §4).

## Testing in a run

- Item agents commit with `SKIP=pytest-fast` and run only the test files their steps name, serially (`-p no:xdist`); never `-n auto`, suites or directories; at most 4 local e2e-file runs under the lock, then push. Item branches get no CI runs (ADR-0177): the e2e evidence is the PR's `pr.yml` run (or `gh workflow run pr.yml --ref <branch>` once `pr.yml` is on `main`); before that the reviewer judges workflow changes statically (ADR-0150 §5).
- Every implementer brief carries the pre-push checklist (`brief-common.md`): ruff check and format, `SKIP=pytest-fast pre-commit run --all-files`, `just guards`, `lint-imports`, mypy, regenerated `tests/contract/routes.md` and `tests/e2e/crawl_inventory.json` when routes change, frozen-clock-safe tests (ADR-0150 amendment 2026-11-26 item 1).
- The first full-suite result is GitHub CI on the merged tip. Merge in a burst, then wait for the tip's CI; a cancelled run is no verdict (same amendment, item 2).
- Wave verdict = `gh workflow run pr.yml --ref <branch>` (the `pr-gate` result; [ADR-0177](../adr/0177-ci-shape-release-drill-and-single-pr-gate.md)). That works only once `pr.yml` is on the default branch; until then the verdict is the `ci.yml`/`e2e.yml` run on the work branch's draft PR. No local wave tester (operator decision 2026-11-26). The next wave's items may start meanwhile; merges wait for green. Locks (single-file pytest takes none) are in the next bullet.
- Locks: single-file pytest takes none; two slots (`/tmp/<plan>-heavy.lock`, `-heavy-2.lock`), the second only while the 5-minute load is under 2x cores. An agent that gives up on a lock stops its own waiter (ADR-0150 amendments 2026-11-25, 2026-11-26 item 5).

## Hook enforcement (`scripts/ci/agent_guard.py`, `.claude/settings.json`)

- `pre-tool` acts only for the six roles: denies `-n` other than 0/1/2; foreground waits (`sleep` over 30 s, `until`/`while` sleep loops, `gh run watch`) unless `run_in_background: true`; implementer suites, directory runs, whole-e2e runs and a fifth local e2e-file run; any suite, directory or e2e run for reviewer, visual-auditor, scribe, explorer. `tests/architecture` and `tests/ui_map` directories count as single files (ADR-0150 amendment 2026-11-25 §1, §2).
- Runtime budget per role (active minutes, idle gap capped at 15): implementer 60, tester 60, visual-auditor 45, reviewer 30, scribe 20, explorer 20. Past it: commit what is green, report `PARTIAL` (same amendment, §3).
- `stop` hook: an orchestrator session must end its last message with `RUN-STATE: waiting <what> | question <for the operator> | blocked <why> | paused <operator asked> | done`; the second stop in a row passes (§4).
- The guard fails open and is a guardrail, not a security boundary; a suite run disguised past it is guard-gaming for the reviewer (§6).
- A role agent's single-pytest-file command is plain: no `2>&1`, pipes, `&&` or `cd ... &&` before pytest (ADR-0150 amendment 2026-11-26 item 3).

## Run discipline

- No idle turns: in a run told to keep going, end no turn without 2 or more agents in flight when load allows and unblocked work exists, plus a background heartbeat (`sleep 1200; echo heartbeat`, restarted each time). A finished agent with an unread report is not in flight; act on every report in the turn it arrives (ADR-0150 amendment 2026-11-25 "no idle turns", §5).
- Hotspots with one writer: `tasks.md` marks, `CHANGELOG.md`, the ADR index (scribe). Two items needing a missing shared helper: carve it out as an earlier item with one owner; `check_item.py` lists new top-level definitions and flags canonical-looking names (ADR-0150 §4; ADR-0130 §7).
- A GitHub workflow an item depends on that has never finished is run once first and its duration checked against `timeout-minutes` (ADR-0150 amendment 2026-11-25 §5).
- Review rules: security review for any public route (path secrets redacted in `uvicorn.access`; anonymous and credential responses carry `Cache-Control: no-store`); audits cover the failing-save error per form; a weakened or deleted test names its replacement assertion; flaky required checks get diagnostics and a deterministic experiment, never silent retries (ADR-0150 amendment 2026-11-26 items 7, 8).
- Remote sessions: the token has no `workflow` scope (a push touching `.github/workflows/*` is rejected; put the edit in a doc for the operator); `merge-item`'s trailing 403 on branch deletion is not a merge failure (same amendment, item 6).
- Task state lives in GitHub issues (closed by the PR's `Closes #n`), wave status in the plan's parent-issue Status section, run narrative in the PR description, one CHANGELOG line per release; the scribe no longer edits `tasks.md`, per-item CHANGELOG lines or `docs/runs/`. The orchestrator dispatches only Todo issues, moves them with `just issue-move`, checks them with `just issue-check` and `check_item --issue`, and leaves an evidence comment on every transition (ADR-0150 amendment 2026-12-03, ADR-0156).
