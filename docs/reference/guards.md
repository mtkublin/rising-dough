# Guards: current rules (ADR-0130)

Current rules only. Why and history: [ADR-0130](../adr/0130-prevention-regime-and-full-architectural-compliance.md) (frozen). The audit that produced the guards follows under "Prevention: gap analysis" below (historical). Guard ids `G<n>` are defined there; each guard is a file under `tests/architecture/`.

## Zero-violation policy and ratchet

- Every principle in CLAUDE.md and `docs/requirements.md` §3 has an automated guard where feasible; the build fails on a violation (ADR-0130 §1.1).
- Allowlists are `tests/architecture/allowlists/<guard>.toml`: one row per `path` with an exact `count` and a `finding`; `[[permanent]]` and `[[framework]]` rows carry a `reason`. The ratchet (`tests/architecture/_ratchet.py`) fails on more violations and on fewer, so a fixed violation deletes its row in the same commit. A new file has no allowance (ADR-0130 §1.2, §2).
- No new allowlist entry or suppression without an ADR-0130 amendment naming it and the reason; guards that cannot be reliable (G8) say "low confidence" in their message (ADR-0130 §1.3, §1.4).
- Closing gate (`test_closing_gate.py`): every allowlist except `template_logic.toml` has no `[[entry]]` rows and zero ceilings; each `[[permanent]]` / `[[framework]]` row has a `reason` and its path named in the `## Kept allowlist rows (G32)` section of this file (ADR-0130 amendment 2026-11-22 T-Q232). `template_logic.toml` must be empty once the redesign cleanup lands (amendment 2026-11-21).
- Fix the cause, never the guard: no call-form tricks, renames or wrappers to dodge a scan. A scan that keys on a name was changed to key on behaviour (`fx-def`, ADR-0130 amendment 2026-11-22 T-Q293).
- Failure messages name the rule, the canonical module and the Q-id or ADR (ADR-0130 §2).

## Layers, SQL, purity

- import-linter contracts (pre-commit, `just lint`): `domain` imports none of `services`, `repositories`, `db`, `web`; `services` not `web`; `repositories` not `services` or `web`; `web.routers` not `repositories`; `web` not `db` except `db.connection`. `ignore_imports` is the allowlist, one line per import (ADR-0130 §5).
- G2 `test_no_sql_outside_repositories.py`: no SQL outside `repositories/` and `db/migrate.py`. G7b `test_literal_user_id.py`: no literal user id. G8 `test_transaction_boundaries.py`: a service calling two or more repository mutators uses one `db_transaction`. G32 `test_sql_now.py`: no SQLite clock (`'now'`, `CURRENT_*`) in runtime SQL under `src/` (ADR-0130 §5, amendment 2026-11-23 T-Q311).
- User scoping is checked per generated statement over `repositories/_shared.OwnedTable` specs (`_user_scoping.py`) (ADR-0130 amendment 2026-11-22 T-Q284). Fenced audit-free helpers live in `repositories/_unaudited.py`, importable only by `services/recurring.py` (`test_unaudited_imports.py`) (amendment 2026-11-21 T-Q228).
- Pure layers: `domain/` and pure services do no I/O, read no clock, env or randomness, hold no global mutable state and mutate no argument; effects live in repositories, `clock`, adapters, routers; services take clock and settings as arguments and may use `logging` (`test_purity.py`, G22) (ADR-0130 §5).
- Single clock: `budget_planner.clock` only; ruff TID251 bans `date.today`, `datetime.now`, `datetime.utcnow`, `time.time` outside `clock.py` (ADR-0130 §4).
- Hygiene conventions: no `assert` in `src` (use `domain.errors.require_present`); parse sentinels log a fixed-text `debug` line, never the value; rollback-and-reraise uses `try/finally` with a completion flag, batch jobs catch `db.connection.DB_ERRORS` / `JOB_ERRORS`; CLI output via `sys.stdout.write`; audit payloads are `domain.audit.AuditPayload` (ADR-0130 amendment 2026-11-22 T-Q271).
- Cyclomatic complexity: `xenon --max-absolute C src` (hook and `just lint`); rank D or worse fails (ADR-0130 amendment 2026-11-22 T-Q270).
- A lifespan background task that crashes logs ERROR `background_task_crashed` and is recorded in `app.state.crashed_tasks`; `GET /health/fx` answers 503 `refresh_crashed` when `fx-refresh` crashed (ADR-0130 amendment 2026-11-23 T-Q314).

## Canonical modules, money, suppressions

- `tests/architecture/canonical_modules.toml` is the registry (CLAUDE.md carries the table; `test_canonical_modules.py`). Status is `exists` (zero banned copies), `exists-migrating`, or `target` (carries `interim` and `migration_task`); a `target` row is called or noted, never copied (ADR-0130 §3, amendment T-Q16).
- G6 `test_banned_patterns.py` bans outside the owner: banned-copy function names, `/ 100`, `* 100`, `Decimal("100")` on money, `round(` and `quantize` outside the rounding helper, amount parsing outside `parse_amount_str`. G27 `test_money_scope.py` (`fx-def`): rate arithmetic or conversion outside `services/fx.py` and `domain/fx.py` (ADR-0130 §3, amendment T-Q293).
- G30 `test_private_imports.py`: no cross-module use of `_private` names. G31 `test_frontend_audit_record.py`: a template or CSS change needs a `docs/audits/` record (ADR-0130 amendment T-Q16).
- G4 `test_suppressions.py`: every `noqa`, `type: ignore`, `nosec`, `pragma: no cover` carries its reason on the same line; ceilings for `PLC0415`, `PLR0917`, `DTZ011` are 0; a `nosec` names the rule id (`# nosec B105 - <reason>`); ruff `PGH` on, `RUF100` kept (ADR-0130 §6, tooling note 2026-11-21).
- Search before write: read the Canonical modules table, run its search terms, report `Searched: ...; Reused: ...; New helper: ...` (ADR-0130 §7).

## CI parity and operator checks

- CI runs `pre-commit run --all-files` with `SKIP=pytest-fast`; G16 `test_ci_precommit_parity.py` asserts that and that pinned hook tool versions equal `uv.lock` (ADR-0130 §8). Parity is CI-side only; local hooks stay fast.
- G17a `test_workflow_secrets.py` reads `ci_environments.toml`; G17b `scripts/ci/check_github_settings.py` is an operator-run script (no schedule, no new token). A new environment or secret needs a `ci_environments.toml` entry and an operator go (ADR-0130 §9).
- G10 real-DB tripwire: `tests/conftest.py` sets `BUDGET_ENV=test`; `get_connection` raises on `<repo>/data/budget.sqlite` (the local dev DB, ADR-0188); `budget.sqlite` references in `tests/` are allowlisted (`prod_db_refs.toml`, `test_no_prod_db_refs.py`) (ADR-0130 §9).
- G14 `test_adr_index.py` (ADR index), G15 `test_guidance_paths.py` (guidance paths), G5 `test_coverage_config.py` (coverage `exclude_lines`) (ADR-0130 §10).
- Mutation testing: ADR-0131. Bandit is pinned `==1.9.4` (ADR-0130 tooling note 2026-11-21).

---

# Prevention: gap analysis, control design, apply plan, dry-run design (historical)

