# Docs diet

> **What**: cut `docs/` from ~817k words (~1.1M tokens, more than one context window) to the set an agent or the operator actually needs, give it a fixed structure, and stop the process from regrowing it.
> **Why**: search hits land in closed plans that read as authoritative (operator problem a); agents spend context on them (problem b).
> **Status**: 2026-12-03 run: T-DD01..04, 07, 08, 10 done; T-DD06 and T-DD12 mostly done; searchable docs 817k -> 154k words, CLAUDE.md 3.3k -> 2.0k. Open: operator-gated T-DD05 `--apply`, T-DD09 graphify eval, T-DD11 ADR moves; the operator patch for `.github` (operator-patch-workflows.md).
> **Inventory**: [`inventory.md`](inventory.md). **Tasks**: [`tasks.md`](tasks.md).

## Principles

1. **Git history is the archive.** A closed plan is deleted, not moved to `archive/`; an archive dir still pollutes grep. Large inputs we may need again (design handoffs) get a git tag before removal.
2. **Durable facts move up before a plan closes.** Requirements to `requirements.md`, decisions to an ADR, procedures to `reference/`. Whatever stays only in the plan dies with it.
3. **Write only what the next reader needs.** The plan's parent issue carries context between agents and sessions (a Status section, overwritten); no append-only logs that duplicate git.
4. **Tests never read prose.** A guard that parses a plan file pins that file forever; such data moves to `tests/architecture/` (toml) or the guard retires.
5. **Every rule is enforced.** Each rule here gets a deterministic check where feasible and one home in the harness (CLAUDE.md, skill, agent, hook, `just` recipe); judgement calls go to the reviewer checklist. Matrix: T-DD12.

## Target structure

```
docs/
  requirements.md            living spec
  adr/                       decisions (+ README index); status line in one format
  reference/                 how things work now: guards.md (from prevention.md), runbooks/
  plans/<active>/            optional, only while active and only for design notes too long for an issue
  audits/                    frontend audit records of the current release cycle only
  design/                    designer handoffs (inputs and harness fixtures), excluded from search
  CHANGELOG.md               one line per release
```

Work items (plans, tasks, bugs, backlog) live in GitHub issues under the issue harness below; `docs/` holds only what must outlive them.

## Lean generators (needs an ADR, T-DD01)

What each step writes today, and what it writes after:

| Generator | Today | After |
|---|---|---|
| CHANGELOG | one line per merged item (585 lines, 51k words) | one line per release; item history = git log + PR |
| Run logs `docs/runs/` | one file per orchestrator run | Status section of the plan's parent issue, overwritten each wave: where we are, open items, blockers, next step. Run narrative goes in the PR description |
| Handoffs (`HANDOFF.md`, `operator-decisions-<date>.md`, `operator-options-*`) | dated files accumulate | decisions to ADR amendment or requirements line; the rest to the parent issue Status |
| Task tracking (`tasks.md`, ✅ marks) | edited by scribe per wave | issue state; closed by the PR's `Closes #n` |
| Audit records (G31) | one file per frontend change, kept forever | same file, lean template; deleted at release by the release bookkeeping step |
| Plan close | plan stays, marked done | durable facts moved up, plan dir deleted in the closing PR; guard fails on a plan whose tasks are all ✅ |
| CLAUDE.md | 3.3k words, loaded every session | canonical-modules table points to `canonical_modules.toml` (already the source), handoff checklist shortened |

## Decisions (operator, 2026-12-03)

