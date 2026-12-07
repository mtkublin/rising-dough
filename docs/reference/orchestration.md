# Orchestration: role agents, DoD and wave testing

Current rules. The run lifecycle (ledger, watcher, DONE means pushed, tiered review, `pr-green`) is decided in the [run-lifecycle ADR-0178](../adr/0178-orchestrator-run-lifecycle.md) (`orchestrator-run-lifecycle`, draft); it supersedes the parts of ADR-0150 named there. A mechanism marked (T-ORnn) is not merged yet: until it is, the text it replaces still applies. Why and history: [ADR-0150](../adr/0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) and [ADR-0066](../adr/0066-orchestrator-mode-skill.md) (both frozen). The flow lives in `.claude/skills/orchestrator-mode/SKILL.md`, role rules in `.claude/agents/`, the item brief template in `.claude/skills/orchestrator-mode/brief-common.md`.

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
- Roles (`.claude/agents/`): `explorer` (haiku, read-only), `implementer` (sonnet, full), `scribe` (haiku, docs), `reviewer` (sonnet, read-only plus Bash), `tester` (haiku, no edits; no wave tester any more, T-OR19), `visual-auditor` (sonnet, full; commits `docs/audits/<date>-<id>.md`, fixes no templates). The model on the Agent call overrides the frontmatter (ADR-0150 §2).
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

- Item agents commit on `wi/*` branches, where the `pytest-fast` hook is a no-op and every other hook runs (T-OR03; until it merges: `SKIP=pytest-fast`). They run only the test files their steps name, serially (`-p no:xdist`); never `-n auto`, suites or directories; at most 4 local e2e-file runs under the heavy lock, then push the `wi/**` branch; item branches get no push-triggered CI (`pr.yml` is `pull_request`/`workflow_dispatch` only, [ADR-0177](../adr/0177-ci-shape-release-drill-and-single-pr-gate.md)), so the e2e evidence is the PR's `pr.yml` run (the orchestrator opens the PR or dispatches `pr.yml` on the branch); before that the reviewer judges workflow changes statically ([run-lifecycle ADR](../adr/0178-orchestrator-run-lifecycle.md) §3; ADR-0150 amendment 2026-11-25 §1).
- DONE means pushed: an implementer never waits on, polls or watches CI; the reviewer is dispatched after the `pr.yml` run of the pushed sha has concluded (T-OR04; run-lifecycle ADR §2).
- Every implementer brief carries the pre-push checklist (`brief-common.md`): ruff check and format, `pre-commit run --all-files` (with `SKIP=pytest-fast` until T-OR03 merges), `just guards`, `lint-imports`, mypy, regenerated `tests/contract/routes.md` and `tests/e2e/crawl_inventory.json` when routes change, frozen-clock-safe tests (ADR-0150 amendment 2026-11-26 item 1).
- `pr-green` is the only definition of green: every required check of the PR head (the `pr-gate` job) complete and successful, e2e included; a cancelled or missing run is no verdict (T-OR10). The wave verdict is `pr-green` on the branch tip; there is no local wave tester and no `tester` per wave (T-OR19). Merge in a burst, then read the tip; the next wave's items may start meanwhile, merges wait for green.
- A draft PR opens at run start under the plan approval (D2); its description carries the run charter (T-OR20) and the run metrics (T-OR23).
- Heavy lock: one call, `scripts/ci/heavy.py` (T-OR05; until it merges: `/tmp/<plan>-heavy.lock`, second slot `-heavy-2.lock` only while the 5-minute load is under 2x cores). Single-file pytest takes none.

## Run state, review tiers, wrappers (run-lifecycle ADR §1, §6 to §9)

