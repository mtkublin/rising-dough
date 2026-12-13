# ADR-0150: Orchestrator v2: Role Agents, an Executable Definition of Done and One Test Run per Wave

- **Status**: Accepted; frozen 2026-12-03 (T-DD11): current rules in [reference/orchestration.md](../reference/orchestration.md); partly superseded by [the orchestrator run-lifecycle ADR](0178-orchestrator-run-lifecycle.md) (see its "Supersedes"); §4 subject id superseded by [the issue-number work-ids ADR](NNNN-issue-number-work-ids.md)
- **Date**: 2026-11-24
- **Amends**: [ADR-0066](0066-orchestrator-mode-skill.md) (orchestrator scope, model choice, briefs, merge review); [ADR-0120](0120-pre-commit-is-the-local-gate.md) §1 and amendment 2026-11-22 (the test gate for orchestrated item agents only)
- **Related**: [ADR-0097](0097-per-batch-ci-policy-and-fast-precommit-pytest.md), [ADR-0099](0099-release-and-environment-policy.md), [ADR-0108](0108-faster-ci-parallel-tests-and-change-based-inner-loop.md), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md) §7
- **Tasks**: T-Q324 to T-Q329; amendment 2026-11-25: T-Q330 to T-Q332 (`docs/plans/quality-audit/tasks.md`)

## Context

The orchestrator-mode skill (ADR-0066) has grown to about 300 lines of prose, plus a shared brief. Runs since 2026-11-19 keep showing the same failures, even though each one is already written down as a rule:

- **CPU.** Each item agent runs the pytest hook on every commit. A docs commit runs the full suite (the `_unseen-paths` fallback). With N agents that is N parallel suites. Load reached 50 to 110 on 8 cores more than once. One cause was an agent using `-n auto` although the brief said not to, so a prose rule did not prevent it.
- **Orchestrator context.** The orchestrator reads diffs, `rg` output and long reports to check each item (duplication, scope, audit record, allowlists). That fills its context and is mostly mechanical.
- **Model mix.** Almost every agent runs on Sonnet. Haiku is allowed for "mechanical" items, but briefs are long and the items mix code with doc bookkeeping, so few items qualify.
- **Hotspots.** Under the docs-first rule nearly every item edits `tasks.md`, `CHANGELOG.md` and the ADR index. These are the usual merge conflicts, and each of these edits triggers a full-suite hook run.
- **No measurements.** There is no record of wall time, retries or model per item, so changes to the model mix or to item sizing cannot be judged.

The operator proposed (2026-11-24): an orchestrator that only plans, dispatches and checks; atomic work; more Haiku; hard contracts (DoR, DoD, acceptance criteria) between the orchestrator, the agents and the human; testing moved out of the implementers into a dedicated tester per wave; and specialized agent types. The review accepted these with changes (below). The operator accepted the review as written.

## Decision

### 1. The orchestrator plans, dispatches, merges and reads verdicts

The orchestrator writes no repo files (unchanged). It also stops reviewing diffs itself. Per item it reads two things: the output of `scripts/ci/check_item.py` (§4) and the `reviewer` agent's verdict. Merging stays with the orchestrator, because `just merge-item` is a deterministic script (T-Q304). Trivial conflict hunks stay with it as well (ADR-0066). A semantic conflict goes to an `implementer`.

### 2. Role agents in `.claude/agents/`, split by role, not by tech layer

Each role is a subagent definition. Its frontmatter pins the model and restricts the tools, and the role's standing rules live in its system prompt. This replaces most of `brief-common.md`:

| Agent | Model | Tools | Job |
|---|---|---|---|
| `explorer` | haiku | read-only | Research for planning. Returns `file:line` facts, no fixes. |
| `implementer` | sonnet | full | Code, tests and ADR or requirement text for one item, in its own worktree, within the files it owns. Also takes over a stuck worktree or resolves a semantic conflict. |
| `scribe` | haiku | full, docs only by rule | Wave bookkeeping: `tasks.md` ✅ marks, `CHANGELOG.md` lines, ADR index rows, and the run log (§7). |
| `reviewer` | sonnet | read-only plus Bash | Runs `check_item.py` and checks what the script cannot: reuse of canonical modules, guard-gaming, test values, brief compliance. Returns `MERGE` or `RETURN` with evidence. |
| `tester` | haiku | Bash, no edits | The wave test run (§5). Reports failing node ids and the merge commit each one is blamed on. |
| `visual-auditor` | sonnet | full | Runs the `frontend-visual-audit` skill on an item's worktree and commits `docs/audits/<date>-<id>.md`. Does not fix templates. |

