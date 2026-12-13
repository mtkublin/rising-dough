# Orchestration: role agents, DoD and wave testing

Current rules. The run lifecycle (ledger, watcher, DONE means pushed, tiered review, `pr-green`) is decided in the [ADR-0178](../adr/0178-orchestrator-run-lifecycle.md) (`orchestrator-run-lifecycle`, draft); it supersedes the parts of ADR-0150 named there. A mechanism marked (T-ORnn) is not merged yet: until it is, the text it replaces still applies. Why and history: [ADR-0150](../adr/0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) and [ADR-0066](../adr/0066-orchestrator-mode-skill.md) (both frozen). The flow lives in `.claude/skills/orchestrator-mode/SKILL.md`, role rules in `.claude/agents/`, the item brief template in `.claude/skills/orchestrator-mode/brief-common.md`.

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

- One item is one coherent change under about 1 h, one page or at most two dialogs; not finer (overhead and hotspot conflicts grow with the item count); an item over twice its estimate is split along the same seam next time (ADR-0150 §3, amendments 2026-11-25).
- Haiku test for an `implementer` item: at most 2 source files plus tests; no new public function, schema, SQL or migration; each step copies a named `file:line` pattern; acceptance criteria are commands. Escalation: Haiku fails once, retry on Sonnet; Sonnet fails twice, Opus (ADR-0150 §3).
- Definition of Ready: goal and task id; owned and forbidden files; pre-assigned ADR and migration numbers; numbered steps with a check each; acceptance criteria as commands (single test files only); base sha, heavy-lock name, model (ADR-0150 §4, amendment 2026-11-25 §5).
- Definition of Done is `just check-item <ID> <globs>` (`scripts/ci/check_item.py`): branch ahead of the work branch, changed files inside the owned list, hotspots untouched, commit subjects `type(<ID>...):` with the id exactly as written, allowlist totals not risen, added suppressions listed, template or CSS change has a `docs/audits/*.md` record, new top-level definitions listed (ADR-0150 §4, amendment 2026-11-26 item 9).
- Report block (every role): `STATUS`, `BRANCH`, `SHA`, `STEPS`, `CHECKS`, `SEARCHED/REUSED/NEW_HELPER`, `ALLOWLISTS`, `LEFT`, `QUESTIONS`. A subagent's `SubagentHandback` is its only final report (ADR-0150 §4, amendment 2026-11-26 item 4).
- The orchestrator stops for the operator only for: prod or `data/budget.sqlite`; push to `main`, marking a PR ready or merging it, unless the run's goal names it; GitHub settings, rulesets, secrets, drill dispatch outside the gate (prepare a reviewed command file); scope creep into later work. An item that failed on Opus is split or parked with a follow-up issue. During a no-stop goal run the skill's precedence rule applies (recorded recommended option plus follow-up issue closes every other gate; a harness denial takes the next allowed option, else the item is parked). Not stops: accepting a parity-passing handoff, dispatching `visual.yml` `update_baselines=true` on the work branch ([ADR-0179](../adr/0179-fewer-operator-stops-handoffs-baselines-releases.md)). Other questions go to a deferred list asked at the end. Counts reported to the operator come from a command (ADR-0150 §4).

## Testing in a run