- Run state lives in a ledger outside the repo, `just orch item` / `just orch status` (T-OR14); one run watcher replaces the 20-minute heartbeat (T-OR15); a `SessionStart` `compact` hook re-injects run state and rules after compaction (T-OR16); the `RUN-STATE:` line carries counts (T-OR22).
- `check-item` prints `TIER 0` or `TIER 1`. Tier 0 merges without a `reviewer` agent; Tier 1 keeps it (D1, T-OR18).
- `drill-gate` (T-OR11) and `run-cancel` (T-OR12) wrap drill dispatch and run cancel and refuse unsafe calls (another drill-group run active; `terraform apply` in progress). The operator go per drill (ADR-0099) stays; only `mode=explore` is dispatchable, the upgrade drill runs inside `release.yml` ([ADR-0177](../adr/0177-ci-shape-release-drill-and-single-pr-gate.md)).
- A run has a charter and one risk class; CSP/security headers, terraform/drills/workflows, migrations and auth each get their own PR (D6, T-OR20). Before an infra task the planner writes the system model into the issue (T-OR21).
- Briefs are generated from the issue and the skill core stays at most 6 KB (T-OR17); `autoCompactWindow` stays 400000 (D4).

## Hook enforcement (`scripts/ci/agent_guard.py`, `.claude/settings.json`)

- `pre-tool` acts only for the six roles: denies `-n` other than 0/1/2; foreground waits (`sleep` over 30 s, `until`/`while` sleep loops, `gh run watch`) unless `run_in_background: true`; implementer suites, directory runs, whole-e2e runs and a fifth local e2e-file run; any suite, directory or e2e run for reviewer, visual-auditor, scribe, explorer. `tests/architecture` and `tests/ui_map` directories count as single files (ADR-0150 amendment 2026-11-25 §1, §2).
- Runtime budget per role (active minutes, idle gap capped at 15): implementer 60, tester 60, visual-auditor 45, reviewer 30, scribe 20, explorer 20. Past it: commit what is green, report `PARTIAL` (same amendment, §3).
- `stop` hook: an orchestrator session must end its last message with `RUN-STATE: waiting <what> | question <for the operator> | blocked <why> | paused <operator asked> | done`; the second stop in a row passes (§4).
- The guard fails open and is a guardrail, not a security boundary; a suite run disguised past it is guard-gaming for the reviewer (§6).
- Worktree git: a denied `cd <path> && git <args>` names the `git -C <path> <args>` command to use (T-OR06); every deny reason is copy-ready (T-OR07); a `SubagentStop` hook checks the report block once (T-OR08); main-thread rules for the orchestrator (T-OR09).
- A role agent's single-pytest-file command is plain: no `2>&1`, pipes, `&&` or `cd ... &&` before pytest (ADR-0150 amendment 2026-11-26 item 3).

## Run discipline

- No idle turns: in a run told to keep going, end no turn without 2 or more agents in flight when load allows and unblocked work exists, plus the run watcher (T-OR15; until it merges: a background heartbeat, `sleep 1200; echo heartbeat`, restarted each time). A finished agent with an unread report is not in flight; act on every report in the turn it arrives (ADR-0150 amendment 2026-11-25 "no idle turns", §5).
- Hotspots with one writer: `tasks.md` marks, `CHANGELOG.md`, the ADR index (scribe). Two items needing a missing shared helper: carve it out as an earlier item with one owner; `check_item.py` lists new top-level definitions and flags canonical-looking names (ADR-0150 §4; ADR-0130 §7).
- A GitHub workflow an item depends on that has never finished is run once first and its duration checked against `timeout-minutes` (ADR-0150 amendment 2026-11-25 §5).
- Review rules: security review for any public route (path secrets redacted in `uvicorn.access`; anonymous and credential responses carry `Cache-Control: no-store`); audits cover the failing-save error per form; a weakened or deleted test names its replacement assertion; flaky required checks get diagnostics and a deterministic experiment, never silent retries (ADR-0150 amendment 2026-11-26 items 7, 8).
- Remote sessions: the token has no `workflow` scope (a push touching `.github/workflows/*` is rejected; put the edit in a doc for the operator); `merge-item`'s trailing 403 on branch deletion is not a merge failure (same amendment, item 6).
- Task state lives in GitHub issues (closed by the PR's `Closes #n`), wave status in the plan's parent-issue Status section, run narrative in the PR description, one CHANGELOG line per release; the scribe no longer edits `tasks.md`, per-item CHANGELOG lines or `docs/runs/`. The orchestrator dispatches only Todo issues, moves them with `just issue-move`, checks them with `just issue-check` and `check_item --issue`, and leaves an evidence comment on every transition (ADR-0150 amendment 2026-12-03, ADR-0156).