- **D1 Backlog home: GitHub issues.** Hierarchy via sub-issues and the repo's issue types (Feature, Task, Bug; no Epic type on a user-owned repo): plan = parent Feature issue + label `plan:<name>`; task = Task sub-issue titled `T-xx <title>`; `→ T-xx` = "blocked by" relation. Agents read with `gh issue view` / `gh api`.
- **D2 Mockup harness stays.** It is the harness for building new UI from a designer handoff (more handoff work is coming via the designer-handoff branch, PR #59). `docs/design/rising-dough-frontend/` stays; only the pre-sourdough `application_redesign_handoff/` and its fix list go.
- **D3 Gamification handoff stays** (work starts soon).
- **D4 Draft PRs.** A branch that only adds docs fully migrated to issues is deleted. A branch with an ADR, a requirements change or other lasting docs keeps those (slimmed PR, renumbered ADR, status Proposed until decided); its plan part becomes issues. Triage of #60..#65 (all carry an ADR):

  | PR | Lasting docs (land) | To issues |
  |---|---|---|
  | #60 scaling | ADR capacity per stage, ADR Python upgrade, ADR PyO3 hot paths; requirements | `plans/scaling/` |
  | #61 landing page | ADR landing page; requirements | `plans/landing-page/` |
  | #62 invite email | ADR Scaleway TEM, ADR-0134 amendment; requirements | `plans/invite-email/` |
  | #64 PWA | ADR PWA; requirements | `plans/pwa/` |
  | #65 runner | ADR private repo + runner; requirements | its `ci-speed/tasks.md` rows |

  #59 (designer workflow) is mostly agents and skills: stays a normal PR.

## Issue harness (D1, T-DD10)

Agents work issues the way they work code: fixed structure, checked gates, evidence on every move. Reuse the existing gates: DoR from `.claude/skills/orchestrator-mode/brief-common.md`, DoD from `just check-item` (ADR-0150). Do not write a second set.

**Structure.** Issue forms `.github/ISSUE_TEMPLATE/{feature,task,bug}.yml`, required fields:

| Field | Feature (plan) | Task | Bug |
|---|---|---|---|
| Why / context | yes | yes | repro + expected vs actual |
| Acceptance criteria (checklist, each testable: an amount, a row, a status code) | outcome level | yes, ≥1 | the fix's test |
| Scope out | yes | - | - |
| Owned files / globs | - | yes | if known |
| Docs impact: none / requirements § / ADR new / ADR amend / reference | yes | yes | yes |
| Links: parent, ADRs, blocked by | - | parent required | - |
| Status section (overwritten) | yes | - | - |

Title: `T-<plan><n> <imperative>` for tasks; T-ids stay the cross-reference key in ADRs and commits.

**Lifecycle.** Status labels (readable with plain `gh`, no Projects token): `status:triage` → `status:ready` → `status:in-progress` → `status:in-review` → closed (completed). Side states: `status:blocked` (with reason), closed as not planned.

| Move | Who | Gate | Evidence comment |
|---|---|---|---|
| triage → ready | agent proposes, operator approves (or orchestrator in a run the operator started) | DoR check passes | DoR check output |
| ready → in-progress | orchestrator on dispatch | not blocked, owner assigned | branch `wi/<work>/<T-id>` |
| in-progress → in-review | PR opened with `Closes #n` | - | PR link |
| in-review → closed | merge | `just check-item` PASS, every AC ticked, docs impact met (declared ADR file present in the PR) | check-item verdict |
| any → blocked | anyone | names the blocker issue or question | reason |

`scripts/issues/check_issue.py <n>` (DoR: fields present, ≥1 AC, docs impact chosen, parent set, blockers closed) runs in a small `issues.yml` workflow on open/edit (labels `needs-info` on failure) and before dispatch. The orchestrator dispatches only `status:ready`.

**When docs, when an issue is enough.** Docs hold what must stay true after the issue closes; issues hold what to do next.

| Write | When |
|---|---|
| ADR | a choice between options that is costly to reverse, crosses modules, changes stack/tooling/process/policy, or supersedes an ADR |
| `requirements.md` | user-visible behaviour, scope (in or out), or a constraint the system must keep |
| `reference/` | a procedure someone will repeat (runbook, harness how-to) |
| issue only | bug fixes, refactors and polish inside existing decisions, task breakdown, investigation notes, status |

Test: "would someone in six months need to know *why* or *what must hold*?" Yes → docs (the issue links it). No → issue only. The form's docs-impact field forces the call at triage; the DoD checks it was kept.

Design handoffs (D2, D3) are inputs and fixtures, not docs: they stay where they are, excluded from agent search by a `.rgignore` and from graphify. Moving them to a top-level `design/` dir is optional and goes with or after PR #59.
