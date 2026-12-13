---
name: feature-prework
description: Prepare a feature milestone so the next session's orchestrator runs unattended until every issue is closed and the release is live on prod. Sweeps the milestone's issues for anything that would stop a run (DoR misses, stale paths, operator steps, missing tools, undrawn design states, unapproved merges or releases), front-loads the operator-attended work (designer rounds, decisions, pre-approvals) and writes the run charter into the parent Feature's Status. Use when the operator says "prepare the next feature", "pre-work", "get the milestone ready for orchestrator", "remove blockers before the run", or invokes /feature-prework [milestone].
---

# Feature pre-work

Operator-attended session before an orchestrated feature run. Goal: the run that follows never stops for the operator, except the GitHub `prod` environment approval click. Everything the operator owns happens **now**; everything else is settled in writing so the orchestrator can decide alone. The run itself follows `orchestrator-mode`; its human contract (ADR-0150 §4, [orchestration.md](../../../docs/reference/orchestration.md)) and [ADR-0179](../../../docs/adr/0179-fewer-operator-stops-handoffs-baselines-releases.md) say what still reaches the operator. You change issue text and docs only; no app code.

## Steps

1. **Pick the milestone.** The argument, else the next open one in order (`gh api 'repos/{owner}/{repo}/milestones?state=open'`, plus the release order in memory and the parent Features' Status). Confirm in one line which Feature and how many open issues.

2. **Gate check.** Read the parent Feature and its entry task: every precondition named there (PRs merged, earlier release closed, branch or tag to create) is checked with a command, not assumed. `main` is clean and nothing unreleased is pending that the run would ship by accident (`git log $(git describe --tags --abbrev=0)..main`).

3. **Mechanical sweep.**
   - `for n in <open issues>; do just issue-check $n; done`: every issue PASSes.
   - `just prework "<milestone>"`: missing paths no task owns, doubled segments (`pages/pages/`), operator-step phrases, `operator` / `needs-design` / `waiting` labels, blockers closed as not planned. Fix each finding in the issue text, or note why it is intentional (a path named as deleted history).
   - Check that every tool an AC names exists and runs here (`which`, `just --list`, a dry run). A tool that needs something missing (a container, a daemon, a paid service) becomes an AC rewrite to the repo's existing check, or an operator decision.

4. **Read every issue body** (dump them to the scratchpad and read in full; do not skim titles). Look for:
   - steps only the operator can do: "agreed in the PR", "operator approves / exports / checks", tolerance exceptions, prod or `data/budget.sqlite`, settings, secrets;
   - stale facts since the issues were written (renamed recipes, superseded ADRs, workflow changes, closed blockers, done-elsewhere work);
   - work for a later milestone, and later milestones that depend on this one (keep a shared package whole when they do).

5. **Design coverage.** For every UI task, every control and state it builds must have an agreed board or package page. Read the canvas index (`Artifact` read `project/canvas.json`) and the board text; grep the boards for each action the routes and ACs name (menus, delete, undo, restore, error states, empty states, no-JS fallbacks). A gap reaches the `ui-reviewer` mid-run as new design (`ESCALATE`), so close it now: run `/designer` with the operator (new boards on the existing canvas only with the operator's go), write the change request and spec, open the docs PR, and add the design-derived ACs and owned files to every consuming task.

6. **Decisions in one batch.** Collect every open decision, recommend one option each, ask in at most one or two `AskUserQuestion` rounds (≤ 4 questions each, say how many remain). Always ask for the run's pre-approvals:
   - merge the work PR to `main` on `pr-green`;
   - publish the GitHub release (the release pipeline runs the drill gate);
   - the run charter's risk classes (`scripts/ci/risk_classes.toml`);
   - post-release cleanup (close issues, prune branches and worktrees, follow-ups under the maintenance Feature);
   - the parity policy (strict, or a bounded tolerance; ADR-0179 keeps exceptions with the operator).
   Copy, wording and naming choices the issues leave "to be agreed" are decided here too.

7. **Write it down.**
   - Edit each affected issue (`gh issue edit --body-file`), re-run `just issue-check` on it.
   - Parent Feature `### Status`: a dated **run charter** block: goal, pre-approvals, what is left to the operator (the prod approval click), parity policy, design decisions with spec and PR, the rule for undrawn states found mid-run (reuse an existing pattern, list under `## Design deviations`, add a question, keep going), and any entry condition still open.
   - Ids: name items by issue number (`#<n>`, the work id); new task titles carry no T- prefix and nothing is renumbered (existing T-ids stay valid).
   - DoR line: no planned item waits on a human after dispatch; legal, secret and settings steps are done before the run or split into a separate `operator` task outside it; no charter stops.
   - Memory: one project memory with the decisions and a pointer to the charter.

8. **Finish.** `just prework "<milestone>"` again; every remaining finding is intentional and listed. Report: what was fixed, what was decided, the PRs the operator must merge before the run (design docs), and the exact prompt for the next session (`/orchestrator-mode` on the milestone, goal: all issues closed and the release live on prod, charter in #<parent> Status).

## Rules

- Change policy holds: issue first, docs by the threshold table; design through `/designer` (CLAUDE.md design gate).
- Never touch `data/budget.sqlite`, prod or GitHub settings; never change an existing claude.ai artifact without the operator's go in this session.
- Do not pre-approve on the operator's behalf; ask.
- A release is a pipeline, not a task (ADR-0179 §2); calendar waits go to the maintenance Feature (§4).
