# Docs diet: tasks

> Legend: `[P]` parallel-safe, `[S]` sequential, `→ T-DDxx` depends on upstream task. Context: [`README.md`](README.md), [`inventory.md`](https://github.com/mtkublin/rising-dough/blob/fcc04698/docs/plans/docs-diet/inventory.md).

### ✅ T-DD01 [S] ADR: docs structure and lean generators
Records the target structure, the principles, the generator table and the issue harness (lifecycle, gates, docs threshold) of the README. Amends ADR-0150 (scribe duties, run logs, dispatch source), CLAUDE.md change policy and handoff checklist items 6 and 8, `frontend-visual-audit` Step 6 (record lifetime). Updates `docs/requirements.md` §3.3 if it names the docs layout. Settles D1..D4 with the operator.

### ✅ T-DD02 [P] Decouple tests from plan prose → T-DD01
`test_closing_gate.py` (owners from `ui-redesign/tasks.md` headings), `test_old_frontend_removed.py` (`removal.md`), `tests/architecture/_scan/_common.py` (`quality-audit/inventory/*.txt`, `repro/inventory/run_all.sh`), `scripts/check_github_settings.py` and drill-gate links, test and template comments citing plan paths. Each either moves its data to `tests/architecture/` or retires with an allowlist that is already empty.

### ✅ T-DD03 [P] Handoffs: hide from search, drop the pre-sourdough one (D2, D3) → T-DD01
Add `.rgignore` (and the graphify exclude) for `docs/design/**/*.{html,css,js}`. Delete `application_redesign_handoff/` (repoint its `.pre-commit-config.yaml` exclude) and `.claude/plans/todo/`. Write `reference/ui-harness.md` from `ui-test-harness/parity.md` and `tests/ui_map/README.md`: how a new handoff page maps to a route and runs under `--target=mockup`. Coordinate with PR #59; it may move handoffs to a top-level `design/`.

### ✅ T-DD04 [P] Create `docs/reference/` → T-DD01
Move `plans/v3/runbooks/` to `reference/runbooks/` and `quality-audit/prevention.md` to `reference/guards.md`; repoint every code and doc reference (CLAUDE.md, workflows, justfile, scripts).

### ✅ T-DD10 [S] Issue harness (D1) → T-DD01
Per README "Issue harness": issue forms, `status:*` and `plan:*` labels, `scripts/issues/check_issue.py` + unit tests, `issues.yml` workflow, orchestrator-mode skill and role agents (`scribe` stops editing `tasks.md`; dispatch reads issues; transitions with evidence comments), `brief-common.md` DoR and `check_item.py` DoD extended with AC and docs-impact checks. CLAUDE.md change policy: "issue first; docs when the threshold table says so".

### ✅ T-DD05 [P] Backlog to GitHub issues (D1, D4) → T-DD10
Import script on the harness: a parent Feature issue per plan, Task sub-issues `T-xx <title>`, "blocked by" for `→` deps, `status:triage` (or `ready` if the row already meets DoR). Sources: v2 open decisions T-R71..T-R73, ui-redesign ◻ rows, v4, gamification, the active post-v3.3.0 plan once merged. Draft PRs #60..#65 per the D4 table: plan part to issues, lasting docs slimmed into the PR (ADR renumbered, Proposed); a branch left with nothing lasting is closed and deleted.

- Done 2026-12-03: import applied, 10 parents (#69 #75 #79 #85 #91 #98 #106 #123 #135 #163), 117 issues; PRs #60-#65 slimmed.

### ✅ T-DD06 [S] Delete closed docs → T-DD02, T-DD03, T-DD04, T-DD05, T-DD10
Per inventory: v1, v2, v3 rest, quality-audit rest, ci-speed, ui-test-harness, ui-redesign, gamification plan, v4, `runs/`, pre-v3.3.0 `audits/`, `initial_reqirements.txt`. Compress CHANGELOG to release lines. Fix broken doc links (link checker over `docs/`, ADRs included).

- Done 2026-12-04: imported plans deleted (DD06C).

### ✅ T-DD07 [P] Structure guard and ADR status format → T-DD06
Architecture test: `docs/` top level matches the target structure; every ADR has `- **Status**: <Accepted|Proposed|Superseded|Deprecated>`; a plan dir whose tasks are all ✅ fails; no test reads `docs/plans/**`.

### ✅ T-DD08 [P] Slim CLAUDE.md → T-DD01
Canonical-modules table → pointer to `canonical_modules.toml` plus the search rule; handoff checklist to the lean generators; Databases section kept verbatim.

### ✅ T-DD11 [S] ADR triage, gap ADRs, numbering → T-DD01
**Rule (recorded in T-DD01).** An ADR only for structure, stack, cross-cutting policy, infra or security model, or development process. Product rules go to `requirements.md` (one rationale line each); config choices go to a comment at the config plus the commit message. Same "six months, why" test as the issue harness.

**Triage.** A subagent proposes a table for all ADRs (operator approves before anything moves): keep / fold into requirements / fold into config comment / historical. Title-based estimate: ~60 keep, ~30 product rules, ~10 config, 2 meeting records (0134, 0151), ~8 outdated but marked Accepted (0023, 0030, 0031, 0050, 0051, 0147 in part). Folded and outdated ADRs move to `adr/historical/` with their still-valid rules copied out first; a script rewrites the inbound links. Nothing is deleted (supersede-not-delete holds).

**Living policies.** 0130 (17 amendments), 0099 (14), 0150 (10), 0120 (9), 0094, 0147 (6): current rules extracted to `reference/` (guards, release, orchestration, local gate); the ADR is frozen as the record of why. Later tweaks edit the reference doc; a new ADR only on a change of direction.

**Gaps.** Verify against the code, then write short retrospective ADRs where confirmed: ports and adapters (`domain/ports.py`, `adapters/`), schema migrations (numbered raw SQL, custom runner; ADR-0071 covers only startup), logging and observability (`structlog`, health paths, what alerts), testing strategy (which layer gets which test; pieces in 0027, 0106, 0131, 0152), pandas/pyarrow as runtime deps. Candidates: dependency injection via `Depends`, accessibility target, settings.

**Numbering.** Duplicates 0105 and 0121, gap 0044. Drafts are named `NNNN-<slug>.md` and numbered at merge (`just merge-item` or a merge-time step); guard: numbers unique, no `NNNN` on `main`.

- Done 2026-12-04: 80 ADRs moved to `adr/historical/` (items DD11HIST, REQA1, REQA2, REQB, CONFIG); 15 frozen with rules in `reference/` (DD11REF, REFREST); gap ADRs 0159-0166; renumbered 0157/0158; tool fixes MOVEFIX/ADRNUMFIX.

### ◻ T-DD12 [S] Enforcement: every rule checked and wired into the harness → T-DD01..T-DD11
Each rule this plan introduces gets (a) a deterministic check where feasible, (b) one home in the harness. A rule with neither is not done. Draft matrix, refined as tasks land:

| Rule | Deterministic check | Harness home |
|---|---|---|
| `docs/` top level matches the target structure | architecture test (T-DD07) | CLAUDE.md pointer |
| ADR status line in one format; numbers unique; no `NNNN` on `main` | architecture test | `just merge-item` numbers drafts |
| Frozen ADRs change only in the status line | `check_item.py` over the item diff | reviewer agent |
| No test or script reads `docs/plans/**` | architecture test | - |
| A plan whose tasks are all done is deleted | architecture test | scribe agent |
| Issue structure and DoR | `scripts/issues/check_issue.py` in `issues.yml` and before dispatch | orchestrator-mode skill, `brief-common.md` |
| Dispatch only `status:ready`; transitions leave evidence | `check_issue.py --transition`; `just` recipes for each move | orchestrator-mode skill, `agent_guard.py` hook |
| PR closes its issue; every AC ticked; declared docs impact present (ADR file, requirements §, reference) | `check_item.py` reads `Closes #n` and the issue | reviewer agent |
| Docs threshold (what needs an ADR or requirements) | partial: a PR touching `pyproject.toml` deps, `.github/workflows/`, `terraform/` or `src/**/ports.py` with docs impact "none" fails | reviewer checklist, CLAUDE.md table |
| CHANGELOG: release lines only | architecture test on its format | release step, scribe |
| Audit records only for the current release cycle | architecture test: no record older than the last release tag | release step |
| No writes to `docs/runs/`, dated handoff or operator-decision files | `agent_guard.py` hook denies them | CLAUDE.md |
| Design handoffs hidden from search and graphify | test: `.rgignore` covers `docs/design/` | - |
| `CLAUDE.md` stays small | ratchet: word count may only shrink (allowlist pattern of ADR-0130) | - |
| Searchable `docs/` stays small | ratchet on total words, outside ADRs and requirements | - |
| Doc links resolve | tests/architecture/test_doc_links.py + shrink-only known_broken_links.toml | - |
| ADR index rows unique | test_adr_index.py duplicate-row | - |

Judgement calls that cannot be checked deterministically (is this really an ADR? is the AC testable?) go to the reviewer agent's checklist, not to prose in CLAUDE.md.

Open: operator copies the staged `issues.yml` (operator-patch-workflows.md).

### ✅ T-DD09 [S] Graphify evaluation → T-DD06
Result: drop, see graphify-eval.md

- Done 2026-12-04: result drop (graphify-eval.md); the doc arm was not run (no API key).
Tool: `graphifyy` on PyPI ([safishamsi/graphify](https://github.com/safishamsi/graphify)), pinned version. Adopting it is a stack change, so an ADR comes after the eval, not before.

**Setup.** A throwaway worktree only. `graphify claude install` writes a CLAUDE.md section and a PreToolUse hook on Bash/Grep; it must not touch the shared `.claude/settings.json` (it would run beside `agent_guard.py`). Docs are sent to the Claude API for extraction (code stays local via tree-sitter): exclude `data/`, `terraform/.env*`, `*.sqlite`, and the design handoffs (`docs/design/`, 226k words of HTML).

**Question set (12, with written ground truth before any run).** 4 lookups (canonical owner of a concept, which ADR governs X, where a guard lives), 4 cross-cutting (which files change to add a field to accounts; what a release touches), 2 process (how to run a drill, how to rotate a key), 2 stale traps (answer changed since an ADR amendment).

**Arms.** A: tree after T-DD06, no graph. B: same tree, graph + hook. Fresh session per question, 2 runs per arm, same model.

**Measure.** Correctness against ground truth; input tokens and tool calls per question (session log); graph build: API tokens, wall time, output size; incremental update after a commit (does the hook rebuild, how long, is a stale graph detected).

**Adopt if** B cuts median input tokens by ≥30 % with no drop in correctness, the graph stays current without manual steps, and the hook coexists with `agent_guard.py`. Otherwise record the result in the plan and drop it.