- Item agents commit on `wi/*` branches, where the `pytest-fast` hook is a no-op and every other hook runs (T-OR03; until it merges: `SKIP=pytest-fast`). They run only the test files their steps name, serially (`-p no:xdist`); never `-n auto`, suites or directories; at most 4 local e2e-file runs under the heavy lock, then push the `wi/**` branch; item branches get no push-triggered CI (`pr.yml` is `pull_request`/`workflow_dispatch` only, [ADR-0177](../adr/0177-ci-shape-release-drill-and-single-pr-gate.md)), so the e2e evidence is the PR's `pr.yml` run (the orchestrator opens the PR or dispatches `pr.yml` on the branch); before that the reviewer judges workflow changes statically ([ADR-0178](../adr/0178-orchestrator-run-lifecycle.md) §3; ADR-0150 amendment 2026-11-25 §1).
- DONE means pushed: an implementer never waits on, polls or watches CI; the reviewer is dispatched after the `pr.yml` run of the pushed sha has concluded (T-OR04; ADR-0178 §2).
- Every implementer brief carries the pre-push checklist (`brief-common.md`): ruff check and format, `pre-commit run --all-files` (with `SKIP=pytest-fast` until T-OR03 merges), `just guards`, `lint-imports`, mypy, regenerated `tests/contract/routes.md` and `tests/e2e/crawl_inventory.json` when routes change, frozen-clock-safe tests (ADR-0150 amendment 2026-11-26 item 1).
- `pr-green` is the only definition of green: every required check of the PR head (the `pr-gate` job) complete and successful, e2e included; a cancelled or missing run is no verdict (T-OR10). The wave verdict is `pr-green` on the branch tip; there is no local wave tester and no `tester` per wave (T-OR19). Merge in a burst, then read the tip; the next wave's items may start meanwhile, merges wait for green.
- A draft PR opens at run start under the plan approval (D2); its description carries the run charter (T-OR20) and the run metrics (T-OR23).
- Heavy lock: one call, `uv run python scripts/ci/heavy.py run --plan orch-<plan> [--wait-min 20] -- <cmd>` (T-OR05): `/tmp/orch-<plan>-heavy.lock`, plus `-heavy-2.lock` while the 5-minute load is under 2x cores; one lock per run, never shared with another session. `flock` files, so the OS frees a dead holder's lock; waiting past the limit exits 75; `mkdir ...lock` loops are denied. Locks serialize visual audits and local e2e file runs only; single-file pytest takes none.

## Run state, review tiers, wrappers (ADR-0178 §1, §6 to §9)

- Run state lives in a ledger outside the repo, `just orch item` / `just orch status` (T-OR14); one run watcher replaces the 20-minute heartbeat (T-OR15: `just orch-watch --run <run> --branch <work branch>` via Bash `run_in_background`; polls CI every 120 s, prints `<sha8> <workflow> <status>/<conclusion>` on a change or `tick` every 30 min, then exits: restart it, a second start prints `already running`; it watches the work branch only, never item branches; look at `gh run list --branch <work branch> --limit 5` once before the first start, the first poll only baselines); a `SessionStart` `compact` hook re-injects run state and rules after compaction (T-OR16); the `RUN-STATE:` line carries counts (T-OR22).
- `check-item` prints `TIER 0` or `TIER 1`. Tier 0 (rc=0, no WARN, only docs or tests changed, none under `.claude/`, `.github/`, `scripts/`, `tests/architecture/`, conftest, fixtures or config files) merges on rc=0 (+ a green `pr.yml` run where the item has e2e impact) without a `reviewer` agent; Tier 1 keeps it (D1, T-OR18). Record it: `just orch item move <ID> review --tier <n>`.
- `drill-gate` (T-OR11) and `run-cancel` (T-OR12) wrap drill dispatch and run cancel and refuse unsafe calls (another drill-group run active; `terraform apply` in progress). The operator go per drill (ADR-0099) stays: it is the human-contract drill stop outside the release pipeline, not a general wait; only `mode=explore` is dispatchable, the upgrade drill runs inside `release.yml` ([ADR-0177](../adr/0177-ci-shape-release-drill-and-single-pr-gate.md)).
- A run has a charter and one risk class; CSP/security headers, terraform/drills/workflows, migrations and auth each get their own PR (D6, T-OR20). Before an infra task the planner writes the system model into the issue (T-OR21).
- Briefs are generated from the issue: `just orch-brief <issue> [--run R | --main B] [--base SHA] [--model M]` runs the DoR check and prints the run header (exit 1 and no header when the DoR fails); the agent reads goal, owned files and acceptance criteria with `gh issue view`. The skill core stays at most 6144 bytes (T-OR17); `autoCompactWindow` stays 400000 (D4).

## Hook enforcement (`scripts/ci/agent_guard.py`, `.claude/settings.json`)