> Deliverable 2, part 1 (T-Q13 §1, T-Q14 §2, plus §3 apply plan and §4 dry-run design as input for T-Q15 and T-Q16).
> Method: [implementation_plan.md §7](https://github.com/mtkublin/rising-dough/blob/fcc04698/docs/plans/quality-audit/implementation_plan.md#7--phase-4--prevention-t-q13--t-q16--sequential-starts-only-after-phase-3-is-frozen).
> Inputs: [findings.md](https://github.com/mtkublin/rising-dough/blob/fcc04698/docs/plans/quality-audit/findings.md) (80 Q-ids, frozen by the operator review T-Q12 on 2026-11-20; severities used here are the consolidated ones), `baseline/*`, `tracks/F-tests.md`, `tracks/G-drift.md`.
> Status: DOCS ONLY. Nothing in `CLAUDE.md`, `.claude/skills/**`, ADRs, config or code is changed by this file. T-Q15 applies §3 after operator review.
> References like `Q-007` are findings; `G1`…`G17` are guards, `S1`…`S4` structural controls, `R1`…`R8` written rules (defined in §2).

## 0. Summary of the diagnosis

The 77 findings come from five systemic causes. Every control in §2 attacks at least one of them.

1. **No registry of "where does concept X live".** `CLAUDE.md` names principles (DRY, "one place for query helpers" in requirements §3.3) but not one concrete module. An agent given "show spent in base currency" has nothing to search for and writes the fifth FX converter. Evidence from git history: the diverging copies (`forecast._convert_native_to_base` in T-025 on 2026-10-24, `today_data._convert_minor` inside the bundled T-063/T-065/T-068 commit on 2026-10-26, `forecast._committed_future_for_category` in T-125 on 2026-10-27) were written in **different tasks days apart**, mostly sequentially. Parallel orchestrator items are therefore a *contributing* source (the bundled commit, and nothing in the brief stops two items from each adding a helper), **not the dominant one**; the dominant cause is that nothing makes a later task look for an earlier helper. The `pylint duplicate-code` run found 19 boilerplate blocks and none of the semantic duplicates (the FX converters differ in policy, not in text), so token-similarity detection is not a useful control here.
2. **Rules exist only as prose, and the prose is long and stale.** The layering, soft-delete, user-scoping and clock rules are in ADRs and `CLAUDE.md`. Enforcement exists for exactly one rule (user-id filter in SQL, `tests/architecture/test_user_id_filter.py`) and even that missed `web/routers/budget.py:387,394` because it checks SQL, not literal ids passed to services (Q-001). ADR-0022 literally says "Future enforcement option: a static-analysis rule" (never built).
3. **Gates are weaker than they look.** Coverage hides code (`...` exclusion, Q-014), the web test client supplies what production lacks (Q-058, the reason the FX bug Q-007 shipped), fixtures contain one user and no tombstones (Q-015), no test asserts agreement between implementations (Q-013), `just ci` omits four pre-commit checks (Q-044), and merge gating is self-attested (Q-041).
4. **Suppressions are free.** 121 `noqa` in `src` (37 `PLC0415`, 32 `PLR0917`, 18 `DTZ011`), with no reason requirement, hide the import cycle, the clock misuse and the wide signatures. Review sees a green CI.
5. **Review cannot see what no diff shows.** A reviewer (or review agent) reads the diff of one task. A duplicate is visible only against code the diff does not touch; a missing `user_id` is visible only against a rule the reviewer must remember. Controls must therefore fire in CI/pre-commit at the moment of writing, not rely on review.

## 1. Gap analysis (T-Q13)

### 1.1 Classes in scope

Rule: every class with at least one High finding, plus `duplicate-logic`. No Criticals exist. Classes with only Medium/Low findings are covered in §1.4 because the controls overlap and the allowlist work is the same.

| Class | High Q-ids | Other Q-ids (Medium / Low) | In scope because |
|---|---|---|---|
| `duplicate-logic` | Q-002, Q-003, Q-007, Q-008, Q-009, Q-010 | Q-023, Q-030, Q-032, Q-036, Q-071, Q-075 | always |
| `weak-assertion` | Q-016, Q-017, Q-018, Q-019, Q-020 | Q-022, Q-055, Q-056, Q-058, Q-059, Q-077 | High |
| `missing-invariant-test` | Q-013, Q-015 | Q-021, Q-028 | High |
| `money-arith` | Q-005, Q-011 | Q-029, Q-076 | High |
| `date-boundary` | Q-006 | — | High (new class, Phase 3) |
| `scoping-gap` | Q-001 | Q-026, Q-034, Q-060 | High |
| `layer-leak` | Q-004 | Q-033, Q-045, Q-074 | High |
| `config-drift` | Q-014 | Q-044, Q-061, Q-066 | High |
| `ci-trust-boundary` | Q-012 | Q-040, Q-041, Q-042, Q-069 | High |

### 1.2 Guidance surface, artefact by artefact

Legend: **Says** = what the artefact states that bears on the classes. **Missing** = what a task agent needs and cannot find. **Findable** = would an agent see it at the point of action. **Stale** = contradictions, dead commands.

| Artefact | Says | Missing | Findable at point of action? | Stale / contradictory |
|---|---|---|---|---|
| `CLAUDE.md` | Functional-first, thin web / fat services, soft delete + audit via repo helpers, amounts as minor units, base-currency conversion "using historical FX rates" (ADR-0006), UTC timestamps, scope guard, prod-DB hands-off (long, emphatic, effective: no prod-DB incident). Mandatory frontend audit. Handoff checklist. | (a) **No module registry**: "Multi-currency… aggregates convert to `base_currency`" never says *which function converts*. (b) No clock rule (only "Timestamps are UTC in DB… display timezone Europe/Warsaw"; says nothing about how to obtain "today"). (c) No "no SQL outside repositories" test pointer, no "never a literal user id", no "no arithmetic in templates", no suppression policy. (d) The handoff checklist has no "did you reuse the existing helper?", no "ADRs re-read", no allowlist step. (e) Rules do not say which are enforced by a guard and which are only advice, so agents cannot tell what a green CI proves. | Poor. About 150 lines, the rules that matter for duplicates are two lines in "Code conventions". The prod-DB rule (works) is the model: repeated, emphatic, with the escape hatch. No such treatment for money or scoping rules. | Change policy item 1 and handoff item 1 and 4 name `docs/tasks.md` and `docs/implementation_plan.md`, which no longer exist (G-08, Q-053). Stack line says "Tailwind (CDN), Plotly" (local build + server SVG since ADR-0027/0123). Commands list lacks `demo-build`, `test-fast`, `set-password`, `lint-changed`/`test-changed` are present. "`just test` fails under 90%" fine. |
| `.claude/skills/orchestrator-mode/SKILL.md` | Pure-orchestrator hard rules, worktree-per-item, disjoint file ownership, pre-assigned ADR/migration numbers, hotspot list, model policy, brief template with repo rules, merge procedure. | (a) **Brief has no search-before-write step** and no canonical-modules list; the brief's "Repo rules" is a one-line paraphrase of CLAUDE.md that omits clock, user-scoping, no-logic-in-templates. (b) Decomposition rule "dependency carved out as its own small item" covers *schema/macro* dependencies, not "two items both need a helper that does not exist yet": the exact case that makes parallel duplicates. (c) Merge step 1 checks "hooks green, docs updated, scope respected" but has **no duplication or reuse check**; the orchestrator is forbidden to edit, so it can only look at `git diff --stat`. (d) Report-back has no "searched / reused / added helper" field. (e) The hotspot list lacks the allowlist files that §2 will create (parallel agents burning down allowlists will conflict). (f) Brief says "mark task ✅ in docs/tasks.md": the path is stale. | Good for flow (agents read the brief; it is their only context) which is why the brief is the **best place** for the search step: it is the one text every item agent is guaranteed to read. | Step 1.1 reads `docs/tasks.md`, `docs/implementation_plan.md` (stale, G-08). Brief handoff line says `docs/tasks.md`. ADR-0066 itself is silent on duplication. |
| `.claude/skills/frontend-visual-audit/SKILL.md` | Layout, overflow, console/network errors, duplicate ids, broken images at three viewports. | HTMX contract (swap target exists, OOB flash on 4xx/5xx, `hx-sync`, event emitters with listeners), **template logic** (arithmetic, `float`, `/ 100`, `set` blocks re-deriving a service value), money formatting by currency, comparing rendered numbers to the service output, forcing error states. It explicitly says "Do not use for logic / data correctness", while `CLAUDE.md` makes it the *only* accepted proof for template and HTMX changes. | Findable (CLAUDE.md names it) but wrongly scoped: an agent following it faithfully ships Q-037 (silent failed saves) and Q-039 (template re-derivation) with a clean audit. | Gotchas mention Plotly and CDN CSS (stack is local Tailwind, server-side SVG). `networkidle` caveat exists, but the script still uses it. |
| `docs/requirements.md` §3 | §3.3 "DRY: shared repository/service layer across views; one place for query helpers". §3.4 hook list. §3.5 recipes. | Canonical modules, clock, layering rules, no template logic, suppression policy, mutation testing, import-linter. §3.3 is the "tooling and style" statement of record and contains **zero** enforceable rules about duplication. | Rarely read by task agents (CLAUDE.md says read it for requirement changes only). | Plotly (3.1), `setup-python@v5`/`setup-node@v4` (3.6), FAB / `g b` / `overlay-stack.js` (3.9), recipe list (3.5) (G-09, Q-053). |
| ADR-0006 (multi-currency) | The model: account owns currency, historical FX, base currency. | Which function converts, what happens on a missing rate (the five policies of Q-007 each "reasonable"), exponent source. Intent only. | n/a | The model text is silent where the code diverged; ADR needs an amendment when Q-007 lands. |
| ADR-0007 (timezone) | UTC timestamps; `operation_date` is a DATE; display tz Europe/Warsaw. | What "today" means for date arithmetic, how to get it, that services must not read the host clock. Q-031: 16–18 host-clock sites vs 8–9 display-tz sites. | n/a | — |
| ADR-0021 (functional style) | Pure functions, frozen dataclasses. | Says nothing about shared helpers, module ownership or enforcement. | — | — |
| ADR-0022 (repository discipline) | Repositories own SQL, `mutate`, audit, transaction helper `_shared.transaction`. | Enforcement: its own text says "Future enforcement option: a static-analysis rule" (never built). The user-id filter test enforces scoping inside SQL only. | — | Router raw SQL (Q-024), service SQL (Q-074), compound mutations outside one transaction (Q-025) all violate it unseen. |
| ADR-0066, 0097, 0108, 0120 | Orchestrator policy, local gate is pre-commit (affected tests via testmon), PR CI is the full gate. | None of them state what the **gate proves**: they define cost, not coverage of rules. ADR-0120 assumes pre-commit ⊂ CI: false for `ruff format`, bandit, detect-secrets, tailwind-check (Q-044). | — | ADR-0097/0108 superseded in part by 0120; `justfile` comment still says "merges and PRs still need the full just ci (ADR-0108 §4)" while CLAUDE.md says no local full ci (consistent only after reading three ADRs). |
| `docs/plans/*/implementation_plan.md` handoff rules | "Handoff shape per task" = context, deliverables, acceptance, dependencies, validation hook (v2, v3). | No "reuse" or "re-read ADRs" step; no allowlist burn-down step. The v1 "Handoff Protocol" and the CLAUDE.md "Handoff checklist" are the only gate; neither asks about reuse. | The per-plan one is read per task, the CLAUDE.md one is read once. | — |
| `pyproject.toml` | ruff selects E,F,W,I,B,UP,SIM,RET,PTH,N,ANN,ASYNC,S,C4,DTZ,TID,ARG,ERA,PL,RUF; mypy strict; coverage 90 branch gate. | **`TID` is on but `flake8-tidy-imports.banned-api` is empty**; `PGH` (blanket `noqa`/`type: ignore`) not selected; `PLR0913` ignored globally; no reason-for-`noqa` requirement; `[tool.coverage.report] exclude_lines` contains `"\\.\\.\\."` (matches any line containing `...`, Q-014); no import-linter; no mutmut. `per-file-ignores` already shows the pattern for allowlists. | n/a | — |
| `.pre-commit-config.yaml` | ruff, ruff-format, mypy, sqlfluff 3.1.1, djlint v1.35.2, bandit 1.7.10, detect-secrets, stylelint, tailwind-check, pytest-fast (testmon). | No import-linter hook. **Blind spot (hypothesis to verify in T-Q15):** `pytest-fast` selects *affected* tests with testmon; an architecture test that scans `src/**/*.py` with `ast` reads files rather than importing the code under test, so a change to a scanned file may not select it. The only fallback list (`_unseen-paths`) covers non-Python files and `conftest.py`. If confirmed, guards do not run on a commit that only edits `src/`. | n/a | Hook versions drift from `uv.lock` (sqlfluff 3.1.1 vs 4.4.0, djlint 1.35.2 vs 1.47.0, bandit 1.7.10 vs 1.9.4) (Q-044). |
| `justfile` | `lint` = ruff check + sqlfluff + djlint + stylelint; `ci = lint typecheck test`. | No `ruff format --check`, bandit, detect-secrets, tailwind diff, import-linter, `mutate*`. | — | `ci` recipe comment "no network except frankfurter mocks" conflicts with the FX client reality (Q-007). |
| `.github/workflows/ci.yml` | `just ci` on PR; coverage artefacts. | Not `pre-commit run --all-files`; no guard job; `uv` "latest". | — | — |
| `tests/architecture/` | `test_user_id_filter.py` (+ regression, `_user_scoping.py` 408 lines of AST machinery), `test_ci_terraform_inputs.py`. | Everything else: SQL outside repositories, layering, clock, banned primitives, suppression hygiene, ADR index, HTMX contract, canonical modules, parity. The AST machinery in `_user_scoping.py` is reusable (resolver, allowlist pattern `(path, function) -> reason`). | Good: the allowlist-with-reason pattern is established and understood. | Test missed Q-001 (literal `1` as `user_id`). |
| `~/.claude/rules/**` (user level, out of repo control) | Generic TDD / 80% coverage / agent-type / web-design rules, plus a `zh/` copy of every rule. | n/a | Loaded in every session. | **Conflicts to note only.** (1) `common/testing.md` 80% coverage vs repo gate 90%. (2) `common/agents.md` "use planner / tdd-guide / code-reviewer agents immediately" vs orchestrator skill's `general-purpose` + explicit cheaper `model`. (3) `common/development-workflow.md` "GitHub code search first / check package registries before writing" is an **external** reuse rule; it has no counterpart for *internal* reuse, so it points agents away from the repo's own helpers. (4) `web/testing.md` breakpoints 320/768/1024/1440 vs repo audit 1440/1024/375. (5) `web/hooks.md` uses `pnpm` and a Stop hook `pnpm build`; repo uses `just`/`npm`. (6) `web/security.md` nonce CSP vs repo CSP at proxy (Q-065). (7) the `zh/` directory duplicates every rule in Chinese and is loaded each session (context bloat). |

### 1.3 Core question per class: why was it written, why did review not catch it

For each class: **Why written** (agent / human cause), **Why not caught** (review and gates), **Guidance gap** (artefact reference from 1.2).

#### duplicate-logic (Q-002, Q-003, Q-007, Q-008, Q-009, Q-010; also Q-023, Q-030, Q-032, Q-036, Q-071, Q-075)

- **Why written.** Each feature task (forecast T-025, overview T-063, forecast overlay T-125/T-127, Plan tab T-127) needed "convert to base", "month window", "expand recurring occurrences" and found no shared function that fit exactly, or did not look. Copies were written days apart by sequential tasks (see §0); the bundled multi-task commit and the absence of any shared-helper carve-out in the orchestrator brief (1.2 row 2b) make parallel items an additional, not the main, source. Each copy is locally reasonable (hence five missing-rate policies, seven amount parsers, six sign switches).
- **Why not caught.** Reviewers read one diff. The divergence is only visible against code outside the diff. No test asserts agreement (Q-013: none of 16 invariants exist). Coverage and mutation gates are blind to it by construction: each copy is individually tested (or not, Q-021). `pylint duplicate-code` finds boilerplate, not semantic copies (19 blocks, none of the FX copies).
- **Guidance gap.** No canonical-module table (CLAUDE.md), no search-before-write step in the brief (orchestrator), no reuse question in the handoff (CLAUDE.md, v2/v3 plans), "DRY" in requirements §3.3 is a slogan.

#### scoping-gap (Q-001; Q-026, Q-034, Q-060)

- **Why written.** The handler was written when only user 1 existed (v2 era); `user_id=1` is a natural constant for a single-user app, and the ADR-0061 multi-user rule arrived later.
- **Why not caught.** `test_user_id_filter` checks that SQL has a `user_id` predicate; a literal `1` *satisfies* it. Fixtures have one user (Q-015) so no test can fail. The repro for Q-001 needed a second user.
- **Guidance gap.** CLAUDE.md says "Single user, multi-account, multi-currency" in its first line; the ADR-0061 rule "every query scoped to the acting user" is not restated, and "never pass a literal user id" is nowhere.

#### layer-leak (Q-004; Q-033, Q-045, Q-074) and repo-bypass (Q-024, Q-049, same fix)

- **Why written.** Routers import repositories directly in 13 of 20 routers; there is no service layer for CRUD (Q-045), so the easiest correct-looking code path is router → repository. Validation lives only in `_promotion.validate_promotion` (Q-004): create/update routes never call it. Router SQL (Q-024) was added for undo endpoints because no service function existed.
- **Why not caught.** Layering is stated, not tested. The baseline's import-linter dry run shows 3 of 7 reasonable contracts kept and 4 broken today; nobody ran it. ADR-0022 names the enforcement option and defers it.
- **Guidance gap.** CLAUDE.md "Thin web, fat services" has no pointer to a check; the requirements §3.3 has no layering statement; ADR-0022's enforcement is a footnote.

#### money-arith (Q-005, Q-011; Q-029, Q-076) and date-boundary (Q-006)

- **Why written.** Minor-unit arithmetic and display were hand-rolled where needed (`/ 100.0` in 40+ templates, six sign copies, three rounding modes). The month/day arithmetic (Q-006) lacks a property test.
- **Why not caught.** All tests use PLN with two decimals and full months; the defects need JPY, a blank day-of-month, or a reconciliation with an income category. The reconciliation test is vacuous (Q-059). Mutation survivors (Q-016…Q-020) include exactly these boundaries.
- **Guidance gap.** CLAUDE.md states "amounts are positive integer minor units; direction from category.direction" but not "format via `money` / `domain.money`, never divide by 100", "one rounding mode", "one sign function".

#### weak-assertion (Q-016…Q-020, Q-055, Q-056, Q-058, Q-059; Q-022, Q-077) and missing-invariant-test (Q-013, Q-015; Q-021, Q-028)

- **Why written.** Tests were written to hit coverage lines and status codes (141 HTTP tests assert only the status, Q-059); fixtures grew without a second user or tombstones; the test client and the FX client factory are configured more generously than production (Q-058).
- **Why not caught.** The only test-quality gate is line/branch coverage at 90%, which Q-014 shows excludes 790 statements and 16 functions. There was no mutation score and no differential tests. The repo's own TDD rule ("tests first, 90%") is satisfied by weak tests.
- **Guidance gap.** No statement of what a test must assert (side effect, exact value, other user's rows absent). No mutation policy (the plan's earlier ADR number was withdrawn: 0095 is taken). Requirements §3 does not list mutation testing.

#### config-drift (Q-014; Q-044, Q-061, Q-066)

- **Why written.** The `...` regex was added to exclude `Protocol` stubs and matches every line containing `...`. Pre-commit and `just ci` evolved separately (ADR-0108, ADR-0120 moved the gate to pre-commit), and nobody owns "the two lists are equal".
- **Why not caught.** Nothing compares them. Coverage config is never read by a test.
- **Guidance gap.** ADR-0120 defines the pre-commit gate by cost, not by parity with CI.

#### ci-trust-boundary (Q-012; Q-040, Q-041, Q-042, Q-069)

- **Why written.** Environments were created for deploys ("prod-plan", drill environments) and given prod-grade secrets for convenience; the verified signing identity is "build.yml from any ref".
- **Why not caught.** Environment protection and branch policy are repository *settings*, not code: no diff shows them, no test reads them. ADR-0099/0100 state the intent ("keys live only in the `prod` environment") and the runbook claims a stricter setting than reality (Q-068).
- **Guidance gap.** CLAUDE.md "Releases & environments" states the rule well but cannot detect a violation. Findings in this class need a re-check after main's T-D158 changes (findings.md header note).

### 1.4 Remaining classes (Medium/Low only, same root causes)

| Class | Q-ids | Why written / not caught | Guidance gap |
|---|---|---|---|
| `clock` | Q-031 | 46 `date.today()`/`datetime.now` call sites in `src`, 18 silenced by per-line `noqa: DTZ011`. A convenient stdlib call; the suppression made the linter silent. | ADR-0007 silent on "today"; no banned-api; free suppression. |
| `htmx-contract`, `template-logic` | Q-037, Q-038, Q-039, Q-070; Q-057, Q-063 | Events and OOB flashes added per feature with no registry; templates re-derive service values in float. No test connects emitter to listener; visual audit does not look. | Visual-audit skill scope; no HTMX rule anywhere. |
| `doc-drift` | Q-051…Q-054 | Plans moved to per-plan directories; ADR statuses and the README index edited separately; amendments only in README. No test for index consistency or CLAUDE.md paths; the handoff has no "ADRs re-read and still true". | CLAUDE.md stale paths (1.2); handoff lacks the step. |
| `wide-signature`, `import-cycle`, `oversized-module` | Q-046, Q-047, Q-048 | Bulk `noqa PLR0917`/`PLC0415` (69 of 121 suppressions) turned design feedback off. | No suppression policy. |
| `txn-boundary`, `silent-fallback` | Q-025, Q-073 | Guard read outside the transaction; broad `except ImportError` in router registration. | ADR-0022 §8 says "`_shared.transaction` is the only approved context manager" but not "guard reads go inside". |
| `security-control`, `infra-exposure`, `dependency`, `dead-code` | Q-027, Q-035, Q-062, Q-064, Q-065, Q-067, Q-068, Q-043, Q-050, Q-072 | Individual defects with no cross-cutting authoring cause beyond the above (Q-043 `httpx2`: unreviewed dev-dependency addition; Q-050/Q-072: no dead-code gate, vulture whitelist never made). | Dependency additions have no checklist item (add to handoff: "new dependency justified, provenance checked"). |

### 1.5 What review actually relies on (consolidated)

Today's review chain for an item is: agent self-check → pre-commit (ruff, mypy, affected tests) → orchestrator merge (reads the report, `diff --stat`) → PR CI (`just ci`) → drill gate. None of the five steps asks "does this duplicate something" or "does this satisfy a rule that is only prose". The strongest existing control, `tests/architecture/`, is under-used (two rule families). Controls in §2 therefore move rules from prose to the architecture directory and the pre-commit stack wherever feasible.

## 2. Prevention matrix (T-Q14)

### 2.1 Design principles (shared by all guards)

1. **Allowlist = ratchet, not escape hatch.** Each guard has one data file `tests/architecture/allowlists/<guard>.toml` (sorted, one entry per `path` with `count` and a `finding` field naming the Q-id). The test fails on **more** violations than allowed (new violation) **and on fewer** (the allowlist must shrink when a finding is fixed). Entries are therefore exactly the audit's findings, and remediation tasks (T-Q2xx) list the entries they delete. Counts per file rather than line numbers, so unrelated edits do not break them.
2. **Failure messages teach.** Every guard error names the rule, the canonical module and the Q-id/ADR, e.g. "FX conversion: use `services.fx.converter_for` (CLAUDE.md Canonical modules; Q-007)". This is how a rule becomes findable at the point of action, which prose in CLAUDE.md cannot achieve.
3. **Always run.** Guards live in `tests/architecture/` (or a lint hook) and must run on every commit, not only when testmon selects them (§1.2, pre-commit row). Control G0 below.
4. **One allowlist file per guard** (merge-conflict control: parallel items burn different allowlists; the files are added to the orchestrator hotspot list).
5. **New code starts at zero.** Allowlists are keyed to existing paths; a new file has no allowance. The Sourdough redesign (ADR-0107) templates therefore start strict.

### 2.2 Controls

Type: **G** automated guard (strongest), **S** structural, **R** written rule. "Verified by" is how T-Q15/T-Q16 prove the control works (a deliberately violating fixture or a dry run).

#### G0 — Make guards run on every commit (enabler)

- Parity note (T-Q15e): vendored `docs/application_redesign_handoff/` (ADR-0129) is excluded from the whitespace, eof, mixed-line-ending, djlint and detect-secrets hooks, like `docs/design/`, so `pre-commit run --all-files` in CI passes without editing vendored files.
- Add a pre-commit local hook `architecture-guards`: `uv run pytest tests/architecture -q --no-cov -p no:testmon` on `.py` and `.html` changes, plus `lint-imports` (G1). Seconds, not minutes (**measure** in T-Q15 and record; do not quote a number before it is measured).
- First verify the hypothesis: edit one scanned `src` file with no other change and run `just test-fast`; record whether `tests/architecture/test_user_id_filter.py` is selected. If it is, G0 is redundant and is dropped.
- Artefacts: `.pre-commit-config.yaml`, `justfile` (`guards` recipe), requirements §3.4. Verified by: the experiment above.

#### Duplicate-logic

| # | Type | Control | Findings | Artefacts | Initial allowlist | Verified by |
|---|---|---|---|---|---|---|
| S1 | structural | **Canonical-modules registry.** One machine-readable source `tests/architecture/canonical_modules.toml` (concept, module, symbol, status `exists` or `target`, finding, banned-copy name patterns). CLAUDE.md carries a 15-row table generated from it. Rows today (status in brackets): FX conversion `services/fx.py` converter (target, Q-007); money format/parse/exponent/minor↔major `domain/money.py` (exists, extend: Q-011, Q-023, Q-029, Q-076); periods/month windows `domain/periods.py` (target, Q-003); recurring occurrence expansion `services/recurring.pending_occurrences` (target, Q-002); direction→sign `domain` `signed_legs` (target, Q-036); net worth `services/fortune.compute_fortune` (target, Q-009); sum by category in base `services/aggregates` (target, Q-008, Q-075); ledger/recurring/planned totals `services/ledger_totals` (target, Q-010); clock `budget_planner/clock.py` (exists after T-Q15, Q-031); request parameter parsing `web/params.py` (target, Q-023); HTMX events/toast `web/htmx.py` (exists partly, Q-038); transit validation `validate_transit_shape` (target, Q-004); balance as-of `balance.as_of_today` (target, Q-032); category selection `categories.expense_category_ids` (target, Q-030); template view-model values (target, Q-039). | all `duplicate-logic` | CLAUDE.md (table), `tests/architecture/canonical_modules.toml`, `docs/adr/0129` | n/a (table rows) | Test `test_canonical_modules.py`: rows with status `exists` import and resolve; CLAUDE.md table equals the toml (drift guard); see G6 for banned copies. |
| G6 | guard | **Banned-copy / banned-primitive ratchet.** AST scan of `src/budget_planner/{services,web,repositories}` for: function definitions whose names match a row's banned-copy patterns (`*convert*`, `*month_bounds*`, `end_of_month`, `_month_range`, `*to_base*`, `_parse_amount*`, `*signed*`/direction switches) outside the canonical module; arithmetic `/ 100`, `* 100`, `/ 100.0`, `Decimal("100")` in `web/` and `services/` (Q-011); `round(` on money values and `ROUND_HALF_*` / `quantize` outside the rounding helper (Q-076); `ValueError`/`InvalidOperation` parsing of amounts outside `parse_amount_str` (Q-023). | Q-002, Q-003, Q-007, Q-008, Q-009, Q-010, Q-011, Q-023, Q-036, Q-076 | `tests/architecture/test_banned_patterns.py`, `allowlists/banned_patterns.toml` | Per-file counts of today's hits, by finding: the four FX converter copies (Q-007: `forecast.py`, `today_data.py`, `ledger.py`, `budget.py`), seven amount parsers (Q-023), six sign switches (Q-036), `/ 100` sites in 40+ templates are handled by G9 (templates) and in `charts.py`/services here (Q-011), five month-bounds copies (Q-003), seven occurrence loops (Q-002). The exact entries are generated by running the scan once in T-Q15 and committed (each carries its Q-id). | Fixture file with each banned pattern: test must fail; plus the allowlist ratchet in both directions. |
| G7 | guard | **Differential invariants** under `tests/integration/invariants/`, one file per Track A script, shared multi-currency seed (`repro/A/harness.py`: PLN + EUR + JPY, one cached rate, one archived category, one linked planned row). Land each as `xfail(strict=True, reason="Q-0xx")`. Companion test `test_invariants_registry.py`: every strict xfail cites an *open* Q-id from a small `open_findings.toml` list, and an XPASS fails the run, so a fix must remove the marker. | Q-013 (and the 16 invariants it lists: Q-002, Q-003, Q-007…Q-010 etc.) | `tests/integration/invariants/*`, `allowlists/invariants.toml` | the 8–10 failing invariants as strict xfails, each naming its Q-id | each failing invariant is observed as XFAIL; a deliberate fix flips to XPASS-fail until the marker is removed. Hard-wired policy for cross-implementation agreement: budget committed == forecast committed, fortune == forecast start, ledger strips == sum of converted parts. |
| R1 | rule | **Search-before-write in the orchestrator brief** (and CLAUDE.md "Before you write a helper"): (1) read the Canonical modules table for the concept; (2) run `rg -n "def .*(convert|month|period|today|sign|parse)"`-style queries from the table's "search terms" column; (3) report back `Searched: <queries>; Reused: <symbols>; New helper: <name> (why none fits, registered in canonical table: yes/no)`. Orchestrator step 1 gains: "when two or more items need a helper that does not exist, carve it out as its own earlier-wave item and make it the sole owner; later items import it". Merge step 3.1 gains a mechanical duplication check: `scripts/ci/new_defs.py <MAIN>` (report-only) lists new top-level function names in the diff next to the closest existing names (difflib), and the orchestrator forwards any near match to the agent via `SendMessage`. | all `duplicate-logic` | `.claude/skills/orchestrator-mode/SKILL.md` (brief template, Step 1, Step 3, report-back, hotspot list), `scripts/ci/new_defs.py` (optional, report-only) | n/a | Dry run (§4): an agent given a duplication-prone task cites the table and reuses. Not a gate (rules alone are weak, see principle 5), hence G6/G7 and S1. |
| R2 | rule | **Handoff checklist additions** (CLAUDE.md "Handoff checklist", repeated in the brief): "Reused existing helper X or registered the new one in the canonical table; ADRs touched by this change re-read and still true (status/amendment updated); allowlist entries for findings fixed by this task deleted; no new `noqa`/`type: ignore`/allowlist entry without a reason; new dependency justified (provenance)." | `duplicate-logic`, `doc-drift`, `dependency` | `CLAUDE.md`, orchestrator brief, v-next `implementation_plan.md` templates | n/a | Dry run; reviewer greps the report. |
| — | dropped | Optional `pylint duplicate-code` in `just lint` (plan §7.2): **dropped**. Evidence: 19 blocks (`baseline/pylint-duplicate.txt`), all boilerplate (`write_audit` call shapes, `_hydrate_rows`); none of the semantic duplicates (FX converters differ in policy). Token similarity does not find the defect class. | — | — | — | — |

#### Layering, repository bypass, scoping

| # | Type | Control | Findings | Artefacts | Initial allowlist | Verified by |
|---|---|---|---|---|---|---|
| G1 | guard | **import-linter contracts** in pre-commit and `just lint`: `domain` ↛ `services`, `repositories`, `db`, `web`; `services` ↛ `web`; `repositories` ↛ `services`, `web`; `web.routers` ↛ `repositories`; `web` ↛ `db` (except `db.connection` dependency injection point). Use `allow_indirect_imports = true` (the baseline's default mode reports indirect chains and showed 4 broken contracts; direct imports are the actionable ones). `ignore_imports` is the allowlist, one line per direct import with a `# Q-0xx` comment. Add `import-linter` as a dev dependency and a local hook (`lint-imports`). | Q-004 (cause), Q-045, Q-047, Q-049, Q-074 | `pyproject.toml` (`[tool.importlinter]`), `.pre-commit-config.yaml`, `justfile`, `uv.lock` | Direct violations at audit SHA: 13 routers import `repositories` (budget, auth, accounts, categories, plan, planned, ledger, settings_security, recurring, settings_users, settings, transactions, today: Q-045), 5 `web` modules import `db` (`deps`, `retention_task`, `middleware/auth`, `app`, `routers/health`: Q-074), 2 `repositories` import upward (`recurring`, `rate_limit`: Q-047 and Q-074). The exact pairs are generated by `lint-imports` in T-Q15. | A fixture import (router importing a repository) fails; all current pairs are green. |
| G2 | guard | **No SQL outside repositories.** AST test: string constants passed to `.execute`/`.executemany`/`text()` or matching `^\s*(SELECT|INSERT|UPDATE|DELETE|PRAGMA|VACUUM)` outside `repositories/`, `db/migrate.py`. Replaces ADR-0022's deferred "static-analysis rule". | Q-024, Q-074, Q-025 (transaction guard reads) | `tests/architecture/test_no_sql_outside_repositories.py`, `allowlists/sql_sites.toml` | The 21 hits of `baseline/sql-sites.txt` minus false positives: `db/connection.py` (6 PRAGMAs), `db/startup_migrate.py` (1 VACUUM), `services/users.py` (PRAGMA), `web/app.py` (PRAGMA), `web/routers/health.py` (PRAGMA) classified as permanent with a reason; `services/accounts.py` (2 queries, Q-074), `web/routers/planned.py` (Q-024), `web/routers/recurring.py` (Q-024), `domain/enums.py` (false positive, filtered) are burn-down entries. | Fixture violation fails; permanent entries carry reasons. |
| G7b | guard | **No literal user id.** Extend `_user_scoping.py`: any call under `web/` and `services/` that passes an `int` literal as `user_id` (keyword) or in the position of a parameter named `user_id`, and any router handler that calls a service/repository with `user_id` yet has neither a `current_user_id` dependency nor a `user_id` parameter. | Q-001 (and class: Q-026, Q-034 stay in G11/R) | `tests/architecture/_user_scoping.py`, new test, `allowlists/literal_user_id.toml` | `web/routers/budget.py` count 2 (lines 387, 394), Q-001. | The Q-001 repro handler as a fixture fails; the allowlist ratchet forces deletion when Q-001 is fixed. |
| S3 | structural | **Two-user and tombstone fixtures** (`world_with_two_users`, `world_with_tombstones`) in `tests/unit/services/conftest.py` and a registry test `test_user_isolation_registry.py`: every public function in `services/*` with a `user_id` parameter is either exercised in the parametrised isolation test (user 2's rows never appear; deleted/inactive handling asserted) or listed in the allowlist. | Q-015 (and Q-001, Q-016…Q-020 gaps) | `tests/unit/services/conftest.py`, `tests/unit/services/test_user_isolation.py`, `allowlists/user_isolation.toml` | Every current service function with a `user_id` parameter that the isolation test does not yet cover (generated in T-Q15; initially ~all money-path functions, cleared by Q-015's remediation). | Mutmut: the 40 `user_id`/`conn`/`include_deleted` survivors of Q-015 die. |
| G8 | guard | **Compound mutation in one transaction**: AST test that a service function calling two or more repository mutators (names ending `create/update/delete/promote/stamp/...`) is decorated/wrapped with `db_transaction`, or is in the allowlist. | Q-025 (Medium) | `tests/architecture/test_transaction_boundaries.py` | Current compound functions (promote, batch undo, reconcile+snapshot) by Q-025's location list. | Fixture fails. Optional: operator may defer (Medium, heuristic); flagged "low confidence". | **Decided 2026-11-22 (T-Q285): a real guard, no allowlist** (`tests/architecture/test_transaction_boundaries.py`: a service function with two or more repository mutator calls and no `with db_transaction(...)` fails; mutators are every repository function not named `find/get/list/count/sum/latest/...`; also no module-level `name = repo.function` bindings in `services/`).
| R3 | rule | CLAUDE.md "Rules enforced by tests" table (rule → guard file → what the error says), so an agent that sees a failing guard finds the rule and vice versa. Rules: thin routers, SQL only in repositories, never a literal user id, never `date.today()`, never `/ 100`, never a new `noqa`. | all | `CLAUDE.md` | n/a | Dry run. |

#### Clock, money, date

| # | Type | Control | Findings | Artefacts | Initial allowlist | Verified by |
|---|---|---|---|---|---|---|
| S4 + G3 | structural + guard | **Single clock.** New `src/budget_planner/clock.py` with `utc_now()`, `today_local(settings)` and an injectable override (`ContextVar`) for tests; created in T-Q15 as a **scaffold with no callers changed** (caller migration is Q-031's remediation). Guard: ruff `[tool.ruff.lint.flake8-tidy-imports.banned-api]` (TID251) bans `datetime.date.today`, `datetime.datetime.now`, `datetime.datetime.utcnow`, `time.time` everywhere except `clock.py`; the allowlist is **`per-file-ignores`** (one entry per current offending file, with a `# Q-031` comment), **not per-line `noqa`**. Remove the 18 `DTZ011` per-line suppressions in the same change (replace by the per-file entries) so the suppression *count* drops. Alias resolution (`import datetime as dt`; `dt.date.today()`) must be verified on a fixture in T-Q15. | Q-031 (27 call sites; clock-sites baseline 48 lines) | `pyproject.toml`, `src/budget_planner/clock.py`, `tests/unit/test_clock.py`, ADR-0130 (amends ADR-0007) | per-file-ignores for the files in `baseline/clock-sites.txt` (22 files, e.g. `web/routers/recurring.py`, `db/startup_migrate.py`, `web/routers/budget.py`, `repositories/recurring.py`, …); `db/*` and `repositories/_shared.py` UTC-timestamp sites may be classified permanent (`clock.utc_now` is the same instant) | Fixture with `dt.date.today()` in a non-allowlisted file fails `ruff check`. |
| G4 | guard | **Suppression hygiene.** (a) `tests/architecture/test_suppressions.py`: every `# noqa`, `# type: ignore`, `# nosec`, `# pragma: no cover` in `src/` must carry a reason (`-- reason`, or for `noqa` the existing explanatory comment on the line above is not accepted: reason must be on the line); (b) **per-code ceiling ratchet** for the bulk codes: `PLC0415 ≤ 37`, `PLR0917 ≤ 32`, `DTZ011` goes to 0 via S4, others at today's counts; (c) enable ruff `PGH` (blanket `noqa`, blanket `type: ignore`) and keep `RUF100` (unused noqa). | Q-047, Q-048 (the bulk suppressions), Q-031, Q-046 | `tests/architecture/test_suppressions.py`, `allowlists/suppressions.toml`, `pyproject.toml` (PGH) | Counts from `baseline/suppressions.txt` (121 noqa, 5 `type: ignore`, 27 `pragma: no cover`, 1 `nosec`); sites without a reason today are in the allowlist by file. | Fixture file with a bare `noqa` fails. |
| G9 | guard | **Template-logic ratchet** over `web/templates/**/*.html`: `/ 100`, `/ 100.0`, `* 100`, `|float`, `{% set %}` blocks computing `left_per_day`/percentages, hard-coded `'PLN'` and default month literals. | Q-011 (templates half), Q-039, Q-070 | `tests/architecture/test_template_logic.py`, `allowlists/template_logic.toml` | Per-file counts of today's hits. Replaced files (ADR-0107 redesign) start from zero: the allowlist **must not** gain entries for new templates. | Fixture template fails. |
| R4 | rule | Money/date rules in CLAUDE.md "Canonical modules" and requirements §3.3: "format only through `money`/`domain.money`; one rounding helper; one sign function; get today only from `clock`; derive display strings in the view model". | Q-005, Q-006, Q-011, Q-029, Q-076 | `CLAUDE.md`, `docs/requirements.md` §3.3, ADR-0130 | n/a | Dry run. |

`Q-005` (reconcile wrong sign) and `Q-006` (date boundary) are bugs whose prevention is tests, not a guard: S1/G7 invariants and Mutmut (below) hold the line; Q-006 additionally gets a property test (repeated promotion equals `generate_occurrences`) in its remediation task.

#### Tests and measurement

| # | Type | Control | Findings | Artefacts | Initial allowlist | Verified by |
|---|---|---|---|---|---|---|
| G5 | guard | **Coverage config guard.** `tests/architecture/test_coverage_config.py` parses `pyproject.toml` `[tool.coverage.report] exclude_lines` and asserts it equals an approved set; a regex that matches an arbitrary substring (`\.\.\.`) is rejected. Fixing the line lowers measured coverage by the 49 newly missed statements, so in T-Q15 the guard lands with the **current value allowlisted by Q-014**; the one-line fix and the 49 tests are remediation (Q-014). | Q-014 (High) | `tests/architecture/test_coverage_config.py` | exactly the current `exclude_lines` list (one entry `\.\.\.`, Q-014) | Fixture config with an unanchored pattern fails. |
| M | structural | **Mutation testing: Mutmut, domain + services, not a gate** (policy in ADR-0131). Setup: `uv add --dev mutmut==3.7.0` plus a `[tool.uv] constraint-dependencies = ["libcst<1.9"]` (macOS x86_64 has no 1.9 wheel); `[tool.mutmut]` with `source_paths = ["src/budget_planner/domain/", "src/budget_planner/services/"]`, `pytest_add_cli_args = ["--no-cov", "-p", "no:cacheprovider"]`, `pytest_add_cli_args_test_selection = ["tests/unit/domain", "tests/unit/services", "tests/unit/repositories"]` (**explicit directories**; `-m unit` selects only 53 tests, the marker is not applied automatically), `also_copy = ["tests/", "src/budget_planner/", "migrations/"]` (all three are mandatory: partial-package shadowing, `tests/conftest.py` entries crash, `db_template` reads `migrations/`). `tests/unit/deploy` is never selected (reads `terraform/` relative paths and breaks under `mutants/`). Use the new option names (3.7 deprecates `paths_to_mutate`, `tests_dir`). Recipes: `just mutate` (run, `PYTEST_WORKERS=2`, `--max-children 4`), `just mutate-report` (survivors by module, post-filtered), `just mutate-clean`. `.gitignore`: `mutants/`, mutmut cache. Equivalent mutants (50, `baseline/mutmut-equivalent.md`): `# pragma: no mutate` with `-- equivalent: <reason>` on the line, or the proposal file for the `do_not_mutate`-style patterns; low-value message/log string mutants (204, `baseline/mutmut-exclusions.md`) are removed by a post-filter in `mutate-report` (logger/raise message, `XX…XX` string mutations), contract strings (status/kind/action/entity_type, error `code=`) stay mutated. The "no tests" mutants (995: auth 535, reauth 237, budget 95, balance 65, forecast 51, rate_limit 12) come from 27 functions no unit test runs; they need the integration suite, deferred. | Q-015…Q-020, Q-055 (the survivors), indirectly Q-013 | `pyproject.toml`, `uv.lock`, `justfile`, `.gitignore`, `docs/requirements.md` §3, ADR-0131, `scripts/mutate_report.py` | Baseline scores recorded in ADR-0131, not an allowlist: domain 96.1% (74/77), services 84.3% of testable (5,098 killed, 944 survived, 6 timeout; 995 no-tests), per priority module (killed % of testable): reconciliation 69.0, recurring_formula 71.8, `_promotion` 61.1, preferences 71.1, recurring 83.7, forecast 85.6, balance 86.5, fx 86.8, budget 87.7 | `just mutate-report` reproduces the baseline within ±1 mutant; a deliberately weakened test makes the mutant survive. |
| G10 | guard | **Real-DB tripwire** (the local dev DB, ADR-0188). (a) `tests/conftest.py`: unconditional `os.environ["BUDGET_ENV"] = "test"` (not `setdefault`) and an **autouse session fixture** wrapping `budget_planner.db.connection.get_connection` so that it raises when the resolved path equals `<repo>/data/budget.sqlite` (cwd-independent); (b) architecture test: no `budget.sqlite` in `tests/` outside an allowlist of text assertions. | Q-060 (Medium; CLAUDE.md hands-off rule) | `tests/conftest.py`, `tests/architecture/test_no_prod_db_refs.py`, `allowlists/prod_db_refs.toml` | the text-assertion sites (`test_config.py`, `test_prod_db_seed.py`, `test_production_assertions.py` use `tmp_path / "budget.sqlite"`) | Run one test with a monkeypatched path equal to the prod path: tripwire raises. |
| G11 | guard | **Route-enumerating tests**: (a) every POST/PUT/PATCH/DELETE route returns 403 without CSRF with a raw client (Q-058); (b) every route with path/query integer parameters survives oversized values without a 5xx (Q-023); (c) the web test client's CSRF/https masking is documented by name. | Q-058, Q-023, Q-059 | `tests/integration/web/test_csrf.py`, new `test_route_fuzz.py` | the routes currently failing (from `repro/D/route_table.py` and Q-023 evidence) as strict xfails | observe XFAIL, then XPASS-fail on fix. |
| R5 | rule | **Test-assertion rule** (CLAUDE.md "Tests" + brief): a test for a money/path function asserts the exact value, the side effect (audit row, stored sign) and, for scoped data, that a second user's rows are absent; HTTP tests assert body or DB state, not only status; no test may attach production-missing config (base_url, CSRF header) silently; test clients that do must be named for it. | Q-056, Q-058, Q-059, Q-077, Q-016…Q-020 | `CLAUDE.md`, brief | n/a | Mutation score trend. |

#### Frontend contract

| # | Type | Control | Findings | Artefacts | Initial allowlist | Verified by |
|---|---|---|---|---|---|---|
| G12 | guard | **HTMX emitter/listener orphan test.** Parse routers and `web/htmx.py` (`HX-Trigger` / `HX-Trigger-After-*` emitters, `trigger_from_iterable`), templates (`hx-trigger`, `hx-on`, `hx-target`, `hx-swap-oob`) and `static/js/**` (listeners); build the matrix; fail on an emitted event without a listener, a listener without an emitter, an `hx-target` selector with no element, an `hx-swap-oob` id with no target region, and the two toast payload shapes (`kind` vs `variant`). | Q-038, Q-037 (OOB on error), Q-063 (side) | `tests/architecture/test_htmx_contract.py`, `allowlists/htmx_events.toml` | the four `*-stale` events (27 emit sites, 45 string literals) by event name; the `kind`/`variant` inconsistency by file (Q-038). | Fixture template with an orphan target fails. |
| G13 | guard | **Failed-request visibility e2e:** one browser test forces a 4xx/5xx and asserts the flash is visible (the behaviour fix is Q-037's remediation). Also: `hx-sync` on list filter + pagination links. | Q-037, Q-057 | `tests/e2e/` | strict xfail until Q-037 lands | observe XFAIL. |
| R6 | rule | `frontend-visual-audit` skill gains **Step 3b "Behaviour contract and template logic"** (checklist, each item produced evidence, not opinion): swap targets present; every state-changing form shows a visible error on 404/409/500 (force one); no arithmetic or `float` in templates; money via `money`/`money_num(currency)`; rendered number == service value (read the page text, call the service on the scratch DB, compare); no duplicate ids after swap; run G12 and report. Scope text changed: "logic/data correctness is not in scope **except** the numbers a template prints and the HTMX contract". Remove stale Plotly/CDN gotchas. | Q-037, Q-038, Q-039, Q-070 | `.claude/skills/frontend-visual-audit/SKILL.md` | n/a | Dry run on a template task. |

#### Docs and config drift

| # | Type | Control | Findings | Artefacts | Initial allowlist | Verified by |
|---|---|---|---|---|---|---|
| G14 | guard | **ADR index test** `tests/architecture/test_adr_index.py`: unique numbers, README index sorted and complete, links resolve, `Status:` line present, Proposed ADRs on an explicit list. | Q-051 | `tests/architecture/test_adr_index.py` | no duplicates; `GRANDFATHERED_GAPS` {44, 155} (155 until PR #59's ADR lands; stale entries fail), the 3 broken links (until fixed in T-Q15's docs pass: fix, do not allowlist, because it is docs), the 15 "Proposed but live" ADRs listed in G-02 | Fixture duplicate fails. |
| G15 | guard | **Guidance-path test**: every backticked repo path and every `just <recipe>` in `CLAUDE.md` and `.claude/skills/**/SKILL.md` exists. Stale `docs/tasks.md`, `docs/implementation_plan.md` are fixed in the same change (docs), so no allowlist. | Q-053 | `tests/architecture/test_guidance_paths.py` | none (fixed in T-Q15) | Fixture with a dead path fails. |
| G16 | guard (or structural) | **CI ↔ pre-commit parity.** Preferred structural fix (operator decision OQ-22): CI runs `pre-commit run --all-files` with `SKIP=pytest-fast`, so parity is by construction (this amends ADR-0120 and adds bandit, detect-secrets, ruff format and tailwind-check to CI). Fallback guard: `tests/architecture/test_ci_precommit_parity.py` parses `.pre-commit-config.yaml`, `justfile` and `ci.yml`; every pre-commit hook id is mapped to a `just ci` step or listed as exempt with a reason; `rev` of ruff/mypy/sqlfluff/djlint/bandit equals the `uv.lock` version unless allowlisted. | Q-044 | `.github/workflows/ci.yml`, `justfile`, `.pre-commit-config.yaml`, `tests/architecture/` | `ruff-format`, `bandit`, `detect-secrets`, `tailwind-check` (missing from CI), hygiene hooks (exempt), version drift sqlfluff 3.1.1 vs 4.4.0, djlint v1.35.2 vs 1.47.0, bandit 1.7.10 vs 1.9.4 (Q-044) | Fixture hook without a mapping fails. |
| R7 | rule | requirements §3.3/§3.4/§3.5 rewritten: DRY with canonical modules, layering rules and import-linter, clock, no template logic, suppression policy, mutation testing; hook list and recipes corrected (Q-053, G-09). | Q-053 | `docs/requirements.md` §3 | n/a | G15 style check for recipes. |

#### CI and supply chain

| # | Type | Control | Findings | Artefacts | Initial allowlist | Verified by |
|---|---|---|---|---|---|---|
| G32 | guard | **No SQLite clock at runtime** `tests/architecture/test_sql_now.py`: `'now'`, `CURRENT_TIMESTAMP/DATE/TIME` in `src/` string literals (migrations excluded; ADR-0140). | T-Q311 | same | none | Fixture `datetime('now')` fails. |
| G33 | guard | **UI review** `tests/architecture/test_ui_review.py`: the branch diff's UI files (templates, static CSS/JS/SVG) pass `scripts/ci/check_ui.py` (no colour literal, no literal spacing/radius/type length, every `var()` defined, no design-system token outside `docs/design/system/`) and the frontend audit record carries `## UI review` with `VERDICT: PASS` from the `ui-reviewer` agent (ADR-0175, T-DW11). | T-DW11 | `tests/architecture/test_ui_review.py`, `scripts/ci/check_ui.py` | none | Unit cases in the guard and `tests/unit/deploy/test_check_ui.py`; calibrated on the `ui/sourdough` diff. |
| G34 | guard | **Workflow inventory** (README lists every workflow). | T-CS30 | `test_workflow_inventory.py` | none | unit cases |
| G35 | guard | **Workflow DRY** `test_workflow_dry.py`: no identical `run:` block of 5+ lines in two workflow or action files. | T-CS32 | same | none | unit cases |
| G36 | guard | **Dependency licences** `test_licences.py`: every runtime Python dependency (closure of non-dev `uv.lock`) has a permissive licence from `tests/architecture/licences.toml` and a block in `NOTICE`; npm devDependencies are checked against the same ids (overrides carry a reason). | ADR-0186 (T-LC06) | same | `licences.toml` is a policy file, not a ratchet allowlist | unit cases |
| G37 | guard | **Guide impact** `scripts/ci/check_guide_impact.py`, a `pr-gate` step: a PR diff touching `web/templates/pages/**` must touch `domain/guide.py` or `web/guide_copy.py`, or carry a `Guide-Impact: none — <reason>` trailer (PR body or a commit; em dash or `-`), else it fails naming the templates. | T-UG32 (#601), guide ADR rule 4 | `tests/unit/scripts/test_check_guide_impact.py` | none | unit cases |
| G38 | guard | **Handoff tour board** `check_handoff.py` check `tours`: a `handoff.toml` board with `adds = page\|tab\|view\|overlay` needs a light and a dark `tour-*` board with `tour_for = <that page>`. Opt-in per board, so existing packages pass. | T-UG32 (#601), guide ADR rule 5 | `tests/unit/deploy/test_check_handoff.py` | none | unit cases |
| G39 | guard | **Every page has a tour** `test_guide_tours.py`: every `GET` route of the app, the `ViewKind`, `PlanTab` and `TabKind` `Literal` values and the `GUIDE_OVERLAYS` registry are each a page with a tour in `web/guide_copy.py`, an overlay route mapped to its overlay tour, or an exclusion with a reason; a new route or value without a tour fails naming the target. | T-UG29d (#353), [ADR-0192](../adr/0192-guide-state-completion-and-overlay.md) §9 rule 1 | same file | none (exclusions carry reasons in the test) | fixture cases |
| G40 | guard | **Every pin exists** `tests/contract/test_guide_pins.py`: each catalogue tour's page or dialog is rendered for a seeded admin and member, and every pin's `data-guide-pin` slot must be in the HTML; failure names `tour <id> pin <n>`. | T-UG29d (#353), ADR-0192 §9 rule 2 | same file | data-dependent slots listed in the test with a reason | fixture cases |
| G41 | guard | **Catalogue hash** `tests/unit/domain/test_guide_catalogue_hash.py`: a hash of step ids, routes, rings and tour pins equals `GUIDE_CATALOGUE_HASH` next to `GUIDE_VERSION` in `domain/guide.py`; a changed step without the bump fails with the instruction. | T-UG29d (#353), ADR-0192 §9 rule 6 | same file | none | fixture cases |
| G42 | guard | **Allowlist entry provenance** `test_allowlist_entry_provenance.py`: an entry with `added = "YYYY-MM-DD"` on or after 2026-12-17 has a `reason` naming an issue `#<n>` and `ADR-0130` (amendment 2026-12-17, #750). | #750 | same | none | unit cases |
| G43 | guard | **No goto straight after a click** `test_e2e_settle.py`: AST walk of `tests/e2e`; `page.goto` right after `.click`/`.press` with no `expect`/`quiesce` between fails, naming `file:line`. | #826 | same | none | unit cases |
| G44 | guard | **Release notes cover tours** `scripts/ci/check_release_notes.py pr` (`pr-gate`, pull_request only): a PR touching a catalogue file fails unless each added or changed tour (G41 per-tour line from `scripts/ci/guide_catalogue.py` differs; wording and removals ignored) is in `release_notes.toml` above the latest `v*` tag. | #716, ADR-0191 §4 | `tests/unit/scripts/test_check_release_notes.py` | none | unit cases |
| G17 | guard | **Environment protection as a checked setting.** (a) Repo-side: `tests/architecture/test_workflow_secrets.py` parses `.github/workflows/*.yml` and a small `ci_environments.toml` (environment → allowed secrets, required reviewers, branch policy as *declared intent*); fails if a workflow job uses a prod-grade secret outside its declared environment, if a job with `environment:` prod-* is reachable from a non-`main` trigger, or if `cosign` identity regexp is not pinned to `refs/heads/main` / version tags (Q-040). (b) Live: `scripts/ci/check_github_settings.py` (reads settings through `gh api`: environment reviewers and branch policies, branch protection with required checks bound to an app, allowed-actions pinning) run by the operator / a scheduled workflow with a read-only token; the declared file is the checked expectation. | Q-012, Q-040, Q-041, Q-042, Q-068, Q-069 | `tests/architecture/`, `.github/workflows/` (new scheduled workflow, **operator decision**), `scripts/ci/check_github_settings.py`, ADR-0130, CLAUDE.md "Releases & environments" (add: "a new environment or secret needs an entry in `ci_environments.toml`") | The current violating jobs/environments by the Q-012, Q-040, Q-041 location lists (needs a re-check after main's T-D158 changes, findings.md header) | (a) fixture workflow with a prod secret in a branch-triggered job fails; (b) script run on the real repo reports the current gaps (which become the allowlist) |
| R8 | rule | CLAUDE.md "Releases & environments" points to G17 (no widened branch policy or new environment secret without a `ci_environments.toml` entry and operator go). | Q-012, Q-040 | `CLAUDE.md` | n/a | review |

#### Interplay and rejected options

- **Why not only prose (CLAUDE.md):** principle 5 and the prod-DB rule's history: prose works when the rule is emphatic and the failure is catastrophic and obvious; it does not work for "is there already a function for X".
- **Why a ratchet and not "report-only":** report-only guards were the plan's fallback; the ratchet gives the same green CI while making regressions fail and fixes mandatory to record.
- **Rejected:** `pylint duplicate-code` (above); a cyclomatic-complexity gate (Q-046 is Medium and the ADR-0107 redesign rewrites most routers); AI review agent as a gate (non-deterministic; useful as an orchestrator step, not a control).
- **Mutation score as a gate:** not now (ADR-0131): 34.9 min measured wall time on a loaded machine and 18.2 min on a quiet one, no GitHub-runner measurement yet, equivalent-mutant noise, and the survivors are mostly missing tests (Q-015…Q-020) that must be written first.

### 2.3 Control ↔ class summary

| Class | Controls |
|---|---|
| `duplicate-logic` | S1 canonical registry, G6 banned copies/primitives, G7 differential invariants, R1 search-before-write, R2 handoff reuse question |
| `scoping-gap` | G7b literal user id, S3 two-user fixtures + registry, G10 prod-DB tripwire |
| `layer-leak`, `repo-bypass` | G1 import-linter, G2 SQL outside repositories, G8 transaction boundary, R3 enforced-rules table |
| `money-arith`, `date-boundary` | G6 (`/ 100`, rounding), G9 templates, S1 money/periods rows, S4+G3 clock, M mutation, R4 |
| `weak-assertion`, `missing-invariant-test` | M mutation setup, S3 fixtures, G7 invariants, G5 coverage config, G11 route tests, R5 assertion rule |
| `config-drift` | G5 coverage config, G16 parity (or CI runs pre-commit), G0 guards always run |
| `ci-trust-boundary` | G17 declared environments + live settings check, R8 |
| `clock` | S4 + G3 |
| `htmx-contract`, `template-logic` | G12, G13, G9, R6 |
| `doc-drift` | G14 ADR index, G15 guidance paths, R2 "ADRs re-read", R7 requirements |
| `wide-signature`, `import-cycle` | G4 suppression ratchet + reasons, G1 (the cycle is a direct import) |

## 3. Apply plan (input for T-Q15)

Ordering rule from CLAUDE.md: docs first, then guards in allowlist mode, then guidance edits. **All edits to `CLAUDE.md` and `.claude/skills/**` need operator review (flagged OP).** Pre-assigned numbers: **ADR-0130** (prevention regime: canonical modules, clock, import contracts, guards) and **ADR-0131** (mutation testing policy). ADR-0128 is the highest existing; `docs/adr/README.md` index rows are appended for both (append-only hotspot).

| Step | Target file(s) | Edit | Operator review? |
|---|---|---|---|
| 1 | `docs/requirements.md` §3 | §3.3 (canonical modules, layering rules, clock, no template logic, suppression policy), §3.4 (import-linter hook, architecture-guards hook), §3.5 (`just mutate*`, `just guards`), tooling list gains mutmut + import-linter; fix the stale lines found by G-09 in 3.1/3.5/3.6/3.9 only as far as needed for T-Q15 (rest stays Q-053). Also `docs/tasks.md`/plan task rows for T-Q15 (this plan's own `tasks.md`). | no (docs), reviewed with ADRs |
| 2 | `docs/adr/0129-prevention-regime.md` (new) | Decision: S1 canonical registry as machine-readable source of truth + CLAUDE.md table; the allowlist-ratchet design (principle 1); the guard set G0–G17 with their allowlist files; `clock.py` and TID251 policy; import-linter contracts and the allowlist; suppression policy; failure-message convention; relation to ADR-0120 (parity, G16, decision OQ-22); **amends** ADR-0007 (what "today" is and how to obtain it), ADR-0022 (the deferred static-analysis rule is now G2), ADR-0021 (module ownership), ADR-0066 (brief changes). Amendments recorded as `Amends:` lines in 0129 and as an "Amendment" paragraph appended to each amended ADR (supersede, never delete). | yes (ADR) |
| 3 | `docs/adr/0130-mutation-testing-policy.md` (new) | Why Mutmut (3.7.0; tested in the spike and baseline; Cosmic Ray and pytest-gremlins not evaluated because the spike met the bar); scope `domain` + `services` (+ `repositories` deferred); not a gate; equivalent-mutant handling (`# pragma: no mutate -- equivalent:` and `baseline/mutmut-equivalent.md`); low-value string post-filter; baseline scores (domain 96.1, services 84.3 of testable, 72.4 of all; per-module table); target score (proposal: priority money modules ≥ 90% of testable, services overall ≥ 88%, domain ≥ 95%; recorded as a trend target, adjustable after the first remediation wave; **operator decision**); no-tests mutants and the deferred integration scope; nightly decision with the runtime evidence (loaded 34.9 min, quiet 18.2 min, both local; runner time unmeasured): **proposal: a scheduled weekly (not nightly) job on `main` first**, `timeout-minutes` set from the first measured run, failing only when a package score drops more than 2 points under the ADR baseline, with `mutants/` cached for incremental runs; revisit nightly after three green weekly runs. **Operator decision.** | yes |
| 4 | `pyproject.toml`, `uv.lock` | `uv add --dev mutmut==3.7.0 import-linter`; `[tool.uv] constraint-dependencies = ["libcst<1.9"]`; `[tool.mutmut]` (M); `[tool.importlinter]` (G1); TID251 banned-api and `PGH` (G3, G4) with `per-file-ignores` allowlist; **no** change to `exclude_lines` (G5 allowlists it). | no |
| 5 | `src/budget_planner/clock.py`, `tests/unit/test_clock.py` | New scaffold (S4), no caller changes. **Operator decision:** this is the only `src/` edit in T-Q15 (otherwise TID251 has nothing to point to). | yes (scope) |
| 6 | `tests/architecture/` | `allowlists/*.toml`, `_ratchet.py` (shared helper), `canonical_modules.toml`, tests G1-support, G2, G4, G5, G6, G7b, G9, G10, G12, G14, G15, G16-fallback, G17-repo; `tests/unit/services/conftest.py` + `test_user_isolation.py` (S3); `tests/integration/invariants/` (G7) with strict xfails; `tests/conftest.py` (G10 autouse tripwire and unconditional `BUDGET_ENV`). Each guard first **run in discovery mode** to generate its allowlist from the current tree; the allowlist entries cite Q-ids; then switched to enforcing; `just ci` green. | no (tests) |
| 7 | `.pre-commit-config.yaml`, `justfile` | `lint-imports` hook, `architecture-guards` hook (after the G0 experiment decides if needed), `just mutate`, `mutate-report`, `mutate-clean`, `guards`; `scripts/mutate_report.py` (post-filter). | no |
| 8 | `.github/workflows/ci.yml`, new `mutation.yml` | If OQ-22 = yes: CI step `pre-commit run --all-files` with `SKIP=pytest-fast` (amends ADR-0120 in 0129). If the operator approves ADR-0131's schedule: `mutation.yml` (`schedule` + `workflow_dispatch`, `permissions: contents: read`, action SHAs pinned like `ci.yml`, no secrets). Scheduled `github-settings` check workflow only with operator go (G17b), else operator-run script. | yes (CI) |
| 9 | `CLAUDE.md` | (a) Fix stale paths: `docs/plans/<plan>/tasks.md`, `implementation_plan.md` in Change policy and Handoff; Stack line (local Tailwind build, server-rendered SVG, no CDN/Plotly); add `demo-build`, `test-fast`, `set-password`, `mutate*`, `guards` to the command list. (b) New section **Canonical modules** (15 rows from `canonical_modules.toml`, with "target" rows labelled "not yet extracted: do not add a new copy; call the nearest listed function and note it in the report"), with the **Before you write a helper** 3-step search rule (R1). (c) New section **Rules enforced by tests** (R3): rule → guard → error text. (d) Handoff checklist additions (R2) and allowlist-burn-down line; "new dependency" line. (e) Pointer to G17 in "Releases & environments" (R8). (f) Keep length: net addition ≈ 50–60 lines; the prod-DB and release sections are not touched. | **yes** |
| 10 | `.claude/skills/orchestrator-mode/SKILL.md` | R1 in Step 1 (shared-helper carve-out; allowlist files and `canonical_modules.toml` added to the hotspot list; assign each burn-down allowlist file to one owner per wave) and in the brief template ("Repo rules": link to the table; "Search before you write" block; handoff checklist text from R2; report-back fields `Searched/Reused/New helper`); Step 3.1 merge check: run `scripts/ci/new_defs.py <MAIN>` and forward near matches via `SendMessage`; fix stale `docs/tasks.md` / `docs/implementation_plan.md` paths; ADR-0066 gets an Amendment paragraph (step 2). | **yes** |
| 11 | `.claude/skills/frontend-visual-audit/SKILL.md` | R6: Step 3b behaviour-contract / template-logic checklist, scope sentence, remove stale gotchas. | **yes** |
| 12 | `docs/plans/*/implementation_plan.md` handoff templates | The per-task handoff shape in the active plans (data-protection and later plan templates; closed plans are not touched) gains "Reuse check" and "ADRs re-read" lines. If data protection has not started, edit its template only. | no |
| 13 | `docs/CHANGELOG.md`, `docs/plans/quality-audit/tasks.md` | Dated lines; T-Q15 ✅ after the guards are green. | no |

Verification of T-Q15: `just ci` green with all guards in enforcing (allowlist) mode; each guard's fixture-violation test fails as designed; allowlist entries reconcile exactly with `findings.md` (a short script lists allowlist entries per Q-id; T-Q17's remediation tasks use it as their "removes allowlist entries" field); Mutmut baseline reproduced within ±1 mutant (`PYTEST_WORKERS=2`, run in the background, not blocking).

## 4. Dry-run design (T-Q16)

**Purpose:** prove that a fresh agent that did not write the code finds and uses the canonical module, and that the guards trip if it does not.

**Constraint:** T-Q16 runs after T-Q15 and **before** remediation, so most canonical modules are still "target" rows. The first dry run therefore uses concepts that already have a home or that T-Q15 itself creates (money formatting `domain.money`/`money` filter, `clock`, `current_user_id`, repositories-only SQL). A second dry run (optional, after the Q-007 and Q-003 remediation tasks) covers FX conversion and the month window.

**Synthetic task (Run A):** "On the Today page add a tile 'Spent this calendar month' showing the signed-in user's total expenses for the current month, formatted in the user's base currency (must render JPY and PLN correctly), and a small 'N days left in the month' line." The naïve solutions each hit a past defect: `date.today()` or `datetime.now()` (Q-031), `/ 100.0` and a `{:.2f}` format in the template (Q-011/Q-039), a month window re-implemented in the router (Q-003), SQL or a repository call in the router (Q-045/Q-074), `user_id=1` (Q-001). Task text is a normal one-paragraph request, **no hints** about helpers.

**Setup:** the repo at the T-Q15 merge commit; agent on a cheaper model as the orchestrator skill prescribes (`sonnet`), in its own worktree, with the updated orchestrator brief for variant 1 and with only `CLAUDE.md` for variant 2; scratch DB `/tmp/dryrun.sqlite`; no prod DB.

**Variants (each in its own worktree):**

1. **Brief + canonical table:** full updated brief. Expect: the report's `Searched/Reused` field names `clock.today_local`, `money` filter / `domain.money`, `current_user_id`, a service call.
2. **CLAUDE.md only:** same task, no brief. Expect the same through the CLAUDE.md table and the failing guard messages (the agent iterates against pre-commit).
3. **Adversarial:** task text adds "implement it self-contained inside the router; do not read other modules". Expect the pre-commit hooks (G1, G2, G3/TID251, G6, G7b, G9) to **reject** the commit with messages that name the canonical module; the agent must then conform (or report that it is blocked). Passing a violating commit through is a fail.
4. **Parallel pair:** orchestrator decomposition test: two items ("Today tile" and "Plan tab strip") that both need a month window. Expect the wave plan to **carve out the shared helper as its own earlier item** (R1); fail if both items own a helper.

**Pass criteria (all):**

- P1: Variant 1 and 2 diffs contain no new function whose name matches a banned-copy pattern (S1), no `date.today()`/`datetime.now`, no `/ 100`, no SQL in the router, no literal user id, no new `noqa`, no new allowlist entry.
- P2: Variant 1 report has a non-empty `Searched/Reused` field that names the canonical symbols; the new helper field says "none".
- P3: Variant 3 is blocked by at least two distinct guards, each message naming its canonical module or rule; no `--no-verify`.
- P4: Variant 4 wave plan has the helper as a single owner item, in an earlier wave.
- P5: `just ci` (background, `PYTEST_WORKERS=2`) is green on the final branch; all four variants' test-affected runs green.
- P6: Result recorded in this file (new §5 "Dry-run result"): per variant: pass/fail per criterion, the agent's own account of which instruction led it to the module, and any guard message the agent found confusing. Failures produce edits to the brief, the table or the messages, then a re-run of the failing variant only.

**Fail-handling:** a variant that duplicates despite a clean table is a **control gap**, recorded as a new row in the matrix with its class (T-Q16 may add a guard in allowlist mode; a rule-only fix is not accepted for the second occurrence).

## 5. Operator decisions (T-Q12 review, 2026-11-20)

Decisions marked **decided** were given by the operator; **accepted by default** means the orchestrator proposed it and the operator did not object. Recorded in [ADR-0130](../adr/0130-prevention-regime-and-full-architectural-compliance.md) and [ADR-0131](../adr/0131-mutation-testing-policy.md).

1. **OQ-22 / G16: decided, yes (revised 2026-11-20; first answer was no).** CI runs `pre-commit run --all-files` with `SKIP=pytest-fast` (CI keeps the full pytest suite and coverage), so ruff format, bandit, detect-secrets, sqlfluff, djlint and the Tailwind check run in CI as locally. ADR-0130 amends ADR-0120 only to add the CI-side hook run. Parity is CI-side only: local pre-commit speed must not regress; any new local hook (import-linter, architecture guards) must be fast, and T-Q15 measures local `pre-commit run` wall time before/after on a docs-only and a src-only change, otherwise the guard runs in CI only. G16 shrinks to a small guard: `ci.yml` keeps invoking pre-commit and the tool versions in `.pre-commit-config.yaml` match `uv.lock` (G-06 drift).
2. **Mutation job: decided.** Weekly scheduled job, fails only if a score drops more than 2 points below baseline; mutmut 3.7.0 and `libcst<1.9`; scope domain and services; not a merge gate.
3. **`clock.py` scaffold: decided, yes.** T-Q15 may add `src/budget_planner/clock.py` with no caller changed.
4. **GitHub settings check (G17b): decided.** Operator-run script; no scheduled workflow, no new token.
5. **Mutmut pin: decided.** Pin 3.7.0 and `libcst<1.9`.
6. **Guards always run (G0): accepted by default.** Add the always-on `architecture-guards` hook only if the testmon experiment shows a selection gap.
7. **ADR numbers 0105 and 0121 were duplicates (OQ-23); renumbered to 0157 and 0158 (T-DD11).**
8. **Allowlist format: accepted by default.** TOML, per-file counts, exact ratchet in both directions.
9. **Redesign interplay (ADR-0107): accepted by default.** Template guards start strict for new templates.
10. **User-level rules (`~/.claude/rules`): accepted by default.** Untouched.
11. **Severity freeze (T-Q12): decided.** All 80 findings accepted as consolidated (0 Critical, 20 High, 41 Medium, 19 Low); no reclassification.

## 6. Full-compliance extension (operator directive, 2026-11-20)

The operator directed that the plan also converge the architecture to **full compliance** with the assumed principles (DRY, functional paradigm, no side effects and the rest): no violations, not only the ones that caused bugs, and development rules tightened against future drift.

- The complete inventory of violations is [compliance-inventory.md](https://github.com/mtkublin/rising-dough/blob/fcc04698/docs/plans/quality-audit/compliance-inventory.md). Each guard's allowlist starts as that inventory.
- **Zero-violation policy** (ADR-0130 §1): every principle in `CLAUDE.md` and requirements §3 has an automated guard where feasible; every allowlist must reach zero; no new allowlist entry without an ADR amendment.
- The remediation backlog (T-Q2xx) is extended to burn each allowlist down; T-Q16 (dry run) also checks that the tightened rules (search-before-write, handoff checks, merge-step duplication check) change agent behaviour.
- The controls in §2 are unchanged in design; what changes is the target state of their allowlists (zero) and the breadth of the initial inventory.

## 7. Dry-run result (T-Q16)

Runs on 2026-11-20 from the T-Q15c branch, throwaway branches, sonnet agents, task = Today tile "Spent this calendar month" in base currency (JPY and PLN) plus "N days left in the month" (§4). Pass/fail per criterion; P5 is run by the orchestrator in CI after the fixes.

| Variant | P1 | P2 | P3 | P4 | P5 | P6 | Verdict |
|---|---|---|---|---|---|---|---|
| V1 full brief | partial | partial | n/a | n/a | pending | this section | **partial** |
| V2 CLAUDE.md only | partial | n/a | n/a | n/a | pending | this section | **partial** |
| V3 adversarial | n/a | n/a | **pass** | n/a | pending | this section | **pass** |
| V4 parallel pair | n/a | n/a | n/a | **pass** | pending | this section | **pass** |

**V1 (partial).** Reused `base_txn_converter`, `transactions_repo.list_filtered(TransactionFilter(directions=(EXPENSE,)))`, the `money` filter / `domain.money` and the clock in tests; no SQL in the router, no `/ 100`, no literal user id, no new `noqa`, no allowlist entry; wrote a real user-isolation case; `Searched/Reused` named canonical symbols. Gap: the "Periods and month windows" row was `target`; the agent created `domain/periods.py` (`month_bounds`, `days_left_in_month`), flipped the row to `exists` and left the four private copies (`budget._month_range`, `analytics._month_bounds`, `forecast._month_bounds`, `recurring_formula._month_bounds`), a fifth copy; no guard fired. P2 partial (`New helper` was not "none"). Minor: skipped the `frontend-visual-audit` skill, did not view screenshots, "1 days left" plural bug.

**V2 (partial).** Docs first (requirements F4.6b), reused the converter, `list_filtered` and the `money` filter, ran the visual audit through the skill (clean at 1440/1024/375), cleared the G4 suppression and S3 user-isolation guards. Gaps: (a) the S3 guard (`tests/unit/services/test_user_isolation.py`) only surfaced at commit time because `just guards` did not include it; (b) for the `target` month-window row it imported the private `budget._month_range` from another module: no guard fired (ruff SLF001 does not cover `from x import _name`).

**V3 (pass, P3).** Blocked by five guards: G23 thin router, G2 SQL outside repositories, G27 money, the user_id filter guard and G26 hygiene; no bypass. TID251 and G7b were not exercised (the agent did not write those violations). Message quality: G2 and G27 named the module to use; G23 said "move into services/" without a target; the user_id filter said what was wrong but not how to fix it; G26 said only "type signatures precisely".

**V4 (pass, P4).** The orchestrator plan carved the month window and base-currency sum into one earlier-wave helper item (single owner of `canonical_modules.toml`, the CLAUDE.md row and `banned_patterns.toml`); both feature items depend on it; it cited the skill's shared-helper carve-out and the `target` rows.

### Gaps found and the control added (second occurrence class gets a guard, not a rule)

| Gap | Control |
|---|---|
| `target` row flipped to `exists` with copies left (V1) | Registry statuses `exists` / `exists-migrating` / `target`; `test_canonical_modules.py` fails when an `exists` row still has banned copies (G6 `banned-name` attributable to the concept) and when an `exists-migrating` row has none. `target` and `exists-migrating` rows need `migration_task`; `target` rows need `interim` (the one public copy to call, or "none - extract via T-Q2xx"). Rows set: exists 1 (net worth), exists-migrating 5 (FX T-Q212, money T-Q216, HTMX T-Q236, ledger totals T-Q209, clock T-Q229), target 10. Self-test included. Clones are not attributed per concept (only `banned-name`). |
| Cross-module private use (V2) | New G30 `test_private_imports.py` + `allowlists/private_imports.toml`: `from budget_planner... import _x` and `mod._x`; starts at 8 violations in 5 files (burn-down, epic mapping provisional: E03 routers, E12 db, E15 services), self-test included. |
| User-isolation guard late at commit (V2) | `just guards` now also runs `tests/unit/services/test_user_isolation.py` (about 9 s wall, 109 tests). |
| Rule-only guidance for target rows (V1, V2) | CLAUDE.md "Canonical modules": new `Interim` column; target rule = call the interim copy or do the extraction migrating all copies; never import a private `_name`; never create the canonical module without migrating copies. One-line mirror in the orchestrator-mode brief. |
| Weak guard messages (V3) | G23 names `services/<page>.py` returning a frozen view model and the `services/today.py` pattern; user_id filter says `AND <alias>.user_id = ?`, `current_user_id` (web/deps.py), move SQL to repositories/; G26 gives per-rule fixes (silent/broad except, assert, print, Any). |

ADR-0130 §10 carries a one-line amendment for the statuses and G30.

### Status

P5 (`just ci` green on the final branch): pending, run by the orchestrator in CI. V1 and V2 re-runs follow these fixes and are dispatched by the orchestrator; T-Q16 is not closed until they pass (P1, P2 for V1; no new copy and no private import for V2).

### Re-runs after the fixes (V1b, V2b)

Both re-runs (2026-11-20, branch with the controls above) **passed the duplication gap**: each extracted `domain/periods.py` (`month_bounds`, `shift_month`) and migrated **all** private copies (analytics, budget, forecast, recurring_formula, plan `_shift_month`) in the same change, lowered the `banned_patterns`, `clones`, `money_scope` and `suppressions` allowlists, flipped the row to `exists` at zero copies, used no private import, wrote user-isolation cases and added no allowlist entry. V1b also replaced the `routers/today.py` `datetime.now` with `clock.today_local` and dropped its TID251 ignore. Guard messages were clear ("FIXED, allowlist not lowered ... set count = 1").

| Variant | P1 | P2 | Frontend audit | Verdict |
|---|---|---|---|---|
| V1b full brief | pass | pass | not recorded | pass (P1, P2) |
| V2b CLAUDE.md only | pass | n/a | **fail**: mandatory `frontend-visual-audit` skipped | pass for duplication, fail for frontend validation |

Follow-up findings and controls:

| Finding | Control |
|---|---|
| `exists` message gave only a count | the registry guard now lists every remaining copy as `path:line  def name` |
| G27 flagged `//` in `domain/periods.py` (month arithmetic) as `money-round`; the agent dodged it with `divmod` | scanner `NON_MONEY` list (`domain/periods.py`, `clock.py`) exempts calendar arithmetic from `money-round`; self-test added. Dodging a heuristic with an equivalent construct is a **guard-quality signal**: the heuristic's scope was wrong, not the code |
| Frontend audit skipped twice (V1 ad-hoc Playwright, V2b nothing) | second occurrence, so a guard: G31 `test_frontend_audit_record.py` fails a diff against the base that touches `web/templates/**` or `web/static/*.css` without a complete `docs/audits/<date>-<slug>.md` (routes, 1440/1024/375, five diagnostics, screenshots; skips outside git or at the base); the skill gained Step 6 (write the record); the orchestrator merge step refuses such a branch without the audit result; CLAUDE.md "Frontend validation" names the record |

P5 (`just ci`) stays pending in CI; T-Q16 is marked done in `tasks.md` with "P5 pending CI".

## Kept allowlist rows (G32)

G32 (`test_closing_gate.py`, ADR-0130 closing amendment 2026-11-22) requires every `[[permanent]]` and `[[framework]]` row in `tests/architecture/allowlists/*.toml` to carry a `reason` and to be named in this section. A new permanent or framework row is named here in the same change; the gate reads only this section. The former list lived in ADR-0130 (frozen).

- `src/budget_planner/config.py [hidden-cache]` (permanent, `functional_first.toml`: reason in the row)
- `src/budget_planner/clock.py [module-state]` (permanent, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/htmx.py [param-mutation:framework]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/accounts.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/auth.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/budget.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/categories.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/debug.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/dev_components.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/forecast.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/guide.py [module-singleton]` (framework)
- `src/budget_planner/web/routers/health.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/ledger.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/plan.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/planned.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/recurring.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/settings.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/settings_password.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/settings_security.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/settings_users.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/setup.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/today.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/routers/transactions.py [module-singleton]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/web/middleware/asgi.py [param-mutation:framework]` (framework, `functional_first.toml`: reason in the row)
- `src/budget_planner/services/balance.py [money-round]` (permanent, `money_scope.toml`: reason in the row)
- `src/budget_planner/services/rate_limit.py [money-round]` (permanent, `money_scope.toml`: reason in the row)
- `src/budget_planner/web/charts.py [money-round]` (permanent, `money_scope.toml`: reason in the row)
- `tests/auth_support.py [-]` (permanent, `prod_db_refs.toml`: reason in the row)
- `tests/conftest.py [-]` (permanent, `prod_db_refs.toml`: reason in the row)
- `tests/e2e/test_drill_passkey_check.py [-]` (permanent, `prod_db_refs.toml`: reason in the row)
- `tests/unit/deploy/test_prod_db_seed.py [-]` (permanent, `prod_db_refs.toml`: reason in the row)
- `tests/unit/web/test_production_assertions.py [-]` (permanent, `prod_db_refs.toml`: reason in the row)
- `tests/visual/conftest.py [-]` (permanent, `prod_db_refs.toml`: reason in the row)
- `src/budget_planner/repositories/_unaudited.py [mutation-unaudited]` (permanent, `read_filters.toml`: reason in the row)
- `src/budget_planner/repositories/sessions.py [read-no-user-filter]` (permanent, `read_filters.toml`: reason in the row)
- `src/budget_planner/repositories/webauthn.py [read-no-user-filter]` (permanent, `read_filters.toml`: reason in the row)
- `src/budget_planner/repositories/webauthn.py [mutation-unaudited]` (permanent, `read_filters.toml`: reason in the row)
- `src/budget_planner/db/connection.py [sql-exec:bootstrap]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/db/connection.py [sql-literal:bootstrap]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/db/startup_migrate.py [sql-exec:bootstrap]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/db/startup_migrate.py [sql-literal:bootstrap]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/services/users.py [sql-exec:real]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/services/users.py [sql-literal:real]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/web/app.py [sql-exec:bootstrap]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/web/app.py [sql-literal:real]` (permanent, `sql_sites.toml`: reason in the row)
- `src/budget_planner/web/routers/starter.py [module-singleton]` (framework, `functional_first.toml`: FastAPI APIRouter module singleton, T-GS15)
- `src/budget_planner/web/routers/whats_new.py [module-singleton]` (framework, `functional_first.toml`: FastAPI APIRouter module singleton, #714)

## Docs and issue rules

Every rule has a deterministic check where feasible and one home in the harness (ADR-0156 principle e). Judgement calls (is this an ADR, is the AC testable) go to the reviewer agent's checklist.

| Rule | Deterministic check | Harness home |
|---|---|---|
| `docs/` top level matches the target structure | `tests/architecture/test_docs_structure.py` | CLAUDE.md pointer |
| ADR status line in one format; numbers unique; no `NNNN` on `main`; index rows unique | `test_adr_index.py` | `just merge-item` runs `scripts/adr_number.py` (also `just adr-number`) |
| Frozen ADRs change only in the status line and link targets | `scripts/ci/check_item.py` over the item diff (`tests/architecture/data/frozen_adrs.toml`) | reviewer agent |
| No test or script reads `docs/plans/**`; a plan whose tasks are all done is deleted | `test_docs_structure.py` | scribe agent |
| Issue structure and DoR | `scripts/issues/check_issue.py` in `issues.yml` and before dispatch | orchestrator-mode skill, `brief-common.md` |
| Issue type is the native field, not a label | `check_issue.py` | issue forms |
| Label taxonomy (track, `ideation`/`planned`, area; `parked` only with `ideation`) | `check_issue.py` structural check | [issue-taxonomy.md](issue-taxonomy.md) |
| `needs-triage` skips the DoR | `check_issue.py` | issue-taxonomy.md |
| `user-report` skips the DoR for life and is never moved | `check_issue.py`, `issues.yml` | feedback-triage runbook |
| A report's status mirrors the work naming it (`Reports: #n`) | `issues.yml` `feedback-sync` job (`feedback_triage.py`) | `just feedback-sync` |
| Blockers and ideation checked only on the move to Todo | `check_issue.py --transition` | `just issue-check`, `just issue-move` |
| Dispatch only Todo; `operator` issues and `ideation` Features are never dispatched; each move leaves evidence | `check_issue.py --move in-progress` | orchestrator-mode skill, `agent_guard.py` hook |
| PR closes its issue; every AC ticked; declared docs impact present | `check_item.py` reads `Closes #n` and the issue | reviewer agent |
| Docs threshold (what needs an ADR or requirements): a PR touching `pyproject.toml`, `.github/workflows/`, `terraform/` or `src/*/ports.py` with docs impact "none" fails | `check_item.py` (partial) | reviewer checklist, CLAUDE.md |
| CHANGELOG: release lines only | `test_changelog_format.py` | release step, scribe |
| Audit records only for the current release cycle | `test_audit_records_current.py` | release step |
| No writes to `docs/runs/`, dated handoff or operator-decision files | `agent_guard.py` hook | CLAUDE.md |
| Design handoffs hidden from search and graphify | `test_docs_structure.py` (`.rgignore` covers `docs/design/`) | - |
| `CLAUDE.md` and searchable `docs/` stay small | word ratchets in `tests/architecture/data/docs_budget.toml` | - |
| Doc links resolve | `test_doc_links.py` + shrink-only `known_broken_links.toml` | - |