- **Not split by layer.** Slices in this repo are vertical (router, service, template, test), so `ui-dev` and `backend-dev` agents would create handoffs inside one feature. A template item is an `implementer` item followed by a `visual-auditor` run in the same worktree, so the implementer does not carry the audit skill.
- **No devops agent.** Prod, GitHub settings and drills are gated on the operator (ADR-0099). Ops items are `implementer` items, and every operator step goes into the human contract (§4).
- **Model override.** The `model` given on the Agent call overrides the frontmatter. The orchestrator passes `model: "haiku"` to an `implementer` for items that pass the Haiku test (§3).

### 3. Atomic steps inside an item; items have a size floor; the Haiku test

- **Not more agents.** Each agent has a fixed overhead (worktree, `just worktree-init`, reading the brief, a merge). A finer split also multiplies hotspot conflicts. An item stays one coherent change, under about 1 h (ADR-0066 amendment 2026-11-22), and at least one commit of real code or doc content. Bookkeeping is not an item: the scribe does it.
- **Atomic steps.** The brief's body is a numbered step list. Each step names its file and function and a check (a command with its expected result). The agent works through the list in order and reports each step.
- **Haiku test.** An `implementer` item goes to Haiku when all of the following hold:
  - it touches at most 2 files of source plus their tests;
  - it adds no new public function and no schema, SQL or migration change;
  - each step copies an existing pattern the brief names by `file:line`;
  - its acceptance criteria are commands.

  Every `explorer`, `scribe` and `tester` run is Haiku by definition.
- **Escalation ladder.** If Haiku fails an item once, the retry runs on Sonnet. If Sonnet fails the same item twice, the next try runs on Opus. Each escalation goes in the run log.

### 4. Contracts: Definition of Ready, an executable Definition of Done, a report schema, a human contract

- **Definition of Ready.** The orchestrator dispatches an item only if its brief has:
  - the goal and the task id;
  - the files it owns and the files it must not touch;
  - pre-assigned ADR and migration numbers;
  - the numbered steps (§3);
  - acceptance criteria written as commands (pytest node ids, `rg` expectations, `just` recipes);
  - the base sha, the heavy-lock name and the model.

  An item that fails this goes back to planning or to an `explorer` first.
- **Definition of Done = `scripts/ci/check_item.py <ID>`.** The script checks mechanically:
  - the item branch exists and is ahead of the work branch;
  - every changed file is in the owned list;
  - scribe hotspots are untouched unless the item is the scribe's;
  - commit subjects follow `type(<ID>...):`;
  - allowlist totals did not rise;
  - added suppressions are listed;
  - a template or CSS change adds a `docs/audits/*.md` record;
  - new top-level definitions are listed, flagged when the name looks like a Canonical modules concept.

  Its exit code decides. The handoff checklist in CLAUDE.md stays the human-readable DoD. The script automates the parts of it that can be checked without judgment.
- **Report schema.** Every role ends with the same block: `STATUS` (`DONE` / `PARTIAL` / `BLOCKED`), `BRANCH`, `SHA`, `STEPS` (one line per step with its check result), `CHECKS` (command and exit code), `SEARCHED/REUSED/NEW_HELPER`, `ALLOWLISTS`, `LEFT`, `QUESTIONS`. Prose goes after the block. The orchestrator acts on the block alone.
- **Human contract.** The orchestrator stops and asks the operator only for:
  - anything that touches prod or `data/budget.sqlite`;
  - pushing to `main`, opening a PR, or marking one ready;
  - GitHub settings, rulesets, secrets, or drill dispatch outside the gate;
  - scope creep into v2 or out-of-scope items (requirements §3.8);
  - an item that failed on Opus (§3);
  - a decision the requirements and ADRs do not settle.

  Every other question goes into the run's deferred-questions list and is asked at the end. Before any count is reported to the operator, it is derived from a command.

