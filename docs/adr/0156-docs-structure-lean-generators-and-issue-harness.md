# ADR-0156: Docs Structure, Lean Generators and the Issue Harness

- **Status**: Accepted (operator decisions D1..D4, 2026-12-03; implementation T-DD02..T-DD12, docs-diet plan, deleted at close: [record](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/README.md)); §4 task-title T-id and §5 branch id superseded by [the issue-number work-ids ADR](NNNN-issue-number-work-ids.md)
- **Date**: 2026-12-03
- **Supersedes (in part)**: [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) (scribe per-wave `tasks.md`, CHANGELOG and run-log duties; dispatch source), [ADR-0001](0001-record-architecture-decisions.md) (when an ADR is written)
- **Relates to**: [ADR-0066](0066-multi-agent-orchestration.md), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md) (ratchets), [ADR-0120](0120-pre-commit-is-the-local-gate.md)

## Context

Measured on `main` 73f05c55 ([inventory](https://github.com/mtkublin/rising-dough/blob/fcc04698/docs/plans/docs-diet/inventory.md)): `docs/` holds about 817k words (~1.1M tokens), more than one context window. Closed plans (v1, v2, v3, quality-audit, ui-redesign: ~480k words), 111 audit records (95k), 585 CHANGELOG lines (51k) and 7 run logs (12k) are searched next to live rules and read as authoritative. Two problems follow: search hits land in dead documents (operator), and agents spend context on them. The cause is process: every merged item makes the scribe append to `tasks.md`, the CHANGELOG and a run log, and nothing deletes them. Tests also parse plan prose, which pins those files forever.

## Decision

1. **Principles.** (a) Git history is the archive: a closed plan is deleted, not moved; large inputs we may need again get a git tag. (b) Durable facts move up before a plan closes: requirements to `requirements.md`, decisions to an ADR, procedures to `reference/`. (c) Write only what the next reader needs. (d) Tests never read prose in `docs/plans/**`; such data moves to `tests/architecture/` or the guard retires. (e) Every rule gets a deterministic check where feasible and one home in the harness (CLAUDE.md, skill, agent, hook, `just` recipe); judgement calls go to the reviewer checklist. The rule-by-rule matrix is T-DD12; a rule with neither is not done.

2. **Target structure of `docs/`.**
   - `requirements.md`: living spec.
   - `adr/`: decisions plus the README index; one status-line format; folded ADRs in `adr/historical/` (T-DD11).
   - `reference/`: how things work now (`guards.md` from `prevention.md`, `runbooks/`, `ui-harness.md`).
   - `plans/<active>/`: only while active, only for design notes too long for an issue.
   - `audits/`: records of the current release cycle only.
   - `design/`: designer handoffs, inputs and harness fixtures (D2, D3), excluded from search and graphify by `.rgignore`.
   - `CHANGELOG.md`: one line per release.

   Work items (plans, tasks, bugs, backlog) live in GitHub issues; `docs/` holds only what must outlive them.

3. **Lean generators.**

   | Generator | After |
   |---|---|
   | CHANGELOG | one line per release; item history is `git log` and the PR |
   | `docs/runs/` run logs | retired; the plan's parent issue carries a Status section, overwritten each wave (where we are, open items, blockers, next step); run narrative goes in the PR description |
   | Handoff and operator-decision files | no dated files; decisions go to an ADR amendment or a requirements line, the rest to the parent issue Status |
   | `tasks.md` and the done marks | retired; issue state, closed by the PR's `Closes #n` |
   | Audit records (G31) | same file, lean template; deleted at release by the release bookkeeping step |
   | Plan close | durable facts moved up, plan dir deleted in the closing PR; a guard fails on a plan whose tasks are all done |
   | CLAUDE.md | canonical-modules table points to `canonical_modules.toml`; handoff checklist shortened; the Databases section is kept verbatim |

4. **Backlog home (D1): GitHub issues.** Plan = parent Feature issue with label `plan:<name>`; task = Task sub-issue titled `T-<plan><n> <imperative>` (T-ids stay the cross-reference key in ADRs and commits); "blocked by" replaces `-> T-xx`; the kind is the native issue type (Feature, Task, Bug), not a label. Issue forms `.github/ISSUE_TEMPLATE/{feature,task,bug}.yml` require: why/context, testable acceptance criteria (at least one per task), scope out (feature), owned files (task), docs impact (none / requirements section / ADR new / ADR amend / reference), parent (task), and a Status section (feature). Field matrix: plan README, "Issue harness". Labels, flags and the checks that enforce them: [issue-taxonomy.md](../reference/issue-taxonomy.md) (T-MT03).

5. **Issue lifecycle and gates.** Native status Backlog -> Todo -> In progress -> In review -> Done (closes); blocked returns to Backlog (reason required) and closed as not planned. Every move leaves an evidence comment.

   | Move | Gate | Evidence |
   |---|---|---|
   | triage -> ready | DoR check passes; operator approves (or the orchestrator in a run the operator started) | DoR output |
   | ready -> in-progress | not blocked, owner assigned; orchestrator on dispatch | branch `wi/<work>/<T-id>` |
   | in-progress -> in-review | PR opened with `Closes #n` | PR link |
   | in-review -> closed | merge; `just check-item` PASS, every AC ticked, declared docs impact present in the PR | check-item verdict |
   | any -> blocked | names the blocker issue or question | reason |

   The DoR is the existing `brief-common.md` Definition of Ready and the DoD is `just check-item` (ADR-0150), extended with AC and docs-impact checks; no second gate set. `scripts/issues/check_issue.py` validates structure on open, edit and move to Todo (`issues.yml`, label `needs-info` on failure) and before dispatch. The orchestrator dispatches only Todo issues.

6. **Docs versus issue (threshold).** Docs hold what must stay true after the issue closes; issues hold what to do next. Test: "would someone in six months need to know why or what must hold?" Yes -> docs; no -> issue only.

   | Write | When |
   |---|---|
   | ADR | a costly-to-reverse choice between options, cross-module, stack/tooling/process/policy change, or superseding an ADR |
   | `requirements.md` | user-visible behaviour, scope in or out, a constraint the system must keep |
   | `reference/` | a procedure someone will repeat (runbook, harness how-to) |
   | issue only | bug fixes, refactors and polish inside existing decisions, task breakdown, investigation notes, status |

   The form's docs-impact field forces the call at triage; the DoD checks it was kept. This replaces the CLAUDE.md rule "any change goes through the docs first": the rule becomes "issue first; docs when the table says so".

7. **Narrowed ADR rule.** An ADR is written only for structure, stack, cross-cutting policy, infra or security model, or development process. Product rules go to `requirements.md` with a one-line rationale; config choices go to a comment at the config plus the commit message. Living policies with many amendments (0130, 0099, 0150, 0120, 0094, 0147) have their current rules extracted to `reference/` and the ADR is frozen as the record of why; later tweaks edit the reference doc, and a new ADR is written only on a change of direction. Frozen ADRs change only in the status line and link targets. Supersede-not-delete holds: folded or outdated ADRs move to `adr/historical/` with their still-valid rules copied out first (T-DD11; the operator approves the triage table before anything moves).

8. **ADR numbering at merge.** Drafts are named `NNNN-<slug>.md` and numbered when merged (`just merge-item` or a merge-time step), so parallel branches stop clashing. Numbers are unique with no `NNNN` on `main`; the known duplicates (0105, 0121) and gap (0044) are settled by T-DD11.

9. **Draft PRs (D4).** A branch that only adds docs fully migrated to issues is deleted. A branch with an ADR, a requirements change or other lasting docs keeps those (renumbered ADR, status Proposed until decided); its plan part becomes issues.

## Consequences

- Searchable `docs/` falls to about 200k words; always-loaded CLAUDE.md to about 2k.
- The scribe no longer edits `tasks.md`, the CHANGELOG per item or run logs; it keeps release lines, issue Status and plan close. Orchestrator, implementer and reviewer briefs read issues instead of `tasks.md`.
- The backlog needs the `gh` CLI and network. Labels replace Projects, so plain `gh` suffices.
- Old plans are recoverable only through git; durable facts must be moved up first (principle b), checked at plan close.
- More discipline at triage (the docs-impact choice) in exchange for no dead documents.

## Enforcement

The matrix (rule, deterministic check, harness home) is in [guards.md, Docs and issue rules](../reference/guards.md#docs-and-issue-rules). Deterministic: architecture tests (structure, ADR status format, unique numbers, no test reads `docs/plans/**`, no finished plan, CHANGELOG format, audit-record age, `.rgignore` covers `docs/design/`), word-count ratchets on CLAUDE.md and searchable `docs/` (ADR-0130 allowlist pattern), `check_issue.py`, `check_item.py` (`Closes #n`, ACs, docs impact, frozen ADRs), `agent_guard.py` denying writes to `docs/runs/` and dated handoff files. Judgement calls (is this really an ADR, is the AC testable) live on the reviewer agent's checklist.

## Records

Plan files deleted at close (T-DD12), permalinked at c87d14ae: [tasks.md](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/tasks.md), ADR triage [A](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/adr-triage-a.md), [B](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/adr-triage-b.md) and [gaps](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/adr-gaps.md); [operator workflow patch](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/operator-patch-workflows.md). Graphify evaluation ([graphify-eval.md](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/graphify-eval.md)): verdict **drop**; about 6 times the output of `rg`/Read with lower correctness, a 23 MB `graph.json` per worktree, and the doc half (the part the diet cares about) untested without an API key. Revisit only if a doc-arm run shows the Markdown graph beats `rg` on the slimmed docs.

## Alternatives Considered

- Move closed plans to `archive/`: rejected; it still pollutes search.
- GitHub Wiki: rejected; it splits the source of truth. Revisit as a publish-only view if browsing stays clumsy.
- GitHub Projects for state: rejected; needs a token scope agents lack; labels work with plain `gh`.
- Keep `tasks.md` and add issues: rejected; two sources of truth.
