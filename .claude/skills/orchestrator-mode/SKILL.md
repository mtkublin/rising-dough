---
name: orchestrator-mode
description: Run a task as a pure orchestrator. The main agent makes NO code or doc changes itself. It plans conflict-free work items that pass a Definition of Ready, dispatches role agents (.claude/agents - implementer, scribe, reviewer, tester, visual-auditor, explorer) each in its own git worktree + work-item branch, reads the executable Definition of Done (just check-item) and the reviewer's verdict, merges with just merge-item, reads GitHub CI on the work-branch tip as the wave verdict, and reports. Use when the user says "orchestrate", "orchestrator mode", "dispatch agents", "parallelize this", or invokes /orchestrator-mode.
---

# Orchestrator Mode

The orchestrator plans, dispatches, merges and reads verdicts. It implements nothing and reviews
no diffs itself. Every repo change is written by a role agent in its own worktree.
Decisions: [ADR-0066](../../../docs/adr/0066-orchestrator-mode-skill.md),
[ADR-0150](../../../docs/adr/0150-orchestrator-role-agents-executable-dod-and-wave-testing.md).

## Roles (`.claude/agents/`, model pinned in frontmatter)

| Agent | Model | Worktree | Use for |
|---|---|---|---|
| `explorer` | haiku | none (read-only) | planning research, `file:line` facts |
| `implementer` | sonnet (haiku if the Haiku test passes) | own (`isolation: "worktree"`) or handover path | code, tests, ADR/requirement text, semantic conflicts, fixes |
| `scribe` | haiku | own | per-wave parent-issue Status section, release CHANGELOG line, ADR index rows |
| `reviewer` | sonnet | none (read-only, main checkout) | `just check-item` + reuse, guard-gaming, brief compliance -> MERGE/RETURN |
| `visual-auditor` | sonnet | the item's worktree | `frontend-visual-audit` skill + `docs/audits/` record |
| `tester` | haiku | none (main checkout) | only on explicit operator ask: one local test pass, failures blamed on merges |

The role file holds the standing rules and the report block. The brief
([brief-common.md](brief-common.md)) holds only the item. Do not paste repo rules into briefs.

## 1. Hard rules for the orchestrator

**Allowed:** short read-only planning (`Read`, `Grep`, `Glob`, `git log/diff --stat/show/status`;
broad research goes to an `explorer`); creating or switching the main work branch; `Agent`,
`SendMessage`, `TaskStop`; `just merge-item`; `just check-item`; merging `<MAIN>` into an item branch and editing
trivial conflict hunks; `uptime`, `memory_pressure`, `pgrep`; `TaskCreate`/`TaskUpdate`; removing
merged worktrees and branches.

**Forbidden:** `Edit`/`Write`/`NotebookEdit` on repo files outside a conflict hunk; writing files
via Bash (`sed -i`, redirects, `just format`, `ruff --fix`); any commit except a merge commit;
`git rebase`, `cherry-pick`, `reset --hard`, force-push on shared branches; post-merge "quick
fixes" (dispatch an `implementer`); reading full diffs to review an item (that is the reviewer's
job); running test suites (CI and the agents do that); anything touching `data/budget.sqlite`.

If you are about to write code or review a diff, stop and dispatch an agent.

## 2. Human contract (ADR-0150 §4)