### 5. One test run per wave; implementers commit without the pytest hook

Applies to item agents in an orchestrated run only. Single-agent work keeps ADR-0120 unchanged.

- **Item agents commit with `SKIP=pytest-fast`.** All other hooks still run: ruff, ruff-format, mypy, import-linter, sqlfluff, djlint, stylelint, bandit, detect-secrets. While developing, an agent runs only the test files it writes or names in its steps, serially (`-p no:xdist`). `--no-verify` stays banned.
- **The wave tester.** When every item of a wave is merged, and no merge or agent is in flight, the orchestrator dispatches one `tester`. The tester takes the heavy lock and runs `just test-changed <wave-base-sha>` in the main checkout. That command uses testmon selection, or the full suite when the wave changed a path testmon cannot see. The tester then runs the wave e2e (`just test-e2e`, ADR-0120 amendment 2026-11-22) and reports. Result: one suite run per wave instead of one per commit.
- **Failures.** The tester blames each failing test on the `merge(<ID>)` commit that introduced it (by the files the test covers, or by reverting merges in a scratch worktree when that is unclear). The orchestrator dispatches an `implementer` with the failing node ids. The fix is merged, and the tester runs again. The next wave does not start on a red work branch.
- **Trade-off accepted.** A failure surfaces after the implementer has exited, so the fix costs a fresh agent. In return the per-commit suite runs go away, which were the main CPU cost. The gap ADR-0120 already noted (a clean merge runs no hooks) is closed: merged combinations are now tested per wave. PR CI stays the full gate.

### 6. The worker cap is enforced in code

A `pytest_xdist_auto_num_workers` hook in `tests/conftest.py` makes `-n auto` resolve to 2 workers when pytest runs inside a linked git worktree (`.git` is a file, not a directory). It covers `just` recipes and direct `pytest -n auto` calls alike. The main checkout and CI keep `auto`. An explicit `-n <n>` or `PYTEST_WORKERS` still wins. Briefs keep `PYTEST_WORKERS=2` as a second layer.

### 7. Run log

At the end of each run the scribe commits `docs/runs/<date>-<slug>.md`. It has one row per agent run (item, role, model, wall time from the completion notification, attempts, verdict, escalations), plus the wave test results and the peak load the orchestrator recorded. Changes to the model mix (§3) are judged against these logs.

### 8. The skill becomes a flow

`.claude/skills/orchestrator-mode/SKILL.md` keeps only the flow: Step 0 branch, plan and DoR, dispatch, review, merge, wave test, scribe, finish. It also keeps the machine-load and supervision rules that only the orchestrator applies. Role rules live in the agent definitions. `brief-common.md` shrinks to the item-brief template.

## Consequences

- The orchestrator's per-item context is one script output and one verdict instead of diffs.
- CPU use per wave drops from N hook suites to one tester run. A docs commit no longer runs the full suite in an orchestrated run.
- Bookkeeping hotspots get a single writer per wave, so most append-only conflicts disappear.
- More runs go to Haiku: every explorer, scribe and tester run, plus implementer items that pass the Haiku test. Whether Haiku implementer items pay off is measured in the run logs, not assumed.
- Implementers lose the per-commit test feedback. Mitigation: running their own test files, and the tester's blame step.
- Agent definitions are prompts. They drift if the repo rules change. CLAUDE.md stays the source of the rules, and the agent files link to it.

## Alternatives considered