- `pre-tool` acts only for the six roles: denies `-n` other than 0/1/2; foreground waits (`sleep` over 30 s, `until`/`while` sleep loops, `gh run watch`) unless `run_in_background: true`; `until`/`while` loops polling `pgrep`/`pkill`/`ps` (they match themselves), also in background; implementer suites, directory runs, whole-e2e runs and a fifth local e2e-file run; any suite, directory or e2e run for reviewer, visual-auditor, scribe, explorer. `tests/architecture` and `tests/ui_map` directories count as single files (ADR-0150 amendment 2026-11-25 §1, §2).
- Runtime budget per role (active minutes, idle gap max 15): implementer 60, tester 60, visual-auditor 45, reviewer 30, scribe 20, explorer 20. Past it: commit what is green, report `PARTIAL` (same amendment, §3).
- `stop` hook: end with a `RUN-STATE:` line (refused once). Until ledger phase `done`, refused: no `background_tasks`/`session_crons`, state `question`/`blocked`, operator-waiting text; a `prod` approval wait with a wake source passes. Runs are session-scoped (T-OA07): the guard uses `ORCH_RUN` or the run owned by the payload `session_id`; a session without a run is not mid-run. `PreCompact` runs `ledger.py precompact`.
- The guard fails open and is a guardrail, not a security boundary; a suite run disguised past it is guard-gaming for the reviewer (§6).
- Worktree git: a denied `cd <path> && git <args>` names the `git -C <path> <args>` command to use (T-OR06); every deny reason is copy-ready (T-OR07); a `SubagentStop` hook checks the report block once (T-OR08); main-thread rules (T-OR09).
- Also dispatchable: `ui-reviewer`, `handoff-builder`, `fork`.
- A role agent's single-pytest-file command is plain: no `2>&1`, pipes, `&&` or `cd ... &&` before pytest (ADR-0150 amendment 2026-11-26 item 3).

## Run discipline