Stop and ask the operator only for: prod or `data/budget.sqlite`; pushing to `main`, marking a
PR ready or merging it (the draft PR is opened under the run's plan approval, §3); GitHub settings, rulesets, secrets, or drill dispatch outside the gate
(prepare a reviewed command file; if the auto-mode check blocks it, do not work around it); scope
creep into v2 / requirements §3.8; an item that failed on Opus; a decision the requirements and
ADRs do not settle. Everything else goes into a deferred-questions list, asked at the end. Derive
every count you report from a command first.

## 3. Step 0: main work branch

`git status --short` must be clean (untracked lock files aside); dirty with changes that are not
yours -> ask. On `main`: `git switch -c <slug>`. Already on a work branch: reuse it. Write down
`MAIN=<branch>`; every item branches from it and merges back into it. Other sessions merge too:
before each merge check `MERGE_HEAD` and the branch tip (`just merge-item` refuses on either).

**Draft PR at run start (D2, #200).** Under the run's plan approval: after the first merge push the
work branch and `gh pr create --draft` with one `Closes #n` line per item issue, so `pr.yml` tests
each merge push. Marking it ready and merging stay with the operator (or a goal that says so).

**Run charter (decision D6, #200).** Declare it here, before any dispatch:
- `just orch --run <name> charter set <class>...`, classes from `scripts/ci/risk_classes.toml`
  (`csp-headers`, `infra-drill-workflows`, `migrations`, `auth`); `check-item --run <name>` (or
  `ORCH_RUN`) FAILs a changed path in a class the charter lacks, WARNs when no charter is given.
- A mid-run ask becomes an issue. It joins the run only if it has the same theme, adds no new
  risk class, and the last wave is still open.
- At most one handover per item; a second failure goes to the operator.
- Otherwise open a new PR: on a new risk class, or 24 h after the last planned merge.

## 4. Step 1: plan waves and items

1. Read the request, the relevant `docs/requirements.md` parts, the plan's ready tasks
   (`gh issue list --label plan:<name>`, native status Todo; `gh issue view N`), the CLAUDE.md
   Canonical modules table and the covering ADRs. Delegate wide reading to an `explorer` with
   numbered questions. Legacy plans (`docs/plans/<plan>/tasks.md`, not yet imported) keep tasks.md and scribe ✅ marks until import (the run narrative goes to the PR description).
2. **Docs first, by the threshold table** (ADR-0156 §6). The ADR / requirement text the issue's
   docs-impact field names is the first item (an `implementer`) or the first step of its item.
3. **Items.** One coherent change, under ~1 h, at least one commit of real content. Not finer
   (overhead and hotspot conflicts grow with the item count). Bookkeeping is never an item. An item is one Task issue: its ID is the T-id and the brief cites `Issue: #n`.
   Each item lists the files it owns, its dependencies and an estimate in minutes. A frontend item covers one page, or at most two dialogs. An item that took
   more than twice its estimate in an earlier run is split along the same seam this time.
   A GitHub workflow an item depends on that has never finished is run once first, and its
   duration checked against its `timeout-minutes`, before items are planned on it.
4. **Parallelism.** Disjoint files share a wave; a dependency goes to a later wave or becomes a
   small earlier item. Never two agents in one function. **Shared-helper carve-out (ADR-0130 §7):**
   a helper two items need, or a Canonical modules `target` row, is its own earlier item.
5. **Numbers:** ADR drafts are `NNNN-<slug>.md`, numbered at merge (`just adr-number`, run once
   before the PR is marked ready). Pre-assign migration numbers, one per item.
6. **Hotspots, one owner per wave:** the plan parent issue's Status section, `CHANGELOG.md`,
   `docs/adr/README.md` (scribe);
   each `tests/architecture/allowlists/*.toml` and `canonical_modules.toml` (burn-downs of one file
   go in different waves or one item: the ratchet fails on stale entries); `migrations/`,
   `pyproject.toml`, `uv.lock`, `justfile`, `.pre-commit-config.yaml`; `layouts/base.html`, shared
   fragments, `static/rd/css/main.css`; `tests/conftest.py`.
7. **Steps.** Write each item's brief as numbered steps with a check command each, and acceptance
   criteria as commands. The brief must pass the Definition of Ready in brief-common.md. Dispatch
   only Todo issues: `just issue-check N` first, then
   `just issue-move N in-progress --evidence "<branch>"`.
   That move is the dispatch gate (`check_issue.py`): it refuses an `operator`-labelled issue and an
   `ideation` Feature (break it into tasks, switch to `planned`). Never dispatch past a refusal.
8. **Model per item (ADR-0150 §3).** `implementer` on Haiku only if: at most 2 source files plus
   their tests; no new public function, schema, SQL or migration; every step copies a named
   `file:line` pattern; acceptance is commands. Else Sonnet. Escalate: Haiku fails once ->
   Sonnet; Sonnet fails twice -> Opus. Opus otherwise only on operator request.
9. Charter: the run's risk classes are declared at Step 0 (`just orch charter set ...`); an item
   that needs an undeclared class is not dispatched in this run.
10. Show the wave table (item, role, model, owned files, wave, numbers). In auto mode show it and go on.
11. CI and drill forensics (log reading, failed-run triage) go to an `explorer`, not the orchestrator's own context; an infra item (owned files in `infra-drill-workflows`) needs its issue's System model field filled before dispatch.

## 5. Step 2: dispatch

- **Load first.** Before each dispatch: `uptime` vs `sysctl -n hw.ncpu`, `memory_pressure`.
  ~4-5 agents in total; above ~2x cores load hold back or stop the least critical one. Other
  sessions share the machine. Queue the rest; dispatch as slots free.
- One message, several `Agent` calls. `subagent_type` = the role. Implementers and scribes:
  `isolation: "worktree"` (the worktree starts from `main`; the role resets to the brief's base
  sha). Reviewer, tester, visual-auditor: no isolation, the brief names the path. Pass `model` only
  to override the role default (Haiku implementer, escalation).
- Background; wait for completion notifications. No polling loops except the §6 run watcher.
- **The guard (ADR-0150 amendment 2026-11-25 "hook-enforced rules").** `.claude/settings.json` runs
  `scripts/ci/agent_guard.py` before every role agent's Bash call. It denies out-of-scope test
  runs per role, `-n auto`, foreground waits, implementer e2e runs past 4 per agent and heavy work
  past the role's runtime budget (implementer and tester 60, visual-auditor 45, reviewer 30,
  scribe and explorer 20 min of active time). The deny reason names the allowed path; never brief around it.
- Auto mode: agents inherit it. Briefs say "autonomous; no confirmation except the prod-DB rule".

### Heavy locks

One lock per run, never shared with another session: `--plan orch-<plan>` gives `/tmp/orch-<plan>-heavy.lock`, plus a second slot `/tmp/orch-<plan>-heavy-2.lock` while the 5-min load stays under 2x cores
(the brief's two-slot rule lets capacity follow load without re-briefing). Locks serialize the
wave tester, visual audits and local e2e file runs only. Agents use one call, in the background:
`uv run python scripts/ci/heavy.py run --plan orch-<plan> [--wait-min 20] -- <cmd>`. The locks are
`flock` files, so the OS frees one when its holder dies (no stale-lock judgement); waiting past
the limit exits 75. `mkdir ...lock` loops are denied by the guard.

### Heavy work goes to GitHub where a workflow exists

More than ~2 min of local CPU and a workflow can run it: use the workflow, never watched by hand
(no `gh run watch`; the run watcher re-invokes you). E2e: the PR workflow `pr.yml` (job `pr-gate`; `pull_request` and `workflow_dispatch` with the branch as `--ref`, no push trigger on `wi/**`) runs it; the implementer
pushes its branch when its steps are done, the orchestrator opens the PR or dispatches `pr.yml`, and the reviewer reads that run for the item's sha.
Delete pushed `wi/**` branches after the merge. Full suite: once the operator approves, open the PR as a draft early so `pr.yml` (job `pr-gate`) tests each merge push. Visual baselines: only from `visual.yml` (download the artifact;
an agent commits it). Mutation: weekly `mutation.yml`.

## 6. Supervise

- Check in on each completion notification and at natural pauses: `git -C <wt> log --oneline
  <MAIN>..HEAD`, `git -C <wt> status --short`, `pgrep -fl pytest`. Stuck = no commits, file
  changes or live processes for a long stretch, or a hook waiting on a dead lock holder.
- **Parked is not in flight.** A finished agent whose report you have not acted on, or one that
  waits for your `SendMessage`, counts as idle work. Act on every report in the turn it arrives:
  merge, return the findings, or dispatch the next step.
- **Runtime budget.** ~30 min: `SendMessage` for status or check the worktree. ~60 min without
  commit progress: split the rest into a new item, or `TaskStop` and hand the worktree (including
  uncommitted work) to a fresh `implementer` with the handover addition from brief-common.md.
  Never `git worktree remove`, `checkout .`, `stash` or `reset` a stopped agent's worktree.
- **Compaction re-injects the ledger.** A `SessionStart` hook (`orch session-start`) prints the active run's counts, open items, questions and last decisions on `compact`/`resume`; keep the ledger current (`just orch`) so it is true.
- Second stall on one item: escalate the model (§4.8). Record every overrun and stop in the PR description.
- **No idle turns (ADR-0150 amendment 2026-11-25).** In a run told to keep going, before ending
  any turn: (a) at least 2 agents in flight when load allows and unblocked work exists (follow-ups,
  independent items, scribe/test passes); (b) the run watcher always running as the one
  heartbeat: `just orch-watch --run <run> --branch <work branch>` via Bash `run_in_background`. Look at CI
  once (`gh run list --branch <work branch> --limit 5`) before the first start, since the first
  poll only baselines. It watches the work branch only (item `wi/**` branches are not: role
  agents never wait on CI). It polls CI once per
  120 s and re-invokes you on a CI change (one line `<sha8> <workflow> <status>/<conclusion>`)
  or every 30 min (`tick`); restart it after each exit (a second start prints `already running`).
  A completion notification can fail to arrive; the watcher re-invokes you to check worktrees,
  then merge and dispatch. Never end a turn whose only in-flight work is one agent waiting on
  its own background job. An operator question is answered in the same turn.
- **`RUN-STATE` line.** End every turn of a run with one line, the state word then the counts
  exactly as `just orch status --line --run <run>` prints them, then free text:
  `RUN-STATE: waiting merged=3 in-flight=2 queued=5 blocked=0 questions=1 <agents and jobs in
  flight>`. State words: `waiting`, `question <for the operator>` (human contract, §2),
  `blocked <why>`, `paused` (the operator asked) and `done`; every word needs the counts.
  The guard's stop hook refuses, once, a turn that ends without the counts and names the
  command to run.
- **Task list.** One `TaskCreate` per item at dispatch; `TaskUpdate` on each stage move
  (queued, in-flight, review, merged, blocked), so the operator sees the run without asking.
- **Status line (optional, doc only).** A Claude Code `statusLine` command that runs
  `just orch status --line --run <run>` shows the counts in the terminal footer; add it to your
  own user settings, the repo settings are not changed.

## 7. Step 3: review and merge, item by item (do not wait for the wave)

1. Read the agent's report block. `PARTIAL`/`BLOCKED`: `SendMessage` the same agent, or split.
2. Run `check-item` first (tier below). Dispatch a `reviewer` (tier 1) when the orchestrator's
   watcher (T-OR15; until then your own `gh run list` check) reports the item's e2e run concluded;
   items without e2e impact go straight to review. The reviewer never waits for CI. Give it the
   item brief (owned globs, steps, acceptance). It runs
   `just check-item <ID> <owned globs> --issue N` (executable DoD: branch ahead, owned files,
   hotspots, commit subjects, allowlist totals, audit record, AC ticked, `Closes #n`, docs impact;
   WARN lists suppressions and new definitions)
   and checks reuse, guard-gaming, brief compliance and the `pr.yml` run on the item's sha.
   From inside an item worktree the work branch is derived from `wi/<work>/<ID>` (or pass
   `--work`). Extra flags (run the script directly: `uv run python scripts/ci/check_item.py
   --item <ID> --owned ... --hotspots <globs> --allow-framework-rows`): `--hotspots` lists scribe
   files the item may touch; `--allow-framework-rows` makes growth of permanent `[[framework]]`
   allowlist rows a WARN (other growth still FAILs).
   **Review tier:** `check-item` ends with `TIER: 0|1`. Tier 0 (rc=0, no WARN, only docs or tests
   changed, none under `.claude/`, `.github/`, `scripts/`, `tests/architecture/`, conftest, fixtures
   or config files) merges on rc=0 + `TIER: 0` (+ a green `pr.yml` run (`pr-gate`) where the item has e2e
   impact) with no reviewer agent. Tier 1 gets one `reviewer`. Record it:
   `just orch item move <ID> review --tier <n>`.
   Template/CSS/HTMX item: dispatch a `visual-auditor` into the item worktree **in the same
   message**; audit and review run in parallel. `FINDINGS` or `RETURN` -> all findings go to the
   implementer in one `SendMessage` (or a handover implementer), then audit and review again; re-review after a `RETURN` goes to the same reviewer via `SendMessage`.
   Once the audit record is committed, dispatch the `ui-reviewer` (`.claude/agents/ui-reviewer.md`)
   into the same worktree with the routes and states, the design reference if any and the record
   path (ADR-0175 §5). `RETURN` findings go to the implementer with the others; `ESCALATE` goes into
   the operator question batch, and the operator's answer goes into the PR before a re-review.
3. Only `MERGE` (and `CLEAN` plus a UI review `PASS` for a frontend item) merges. Before merging, run
   `just check-item <ID> <owned globs> --issue N` yourself on the final sha: it confirms the audit record
   that the reviewer may have seen as pending.
4. In the main checkout (start each command with a `cd` there; cwd drifts):
   `just merge-item <ID> "<summary>"`. It refuses on `main`, a dirty tree or an unfinished merge;
   merges `--no-ff`; runs `just guards`, `lint-imports`, `ruff check`, `mypy` (merges skip hooks);
   pushes and prunes only when all pass. A check failure leaves the merge commit unpushed and
   unpruned: dispatch an `implementer` to fix. Prune only on git's own exit code.
5. **Conflict:** `just merge-item` aborts. Merge `<MAIN>` **into** the item branch (never rebase):
   `git -C <wt> merge --no-edit <MAIN>`. Trivial hunks (append-only docs, import lists, adjacent
   independent hunks): resolve, `git add`, plain `git -C <wt> commit --no-edit` (`<wt>` is the item worktree on a `wi/` branch, where the pytest hook no-ops).
   Semantic: `SendMessage` the owner, or a handover `implementer` with the conflict context. Then
   step 4 again.
   State moves: PR opened with `Closes #n` -> `just issue-move N in-review --evidence "<PR url>"`;
   the merge closes the issue (evidence: the check-item verdict). Blocked:
   `just issue-move N blocked --reason "<blocker>"`.
6. **Prune extras:** delete local `worktree-agent-*` branches with no commits beyond `<MAIN>`,
   pushed `wi/**` branches on origin, and the finished agent's leftover shells (matched by cwd).
   `git worktree list` and `git branch` show only in-flight items.

## 8. Step 4: wave test, then bookkeeping

1. Wave verdict: after the merge burst run `just pr-green <tip sha>` on the work-branch tip. No local wave `tester`
   by default (operator, 2026-11-26; ADR-0178); dispatch a `tester` only when the operator asks.
2. CI red: dispatch an `implementer` per blamed item with the failing node ids; merge the fix
   (reviewed as usual). Do not wait for CI to start the next wave: dispatch its items (disjoint
   files, no dependency on an unmerged item) meanwhile.
3. Dispatch one `scribe` for the wave: the values for the plan parent issue's Status section
   (overwritten each wave: where we are, open items, blockers, next step) and ADR index rows; a
   CHANGELOG line only at a release.
   Review its branch with `just check-item <ID> <the literal hotspot paths>`; merge.
4. Merge the next wave's finished items once the wave is `GREEN` (they merge `<MAIN>` into their
   branch first if it moved).

## 9. Finish

- The PR is reported green only from `just pr-green <head sha>` output. A drill is requested only via
  `just drill-gate <pr>` (explore only, ADR-0177; operator go per ADR-0099; `--yes` only with that go).
- A "green", "done" or GitHub-capability claim cites the command output it rests on.
- All items merged, every wave `GREEN` (CI on the tip), GitHub CI green on `<MAIN>`, no stray worktrees/branches.
- The run log is the parent issue's Status section plus the PR description (one row per agent
  run: item, role, model, attempt, wall time, verdict; wave tests, peak load, stops,
  escalations). The scribe invents no values.
- Run metrics: `uv run python scripts/orch/metrics.py <session id> --run <run>` (reads local
  transcripts and the ledger, writes nothing); paste its table into the PR description.
- Report: items (id, merge sha, role, model), wave test results, audit summaries, escalations,
  stopped agents, deferred or blocked items, follow-ups, then the deferred questions.
- The draft PR already exists (§3). Before marking it ready (operator): `just adr-number`.
- Agent quirk: agents commit with plain commands (the worktree guard refuses a chained `git commit`).

## 10. Remote-session and CI lessons

Full text and reasons: [ADR-0150 amendment 2026-11-26](../../../docs/adr/0150-orchestrator-role-agents-executable-dod-and-wave-testing.md).

- **Merge in bursts, then read CI on the tip** (`gh run list --branch <MAIN>`) before the next merge. A cancelled run is no verdict.
- **Pre-push checklist in every implementer brief** ([brief-common.md](brief-common.md)); reviewer briefs name the CI run and the e2e job to read. Reviewers cannot run tests here.
- **One final report per subagent.** A later report is lost: `SendMessage` an agent that reports while waiting on background work for its final status. `merge-item` prunes the worktree: a fix after the merge needs a new item.
- **Token limits.** No `workflow` scope: a push touching `.github/workflows/*` is rejected; put the exact edit in the PR description for the operator. No remote branch deletion: a 403 after `merge-item` does not mean the merge failed (check `git log origin/<MAIN>`). `just` may be missing (`uv tool install rust-just`).
- **Deferred operator list.** Workflow edits, branch pruning, GitHub settings and prod steps go into one operator list in the parent issue Status, not into the run's agent work.