- **Split work into many atomic agents.** Rejected: per-agent overhead, more hotspot conflicts and more merges for the same change. Atomic steps inside a brief give a small model the same simplicity.
- **Layer agents (`ui-dev`, `backend-dev`, `fullstack-dev`).** Rejected: vertical slices would need handoffs inside one feature.
- **A `devops` agent.** Rejected: ops work is gated on the operator (ADR-0099), so the agent would mostly be blocked.
- **Keep the pytest hook in item agents and add the wave tester on top.** Rejected: it keeps the N-suites CPU cost the change exists to remove.
- **Encode the wave loop as a `Workflow` script.** Deferred: it needs explicit opt-in per run, and worktree isolation for workflow agents has not been confirmed. Revisit once the run logs show the flow is stable.
- **More prose rules in the skill.** Rejected: the incidents happened with the rule already written down. Enforcement moves to scripts, frontmatter and the conftest hook.

## Amendment 2026-11-25: no idle turns

Incident (`ui/sourdough` run): the orchestrator ended its turn with one agent in flight. The agent finished about 07:46, but the orchestrator resumed only at 09:17, when the operator wrote ("why did you stop in the meantime? you were supposed to keep running until PR ready").

Rule, in the `orchestrator-mode` skill §5 and §6: in a run told to keep going, before ending any turn the orchestrator has (a) at least 2 agents in flight when load allows and unblocked work exists, and (b) a background heartbeat timer running (`sleep 1200; echo heartbeat`, Bash `run_in_background`, restarted on every heartbeat). A completion notification can fail to arrive; the heartbeat re-invokes the orchestrator to check worktrees, merge and dispatch. A turn whose only in-flight work is one agent waiting on its own background job is never ended. An operator question mid-run is answered and the run continues in the same turn. The single heartbeat is not a polling loop; "no polling" stays.

## Amendment 2026-11-25: hook-enforced rules (T-Q330 to T-Q332)

Amends §4 (acceptance criteria), §5 (locks, wave test), §6 (supervision) and the wave order, and ADR-0066 (orchestrator turn discipline). Recorded as an amendment, not a new ADR: the next free number on `main` is 0151, which `ui/sourdough` already uses for ADR-0151 and ADR-0152, and the index guard fails on gaps.

### Context

The first orchestrator v2 run (`ui/sourdough` redesign migration, 2026-11-24 18:58 to 2026-11-25 09:06 UTC) reached wave 6 in about 14 working hours. The operator asked why. The numbers below come from the session transcript and its 158 subagent transcripts (56 agent-hours in total). Command categories are matched on command text, so hours are approximate; the ranking is not.

| Cause | Measured | Rule that already existed |
|---|---|---|
| Waiting for the one heavy lock | 10.8 agent-h of `until mkdir` loops; heavy commands ran during 8.8 of the ~14 h, so the lock was nearly always busy | Skill §5 "Heavy locks": implementers skip the pytest hook, "so locks are mostly for the tester and the visual audit" |
| Blocking poll loops | 3.2 agent-h of `sleep` / `until grep` loops; 45 calls hit the 10-minute Bash cap | Skill §5 "No polling, no sleep loops"; tester "do not poll in a loop" |
| Implementer e2e runs | 259 single-file e2e runs, 5.8 h, under the lock; 30 implementer briefs named e2e files | `implementer.md`: no suites, the wave tester runs them |
| Reviewer suite and e2e reruns | 24 e2e runs (1.6 h) and 48 directory runs (1.6 h) over 30 reviewers | `reviewer.md`: single-file pytest only. But `brief-common.md` says of acceptance commands "the reviewer reruns them", and briefs listed e2e |
| Implementers far past the size | 12 implementers over 60 min (UR10b 287, UR09a 278, UR09b 157, UR07b 149 min); 5 `TaskStop` calls | `implementer.md`: past ~45 min report `PARTIAL`; skill §6: act at ~60 min |
| Orchestrator idle turns | 21 min after answering an operator question; about 90 min (06:47 to 08:17) with UR09a and UR10b finished and parked | None until the amendment 2026-11-25 "no idle turns" above, written after both stalls |
| Wave barrier | wave 5 tester 56 min (30 min of it lock wait) and a fix item; nothing of wave 6 started meanwhile | Skill §8: "the next wave starts only on GREEN" |
| Serial audit, then review | each frontend item waits for the audit before the review starts | Skill §7 order |
| Rework loops | UR00b: 8 implementer and 9 reviewer runs over 185 min around a CI reference job that hit its 45-min timeout; 4 items needed a second audit, 6 a second review | none |