- No idle turns: see Supervision below (T-OR15 watcher; ADR-0150 amendment 2026-11-25 "no idle turns", §5).
- Hotspots have one writer (see Planning items and waves). Two items needing a missing shared helper: carve it out as an earlier item; `check_item.py` lists new top-level definitions and flags canonical-looking names (ADR-0150 §4; ADR-0130 §7).
- A GitHub workflow an item depends on that has never finished is run once first and its duration checked against `timeout-minutes` (ADR-0150 amendment 2026-11-25 §5).
- Review rules: security review for any public route (path secrets redacted in `uvicorn.access`; anonymous and credential responses carry `Cache-Control: no-store`); audits cover the failing-save error per form; a weakened or deleted test names its replacement assertion; flaky required checks get diagnostics and a deterministic experiment, never silent retries (ADR-0150 amendment 2026-11-26 items 7, 8).
- Remote sessions: the token has no `workflow` scope (a push touching `.github/workflows/*` is rejected; put the edit in a doc for the operator); `merge-item`'s trailing 403 on branch deletion is not a merge failure (same amendment, item 6).
- Task state lives in GitHub issues (closed by the PR's `Closes #n`), wave status in the plan's parent-issue Status section, run narrative in the PR description, one CHANGELOG line per release; the scribe no longer edits `tasks.md`, per-item CHANGELOG lines or `docs/runs/`. The orchestrator dispatches only Todo issues, moves them with `just issue-move`, checks them with `just issue-check` and `check_item --issue`, and leaves an evidence comment on every transition (ADR-0150 amendment 2026-12-03, ADR-0156).

## Orchestrator procedure (detail for SKILL.md, T-OR17)

The skill holds the loop; the detail is here.

### Allowed and forbidden

- Allowed: short read-only planning (`Read`, `Grep`, `Glob`, `git log/diff --stat/show/status`; broad research goes to an `explorer`); creating or switching the work branch; `Agent`, `SendMessage`, `TaskStop`; `just merge-item`, `just check-item`; merging `<MAIN>` into an item branch and editing trivial conflict hunks; `uptime`, `memory_pressure`, `pgrep`; `TaskCreate`/`TaskUpdate`; removing merged worktrees and branches.
- Forbidden: `Edit`/`Write`/`NotebookEdit` on repo files outside a conflict hunk; writing files via Bash (`sed -i`, redirects, `just format`, `ruff --fix`); any commit except a merge commit; `git rebase`, `cherry-pick`, `reset --hard`, force-push on shared branches; post-merge quick fixes (dispatch an `implementer`); reading full diffs to review an item; running test suites; anything touching `data/budget.sqlite`. About to write code or review a diff: dispatch an agent.

### Start of a run

- Before it: `feature-prework` skill (`just prework`). Entry gate: refuse in plain text, naming the `/feature-prework` step, when the parent Feature's Status has no run charter or an open `operator` sub-issue the run would wait on; a small ad-hoc task with no parent Feature is exempt.
- Set the ledger goal and phase (`goal set`, `phase set items|release|done`); start `just orch-watch` and a 10-minute `CronCreate` heartbeat ("apply the precedence rule; never wait on the operator").
- `git status --short` clean (untracked lock files aside); others' changes: ask. On `main`: `git switch -c <slug>`; on a work branch: reuse it. Every item branches from `MAIN` and merges back. Before each merge check `MERGE_HEAD` and the branch tip (`just merge-item` refuses on either).
- Draft PR (D2, #200): opened after the first merge (see Testing in a run) with one `Closes #n` per item issue; ready and merge stay with the operator (or a goal that says so).
- Charter (D6, see Run state): declared before any dispatch with `just orch --run <name> charter set <class>...`, classes from `scripts/ci/risk_classes.toml` (`csp-headers`, `infra-drill-workflows`, `migrations`, `auth`); `check-item --run <name>` (or `ORCH_RUN`) FAILs a changed path in a class the charter lacks and WARNs without a charter. A mid-run ask becomes an issue; it joins only with the same theme, no new risk class and the last wave open. At most one handover per item. Otherwise open a new PR: on a new risk class, or 24 h after the last planned merge.

### Planning items and waves

- Read the request, the relevant `docs/requirements.md` parts, the plan's ready tasks (`gh issue list --label plan:<name>`, status Todo; `gh issue view N`), the CLAUDE.md Canonical modules table and the covering ADRs; wide reading goes to an `explorer` with numbered questions. Legacy plans (`docs/plans/<plan>/tasks.md`, not yet imported) keep tasks.md and scribe marks until import.
- Docs first by the threshold table (ADR-0156 §6): the ADR or requirement text the issue's docs-impact field names is the first item, or the first step of its item.
- An item is one Task issue (its ID is the T-id) with at least one commit of real content; bookkeeping is never an item (size: Items and contracts). It lists owned files, dependencies and an estimate in minutes. An infra item (owned files in `infra-drill-workflows`) needs the issue's System model field filled before dispatch; CI and drill forensics go to an `explorer`.
- No release item: tag, drill, apply and prod approval are the release pipeline; flags, settings and post-release checks are normal items, the CHANGELOG line is the scribe's ([ADR-0179](../adr/0179-fewer-operator-stops-handoffs-baselines-releases.md) §2).
- Disjoint files share a wave; a dependency goes to a later wave or a small earlier item; never two agents in one function. Shared-helper carve-out (ADR-0130 §7): a helper two items need, or a Canonical modules `target` row, is its own earlier item.
- ADR drafts are `NNNN-<slug>.md`, numbered at merge (`just adr-number`, once before the PR is marked ready); migration numbers are pre-assigned, one per item.
- Hotspots, one owner per wave: the plan parent issue's Status section, `CHANGELOG.md`, `docs/adr/README.md` (scribe); each `tests/architecture/allowlists/*.toml` and `canonical_modules.toml` (burn-downs of one file go in different waves or one item: the ratchet fails on stale entries); `migrations/`, `pyproject.toml`, `uv.lock`, `justfile`, `.pre-commit-config.yaml`; `layouts/base.html`, shared fragments, `static/rd/css/main.css`; `tests/conftest.py`.
- Dispatch only Todo issues: `just issue-check N`, then `just issue-move N in-progress --evidence "<branch>"`; that move refuses an `operator` issue and an `ideation` Feature (break it into tasks, switch to `planned`). Never dispatch past a refusal.
- Model: see Items and contracts above. Opus only on escalation or operator request. An item that needs a risk class the charter lacks is not dispatched.
- Show the wave table (item, role, model, owned files, wave, numbers); in auto mode show it and go on.

### Dispatch and load

- Before each dispatch: `uptime` vs `sysctl -n hw.ncpu`, `memory_pressure`. About 4-5 agents in total; above about 2x cores hold back or stop the least critical one; other sessions share the machine. Queue the rest.
- One message, several `Agent` calls; `subagent_type` is the role. Implementers and scribes: `isolation: "worktree"` (it starts from `main`; the role resets to the brief's base sha). Reviewer, tester, visual-auditor: no isolation, the brief names the path. Pass `model` only to override the role default. Background; wait for completion notifications, no polling loops except the run watcher. Agents inherit auto mode.
- The brief is `just orch-brief` output plus numbered steps with a check each (`brief-common.md`). The guard denies out-of-scope test runs per role; its reason names the allowed path; never brief around it.
- Heavy work goes to GitHub where a workflow exists, never watched by hand. E2e: `pr.yml` (job `pr-gate`; `pull_request` and `workflow_dispatch` with the branch as `--ref`, no push trigger on `wi/**`); the implementer pushes its branch, the orchestrator opens the PR or dispatches `pr.yml`, the reviewer reads that run for the item's sha. Delete pushed `wi/**` branches after the merge. Visual baselines only from `visual.yml` (download the artifact; an agent commits it). Mutation: weekly `mutation.yml`.

### Supervision

- Check in on each completion notification and at natural pauses: `git -C <wt> log --oneline <MAIN>..HEAD`, `git -C <wt> status --short`, `pgrep -fl pytest`. Stuck: no commits, file changes or live processes for a long stretch, or a hook waiting on a dead lock holder.
- Parked is not in flight: act on every report in the turn it arrives (merge, return the findings, or dispatch the next step).
- Runtime: about 30 min `SendMessage` for status; about 60 min without commit progress: split the rest into a new item, or `TaskStop` and hand the worktree (including uncommitted work) to a fresh `implementer` with the handover addition of `brief-common.md`. Never `git worktree remove`, `checkout .`, `stash` or `reset` a stopped agent's worktree. A second stall on one item escalates the model; record every overrun and stop in the PR description.
- A `SessionStart` hook (`orch session-start`) re-injects the ledger on `compact`/`resume`; keep it current with `just orch`.
- `RUN-STATE`: end every turn with `RUN-STATE: <word> <counts> <free text>`, the counts exactly as `just orch status --line --run <run>` prints them, e.g. `RUN-STATE: waiting merged=3 in-flight=2 queued=5 blocked=0 questions=1 <agents and jobs>`. Words: `waiting`, `blocked <why>` (only a harness denial with no alternative), `paused`, `done`; `question <for the operator>` only at the finish. Never end a turn whose only in-flight work is one agent waiting on its own background job; an operator question is answered in the same turn.
- No-interruption: the skill's precedence rule applies. `agent_guard` refuses `AskUserQuestion` (`pre-tool`) and RUN-STATE `question` (`stop`) mid-run (T-GS40).
- One `TaskCreate` per item at dispatch, `TaskUpdate` on each stage move. Optional: a user-settings `statusLine` running `just orch status --line --run <run>`.

### Review and merge

- Read the agent's report block; `PARTIAL`/`BLOCKED`: `SendMessage` the same agent, or split.
- Run `check-item` first; dispatch a `reviewer` (tier 1) once the item's e2e run concluded (the watcher reports it; the reviewer never waits for CI); items without e2e impact go straight to review. The reviewer gets the item's owned globs, steps and acceptance and runs `just check-item <ID> <owned globs> --issue N` (branch ahead, owned files, hotspots, commit subjects, allowlist totals, audit record, AC ticked, `Closes #n`, docs impact; WARN lists suppressions and new definitions), plus reuse, guard-gaming, brief compliance and the `pr.yml` run on the sha. Inside an item worktree the work branch is derived from `wi/<work>/<ID>` (or `--work`). Direct call: `uv run python scripts/ci/check_item.py --item <ID> --owned ... --hotspots <globs> --allow-framework-rows` (`--hotspots` lists scribe files the item may touch; `--allow-framework-rows` makes growth of permanent `[[framework]]` allowlist rows a WARN). The docs-threshold FAIL is lifted by a `Docs impact justification: <text>` line in the issue body or a comment.
- Template/CSS/HTMX item: dispatch a `visual-auditor` into the item worktree in the same message as the reviewer. `FINDINGS` or `RETURN`: all findings go to the implementer in one `SendMessage` (or a handover implementer), then audit and review again (same reviewer via `SendMessage`). Once the audit record is committed, dispatch the `ui-reviewer` into the same worktree with routes, states, design reference and record path (ADR-0175 §5); `RETURN` goes to the implementer, `ESCALATE` into the operator question batch, and the answer goes into the PR before a re-review.
- Only `MERGE` (and `CLEAN` plus a UI `PASS` for a frontend item) merges. Rerun `just check-item <ID> <owned globs> --issue N` on the final sha first.
- Merge in the main checkout (start each command with a `cd` there): `just merge-item <ID> "<summary>"`. It refuses on `main`, a dirty tree or an unfinished merge; merges `--no-ff`; runs guards, `lint-imports`, ruff, mypy; pushes and prunes only when all pass. A failure leaves the merge commit unpushed: dispatch an `implementer`. Prune only on git's own exit code.
- Conflict: `just merge-item` aborts. Merge `<MAIN>` into the item branch (never rebase): `git -C <wt> merge --no-edit <MAIN>`. Trivial hunks (append-only docs, import lists, adjacent independent hunks): resolve, `git add`, plain `git -C <wt> commit --no-edit`. Semantic: `SendMessage` the owner, or a handover `implementer` with the conflict context; then merge again. The docs word budget no longer conflicts: an item adds its own signed line at the end of `tests/architecture/data/docs_budget.toml` (`T-XXNN = { words = N, reason = "..." }`, `merge=union` in `.gitattributes`) and never edits `searchable_docs_baseline`; release bookkeeping (deleting dated audit records, a negative line or a lower measured count) folds the entries into the baseline and clears them. After a merge the guard prints the measured count: if it is over, fix the entry whose delta changed. After merging a branch that still has the old format, delete any `searchable_docs_words` line the union merge appends and add a measured growth line, counting the words into your own `T-XXNN` entry.
- Issue moves: PR opened with `Closes #n`: `just issue-move N in-review --evidence "<PR url>"`; the merge closes the issue (evidence: the check-item verdict). Blocked: `just issue-move N blocked --reason "<blocker>"`.
- Prune extras: local `worktree-agent-*` branches with no commits beyond `<MAIN>`, pushed `wi/**` branches on origin, finished agents' leftover shells; `git worktree list` and `git branch` show only in-flight items.

### Wave verdict and bookkeeping

- Merge in bursts, then `just pr-green <tip sha>` on the work-branch tip (a cancelled run is no verdict). Dispatch a `tester` only when the operator asks.
- CI red: an `implementer` per blamed item with the failing node ids; merge the fix as usual. Do not wait for CI to start the next wave (disjoint files, no dependency on an unmerged item); merge the next wave's items once the wave is green (they merge `<MAIN>` first if it moved).
- One `scribe` per wave: values for the plan parent issue's Status section (overwritten each wave: where we are, open items, blockers, next step) and ADR index rows; a CHANGELOG line only at a release. Review its branch with `just check-item <ID> <the literal hotspot paths>`.

### Finish

- The PR is reported green only from `just pr-green <head sha>` output; a drill only via `just drill-gate <pr> [--waivers <toml>]` (explore only, ADR-0177; `--waivers` passes pr-green waivers through; operator go per ADR-0099; `--yes` only with that go). A green, done or GitHub-capability claim cites the command output it rests on.
- Done: all items merged, `pr-green` on the tip, no stray worktrees or branches. Before the PR is marked ready: `just adr-number`.
- The run log is the parent issue's Status section plus the PR description (one row per agent run: item, role, model, attempt, wall time, verdict; wave tests, peak load, stops, escalations); the scribe invents no values. Run metrics: `uv run python scripts/orch/metrics.py <session id> --run <run>` (writes nothing); paste its table into the PR description.
- Report: items (id, merge sha, role, model), wave results, audit summaries, escalations, stopped agents, deferred or blocked items, follow-ups, then the deferred questions.
- Agents commit with plain commands (the worktree guard refuses a chained `git commit`).

### Remote-session and CI lessons (ADR-0150 amendment 2026-11-26)

- Merge in bursts, then read CI on the tip before the next merge. One final report per subagent: a later report is lost, so `SendMessage` an agent that reports while waiting on background work. `merge-item` prunes the worktree: a fix after the merge is a new item. Without `just`: `uv tool install rust-just`.
- Operator list: workflow edits, branch pruning, GitHub settings and prod steps go into one list in the parent issue Status, not into agent work. Reviewer briefs name the CI run and e2e job to read; reviewers cannot run tests here.