This ADR already concluded that "the incidents happened with the rule already written down" and moved enforcement to scripts. This run shows the same for the rules this ADR left as prose. Claude Code hooks can enforce them: a `PreToolUse` hook sees each Bash command and, for a subagent call, the `agent_type`; a `Stop` hook can refuse the end of a turn once.

### Decision

#### 1. A per-role Bash guard

`.claude/settings.json` runs `scripts/ci/agent_guard.py pre-tool` before every Bash call. The guard acts only when `agent_type` is one of the six roles of §2. The main thread and every other agent pass untouched. It denies with a reason the agent sees, so the agent can change course.

| Role | Denied |
|---|---|
| all six roles | `-n auto` (or any `-n`/`--numprocesses` other than `0`/`1`/`2`); foreground waits (below) |
| `implementer` | the full suite (`just test`, `test-changed`, `test-fast`, `ci`, `mutate`, a bare `pytest`); directory runs; the whole e2e suite; more than 4 local e2e-file runs per agent (then: push the `wi/**` branch, `e2e.yml` runs on the push) |
| `reviewer`, `visual-auditor`, `scribe`, `explorer` | every suite, directory and e2e run; single non-e2e test files stay allowed |
| `tester` | nothing beyond the all-roles row |

Directory runs of `tests/architecture` (what `just guards` runs) and `tests/ui_map` count as single files. A command is split on `;`, `&&`, `||`, `|` and newlines; heredoc bodies are ignored, so writing a file that mentions `pytest` is not a test run.

#### 2. No foreground waits for role agents

A foreground `until`/`while` loop that sleeps, a `sleep` over 30 s and `gh run watch` are denied unless the call sets `run_in_background: true`. The agent is re-invoked when the background call exits, so a lock wait costs no tool slot and never meets the 10-minute cap.

#### 3. A runtime budget per role

The guard keeps per-agent state under the system temp dir (`agent-guard/<session>/<agent>.json`): active minutes and local e2e count. Active time adds the gap since the agent's previous Bash call, capped at 15 min, so an agent parked for hours and then resumed with fixes is not charged for the idle time. Budgets: `implementer` 60, `tester` 60, `visual-auditor` 45, `reviewer` 30, `scribe` 20, `explorer` 20 min. Past the budget the guard denies test runs, lock acquisition and the audit script with: commit what is green and report `PARTIAL` (or the verdict so far). `git`, reads and edits stay allowed, so the agent can always hand over.

Claude Code has no wall-clock limit per subagent. `maxTurns` counts turns, not time, and is not adopted.

#### 4. A stop check for the orchestrator

`.claude/settings.json` runs `scripts/ci/agent_guard.py stop` on `Stop`. It acts only in a session whose transcript shows the `orchestrator-mode` skill loaded (the skill's "Base directory for this skill" line); other sessions are untouched. The orchestrator's last message must end with one line `RUN-STATE: waiting <what> | question <for the operator> | blocked <why> | paused <operator asked> | done`. Without it the hook refuses the stop once and says why. `waiting` means agents or background jobs are in flight and the heartbeat timer runs (amendment 2026-11-25: no idle turns). The second stop in a row passes (`stop_hook_active`), so the hook cannot loop.

#### 5. Process changes the guard cannot enforce

- **Acceptance commands** in briefs name single test files only. E2e evidence is the `e2e.yml` run on the pushed `wi/**` sha, which the reviewer reads with `gh run list --branch`. Reviewers rerun single non-e2e files only (fixes the `brief-common.md` contradiction).
- **Locks.** Single-file pytest takes no lock. Locks serialize the wave tester, visual audits and an implementer's local e2e file run. Two slots (`/tmp/<plan>-heavy.lock`, `-heavy-2.lock`) by default while the 5-min load stays under 2x cores.
- **Audit and review in parallel.** For a frontend item the orchestrator dispatches the `visual-auditor` and the `reviewer` together. The reviewer judges the code; the orchestrator runs `just check-item` again on the final sha (audit record included) before merging.
- **The next wave does not wait for the tester.** While the tester runs, the next wave's items (disjoint files, no dependency on an unmerged item) are dispatched, built, audited and reviewed. Merges into `<MAIN>` wait for `GREEN`, because the tester uses the main checkout.
- **Parked agents.** A finished agent whose report is unread, or that waits for instructions, is not "in flight". The orchestrator acts on every report in the turn it arrives.
- **Item size.** One page, or at most two dialogs, per item. An item that took more than twice its estimate in the run log is split along the same seam next time.
- **Untried workflows.** A GitHub workflow an item depends on that has never finished is run once first, and its duration is checked against its `timeout-minutes`, before items are planned on it.
- **Audit expectations in the brief.** A frontend brief lists what the auditor will check (the five diagnostics, Step 3b, the failing-save error per form), so the implementer builds to it instead of finding out in a second audit.

#### 6. Fail open, tested

Any error inside the guard allows the call: a broken guard must never stop every agent. The decisions are pure functions with unit tests (`tests/unit/deploy/test_agent_guard.py`) that pin each role's allowed and denied commands. Command matching is a guardrail, not a security boundary: an agent determined to run a suite can spell it differently. The reviewer treats a suite run disguised past the guard as guard-gaming (§2).

#### 7. The no-idle-turns amendment on `main`

The amendment 2026-11-25 "no idle turns" above was written on `ui/sourdough`. This change carries the same text to `main`, so merging `main` into `ui/sourdough` meets identical lines.

### Consequences

- The run-log causes above that are commands (lock waits, poll loops, suites, e2e, runtime) are now refused when they happen, not found afterwards.
- Implementers hand e2e coverage to GitHub after four local runs. A slow `e2e.yml` run delays an item's evidence, not the machine.
- Agents may be denied mid-task and must adapt. The deny reason names the allowed path, so the cost is one turn.
- The guard adds about 30 ms per Bash call for role agents (one `python3` start).
- The stop check costs the orchestrator one extra turn when it forgets the line.

### Alternatives considered

- **`permissions.deny` rules in settings.** Rejected: they apply to every agent and the main thread, so they would block the tester too.
- **`hooks` in agent frontmatter.** Rejected for now: project agent frontmatter hooks run only after the workspace trust dialog, and remote or `-p` sessions may not run them. Settings-level hooks keyed on `agent_type` cover all sessions with one script.
- **`disallowedTools: Bash(...)`.** Rejected: a pattern there removes the whole Bash tool from the agent.
- **More prose rules only.** Rejected for the same reason as above.
- **Encode the run as a `Workflow` script.** Still deferred (above).

## Amendment 2026-11-26: lessons from the ui-sourdough run (remote session)

Source: the `ui/sourdough` run of 2026-11-24 to 2026-11-26 in a remote session (PR #54, draft). Facts are from that run; the log is [docs/runs/2026-11-24-ui-sourdough.md](../runs/2026-11-24-ui-sourdough.md). The rules are carried by [brief-common.md](../../.claude/skills/orchestrator-mode/brief-common.md) (pre-push checklist) and [SKILL.md](../../.claude/skills/orchestrator-mode/SKILL.md) (remote-session section).

1. **The first full-suite result is GitHub CI on the merged tip.** Implementers commit with `SKIP=pytest-fast` (§5) and some skipped other hooks too. CI found after merges: a stale `tailwind.css`; ruff-format and ruff import-order failures; djlint; a stale `tests/contract/routes.md` (regenerate with `uv run python -m tests.contract.routes_md`); e2e crawl inventory and classification drift for new routes (`tests/e2e/crawl_inventory.json`, `NOT_PAGES` in `test_crawl.py`); clock-dependent tests in the four frozen-clock CI jobs; tests that asserted raw field keys after 422 rendering changed. *Rule:* every implementer brief carries the pre-push checklist; the orchestrator reads CI on the tip before the next merge burst.
2. **Merge bursts cancel CI.** `ci.yml` runs on `pull_request` to `main` only and cancels an in-flight run when the PR head moves; `e2e.yml` runs on push to `wi/**` and on PRs, and always cancels in-flight runs of its ref. Two merged commits had cancelled CI runs (`0533c399`, `6c105cc8`). *Rule:* merge in a burst, then wait for the tip's CI; a cancelled run is no verdict on its commit.
3. **Agent guard quirks** (`scripts/ci/agent_guard.py`, observed in the run). Single pytest files only: `2>&1`, pipes (`| tail`), `&&` chains and `cd ... &&` before pytest were parsed as directory runs and denied. A foreground `sleep` is blocked; use a background command with a heartbeat. Local e2e was denied to implementers and reviewers in this run (implementers get four single-file runs under §1 of the 2026-11-25 amendment). CI is the e2e lab: `e2e.yml` runs on `wi/**` pushes; `visual.yml` does not (it runs on `pull_request`, `schedule` and `workflow_dispatch` only). *Rule:* reviewers cannot run tests. Their verdicts rest on code reading, `check-item` and the CI runs they read, so a reviewer brief names the CI run and the e2e job to read.
4. **One final report per subagent.** A subagent's `SubagentHandback` is its only final report; a later report in the same run is refused and lost. If an agent reports while it waits on its own background work, its first report may be interim: `SendMessage` it to ask for the final status as a plain message. `merge-item` prunes the item's worktree, after which that agent cannot be resumed; a new fix after the merge needs a new item.
5. **Heavy-lock hygiene.** An agent that gives up on a lock stops its own waiter tasks; otherwise the waiter takes the lock later. A second slot (`-heavy-2.lock`) is used only while the 5-minute load is under 2x cores (`nproc`). Reviewers and auditors read the lock state before they wait.
6. **Token limits of a remote session.** The OAuth token has no `workflow` scope: a push that touches `.github/workflows/*` is rejected, so the exact edit goes into a doc for the operator. It cannot delete remote branches: `merge-item`'s trailing 403 on branch deletion does not mean the merge failed; check `git status -sb` and `git log origin/<MAIN>`. `gh` was read-only plus `gh workflow run` (dispatch worked) and `gh run download`. `just` may be missing: `uv tool install rust-just`. Playwright's own browser download failed: use the preinstalled Chromium with a `--no-sandbox` plugin kept outside the repo.
7. **Review rules that paid off.** A security-focused review for any public route: the invite landing leaked its path token into the access log until review; path secrets are redacted in `uvicorn.access` (`src/budget_planner/logging.py`). Anonymous and credential responses carry `Cache-Control: no-store`, and a rate-limit test covers them. An audit covers failing-save visibility: a raw FastAPI 422 for a missing Form value showed no error until the PAR-B audit. A pixel or behaviour audit compares against the previous tip side by side. A test that is weakened or deleted names its replacement assertion in the review.
8. **Flaky required checks: keep an evidence trail.** Do not retry silently. Add diagnostics that print the posted body or the stored rows; count helper retries in the pytest summary (the e2e `fill_stable` retries). Prove or disprove a hypothesis with a deterministic experiment (the route-hold experiments QFIX10-14). Keep the root-cause status honest in the run log.
9. **Commit subjects use the item id exactly.** `<type>(<ITEM>): ...` takes the id as written (`PAR-A`, not `PARA`). Pushed history is not rewritten; record the deviation in the run log (`wip(UR10a)` and the `docs(PAR-A)` audit commit are recorded there).

## Amendment 2026-12-03 (ADR-0156)

Takes effect as T-DD10 and T-DD11 land. The scribe stops editing `tasks.md`, appending per-item CHANGELOG lines and writing `docs/runs/` logs: task state lives in GitHub issues (closed by the PR's `Closes #n`), per-wave status goes into the plan's parent issue Status section (overwritten), run narrative into the PR description, and the CHANGELOG gets one line per release. The orchestrator dispatches only issues labelled `status:ready`, and every transition leaves an evidence comment. The DoR in `brief-common.md` and the `just check-item` DoD gain acceptance-criteria and docs-impact checks. This ADR is frozen as the record of why; its current rules move to `reference/` (T-DD11).
