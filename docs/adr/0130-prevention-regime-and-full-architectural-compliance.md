# ADR-0130: Prevention Regime and Full Architectural Compliance

- **Status**: Accepted; frozen 2026-12-03 (T-DD11): current rules in [reference/guards.md](../reference/guards.md)
- **Date**: 2026-11-20
- **Amends**: [ADR-0120](0120-pre-commit-is-the-local-gate.md) (CI additionally runs the pre-commit hooks), [ADR-0007](0007-timezone-handling.md) (how "today" and "now" are obtained), [ADR-0021](0021-functional-style-no-gratuitous-oop.md) (purity is defined and enforced), [ADR-0022](0022-repository-layer-soft-delete-audit-discipline.md) (the deferred static-analysis rule for SQL outside repositories becomes a guard), [ADR-0066](0066-orchestrator-mode-skill.md) (search-before-write, shared-helper carve-out, merge-step duplication check)
- **Relates to**: [ADR-0120](0120-pre-commit-is-the-local-gate.md) (CI and pre-commit parity), [ADR-0097](0097-per-batch-ci-policy-and-fast-precommit-pytest.md), [ADR-0108](0108-faster-ci-parallel-tests-and-change-based-inner-loop.md), [ADR-0099](0099-release-and-environment-policy.md), [ADR-0107](0107-sourdough-redesign-from-designer-handoff.md), [ADR-0131](0131-mutation-testing-policy.md)
- **Inputs**: `docs/plans/quality-audit/findings.md` (frozen 2026-11-20, 80 Q-ids), `docs/reference/guards.md` (gap analysis and control design G0 to G17, S1 to S4, R1 to R8), `docs/plans/quality-audit/compliance-inventory.md` (complete inventory of principle violations)

## Context

- The post-v3 audit found 80 issues. Their root causes are systemic: no registry of "where does concept X live" (so the fifth FX converter was written), principles stated only in prose (so nothing failed when they were broken), guards that run only when testmon selects them, and a CI that does not run everything pre-commit runs. See prevention.md §0.
- On 2026-11-20 the operator froze the findings (T-Q12) and added a directive: the plan must also converge the architecture to **full compliance** with the assumed principles (DRY, functional paradigm, no side effects and the rest). The target is **no violations at all**, not only the ones that caused bugs, and the development rules must be tightened so the codebase does not drift again.
- Prose rules failed here. Rules that fail a build do not. Each rule below therefore has an automated check where one is feasible.

## Decision

### 1. Zero-violation policy

1. Every principle stated in `CLAUDE.md` and `docs/requirements.md` §3 gets an automated guard where feasible: layering, repository-only SQL, DRY through canonical modules, functional style and purity, single clock, money rules, soft delete and audit, user scoping, no template logic, suppression hygiene, transaction boundaries.
2. Each guard's **allowlist starts as the complete inventory of current violations** (`compliance-inventory.md`, not only the audit's Q-ids) and **must reach zero**. The remediation backlog (T-Q2xx) is extended to burn every allowlist down; a guard is finished only when its allowlist file is empty.
3. **No new allowlist entry without an ADR amendment** (an amendment to this ADR naming the entry and the reason). A permanent exception (for example the PRAGMA statements in `db/connection.py`) is classified `permanent` with a reason in the allowlist and recorded in an amendment.
4. Guards that cannot be made reliable (heuristics such as compound-mutation detection, G8) are marked low confidence in their failure message, still run, and are reviewed at each burn-down wave.

### 2. Allowlist ratchet

- One TOML file per guard at `tests/architecture/allowlists/<guard>.toml`: sorted, one entry per `path` with an exact `count`, a `finding` field (Q-id or inventory id) and, for permanent entries, a `reason`.
- The test fails on **more** violations than allowed (new violation) **and on fewer** (the allowlist must shrink when a violation is fixed). Both directions are enforced so the allowlist always equals the truth.
- Counts per file, not line numbers, so unrelated edits do not break them. A new file has no allowance: new code starts at zero. This includes the ADR-0107 redesign templates, which start strict on template guards (accepted by default).
- A shared helper `tests/architecture/_ratchet.py` implements the comparison. Each guard has its own file (merge-conflict control; the files are orchestrator hotspots and each burn-down wave assigns one owner per file).
- **Failure messages teach**: each names the rule, the canonical module and the Q-id or ADR, so the rule is found at the point of action.
- Guards run on every commit. First the testmon hypothesis is measured (edit one scanned `src` file, run `just test-fast`, see whether the guard is selected). An always-on `architecture-guards` pre-commit hook is added **only if the experiment shows a gap** and only within the local time budget of §8; otherwise the guards run in CI only (accepted by default).

### 3. Canonical-modules registry

- `tests/architecture/canonical_modules.toml` is the machine-readable registry: concept, module, symbol, status (`exists` or `target`), finding, search terms, banned-copy name patterns. `CLAUDE.md` carries a table generated from it ("Canonical modules").
- Rows include FX conversion, money format/parse/exponent/minor-major, periods and month windows, recurring occurrence expansion, direction to sign, net worth, rounding, and the clock. `target` rows are labelled "not yet extracted: do not add a new copy; call the nearest listed function and note it in the report".
- Guard G6 bans, outside the canonical module: function names matching a row's banned-copy patterns, arithmetic `/ 100`, `* 100` and `Decimal("100")` on money, `round(` and `quantize` outside the rounding helper, and amount parsing outside `parse_amount_str`.
- G7 adds differential invariants (one shared multi-currency seed) landed as strict xfails that cite open Q-ids; a fix must remove the marker.

### 4. Clock module

- New `src/budget_planner/clock.py` with `utc_now()`, `today_local(settings)` and an injectable override (`ContextVar`) for tests. T-Q15 adds it as a **scaffold with no caller changed**; caller migration is Q-031's remediation.
- Ruff `flake8-tidy-imports.banned-api` (TID251) bans `datetime.date.today`, `datetime.datetime.now`, `datetime.datetime.utcnow` and `time.time` everywhere except `clock.py`. The allowlist is `per-file-ignores` (one entry per current offending file, commented `# Q-031`), not per-line `noqa`. Alias resolution (`import datetime as dt`) is verified on a fixture.
- Amends ADR-0007: UTC timestamps and the local "today" are obtained only through `clock`. ADR-0007's storage rules are unchanged.

### 5. Import contracts, layering and purity

- import-linter contracts in pre-commit and `just lint`: `domain` imports none of `services`, `repositories`, `db`, `web`; `services` not `web`; `repositories` not `services` or `web`; `web.routers` not `repositories`; `web` not `db` except the `db.connection` dependency-injection point. `allow_indirect_imports = true`; `ignore_imports` is the allowlist, one line per direct import, commented with the finding.
- G2: no SQL string outside `repositories/` and `db/migrate.py` (amends ADR-0022: this replaces its deferred static-analysis rule). G7b: no literal user id. G8: a service function calling two or more repository mutators runs in one `db_transaction`.
- **Pure layers (definition, amends ADR-0021).** `domain/` and the pure-function modules of `services/` perform no I/O, read no clock, environment or randomness, touch no global mutable state, and mutate no argument. Effects (database, clock, filesystem, network) live at the edges: repositories, `clock`, adapters, routers. Services may call repositories but take the clock and settings as inputs rather than reading them ambiently. The purity guard checks `domain/` for forbidden imports and calls, and `services/` for ambient reads and argument mutation; remaining sites are allowlisted from the inventory and burned to zero. **Amendment (operator, 2026-11-20): services may use `logging`; that is not a purity violation.**

### 6. Suppression hygiene

- Every `# noqa`, `# type: ignore`, `# nosec` and `# pragma: no cover` in `src/` carries a reason on the same line. Ruff `PGH` is enabled and `RUF100` kept. Per-code ceilings ratchet down (`PLC0415`, `PLR0917`; `DTZ011` goes to zero through the clock module). **No new suppression without a reason and, where a guard exists, without an ADR amendment.**

### 7. Tightened development rules

Written into `CLAUDE.md`, the orchestrator skill and the brief template by T-Q15 (operator-reviewed edits):

- **Search before write.** Read the Canonical modules table for the concept, run the table's search terms against the tree, and report `Searched: <queries>; Reused: <symbols>; New helper: <name> (why none fits, registered: yes/no)`. This complements the user-level "search first" rule, which is external-only.
- **Canonical-module reuse.** Call the canonical function; a `target` row is never copied, only called or noted.
- **Handoff checks.** The handoff checklist gains: reused helper or registered the new one; ADRs touched by the change re-read and still true; allowlist entries for fixed violations deleted; no new suppression or allowlist entry without a reason and amendment; new dependency justified.
- **Orchestrator.** When two or more items need a helper that does not exist, it is carved out as an earlier-wave item with a single owner. The merge step (ADR-0066) runs a mechanical duplication check (`scripts/ci/new_defs.py <MAIN>`, report-only) over definitions added by the item branches and forwards near matches.
- **Rules enforced by tests table** in `CLAUDE.md`: rule, guard file, what the error says.
- User-level `~/.claude/rules` are not edited (accepted by default).

### 8. CI and pre-commit parity

- **Operator decision (2026-11-20, revised): CI must have parity with pre-commit.** GitHub CI runs `pre-commit run --all-files` with `SKIP=pytest-fast`. CI keeps running the full pytest suite with coverage itself, so every other hook (ruff, ruff format, mypy, sqlfluff, djlint, stylelint, bandit, detect-secrets, the Tailwind staleness check, import-linter, the hygiene hooks) runs in CI exactly as locally.
- This **amends ADR-0120**: pre-commit stays the local gate and the full suite still runs only in PR CI, but CI additionally runs the same hooks. The audit (G-05) found that CI lacked ruff format, bandit, detect-secrets and the Tailwind check; parity by construction closes that gap with no allowlist.
- A small parity guard (G16), `tests/architecture/test_ci_precommit_parity.py`, remains. It asserts only that `ci.yml` keeps invoking `pre-commit run --all-files` (with `SKIP=pytest-fast`) and that the tool versions pinned in `.pre-commit-config.yaml` (ruff, mypy, sqlfluff, djlint, bandit) equal the versions in `uv.lock` (closes G-06 drift: sqlfluff 3.1.1 vs 4.4.0, djlint v1.35.2 vs 1.47.0, bandit 1.7.10 vs 1.9.4, Q-044).
- **Parity is on the CI side only.** Local pre-commit performance must **not** regress (ADR-0108, ADR-0120 speed work). No new slow local hooks. Any new local hook (import-linter, architecture guards) must be fast and is subject to a measured budget: T-Q15 measures local `pre-commit run` wall time before and after on a docs-only and a src-only change and must show no meaningful regression; otherwise that guard runs in CI only. ADR-0130 amends ADR-0120 only to add the CI-side hook run.
- CI time grows by the added hooks; it is to be measured, not assumed.

### 9. Operator-run checks

- **GitHub settings check (G17b)**: `scripts/ci/check_github_settings.py` reads environment reviewers, branch policies, branch protection and allowed-actions pinning through `gh api`. It is an **operator-run script**: no scheduled workflow and no new token. The declared expectation lives in `ci_environments.toml`, checked repo-side by `tests/architecture/test_workflow_secrets.py` (G17a). A new environment or secret needs an entry there and an operator go (ADR-0099 unchanged).
- **Prod-DB tripwire (G10)**: `tests/conftest.py` sets `BUDGET_ENV=test` unconditionally and an autouse session fixture makes `get_connection` raise when the resolved path equals `<repo>/data/budget.sqlite`; an architecture test forbids `budget.sqlite` references in `tests/` outside an allowlist of text assertions. The src-level guard is Q-060's remediation.

### 10. Other decisions

- ADR numbers 0105 and 0121 are duplicated; they are **grandfathered** (allowlisted in the ADR-index guard, not renumbered). The ADR index guard (G14) and guidance-path guard (G15) are added.
- The coverage-config guard (G5) allowlists the current `exclude_lines` value (Q-014); the fix is remediation.
- Mutation testing is governed by [ADR-0131](0131-mutation-testing-policy.md).
- **Amendment (T-Q16 dry run, 2026-11-20): registry statuses are `exists` / `exists-migrating` / `target` (an `exists` row needs zero banned copies; target rows carry `interim` and `migration_task`), and guard G30 `private_imports` (`test_private_imports.py`, `allowlists/private_imports.toml`) bans cross-module use of `_private` names, and guard G31 (`test_frontend_audit_record.py`) requires a `docs/audits/` record for template or CSS changes.**
- Operator decisions accepted by default (no objection recorded): always-on guards hook only if the testmon experiment shows a gap; grandfather 0105 and 0121; TOML exact-ratchet format; ADR-0107 redesign starts strict; user-level rules untouched.

## Consequences

- **Positive**: principles become failing tests; drift is caught at the commit; allowlists are an exact, shrinking inventory of debt; search-before-write gives agents a concrete module to find.
- **Costs**: a large burn-down backlog (the full inventory, not only the 80 Q-ids); remediation PRs each edit an allowlist file (merge hotspots, mitigated by one file per guard and single owners per wave); guards add commit time (to be measured, not assumed); heuristic guards can false-positive and need reasoned permanent entries.
- **Risk**: an allowlist entry added to silence a guard defeats the policy. Mitigation: a new entry needs an ADR amendment, and the both-directions ratchet shows every change in review.

## Alternatives considered

- Prose rules only: rejected, they already failed.
- A parity test with an allowlist instead of running pre-commit in CI: considered when the operator first declined pre-commit in CI, superseded by the revised decision (Decision 8).
- `pylint duplicate-code`: dropped, 19 boilerplate hits and none of the semantic duplicates.
- Report-only guards: rejected, the ratchet gives the same green CI while making regressions fail.
- A cyclomatic-complexity gate: deferred; the ADR-0107 redesign rewrites most routers.

## Amendment 2026-11-21 (ADR-0134 number held by another branch)

- **Exemption.** `tests/architecture/test_adr_index.py` gains the constant `TEMPORARY_GAPS = {134}` next to `GRANDFATHERED_GAPS` (G14, Q-051). It is temporary, unlike the 0044 gap.
- **Why.** ADR-0134 was written on `feat/ui-test-harness` (commit abbdc34) by another session and is not on `remediation/quality`. ADR-0135 (T-Q277) was numbered after it to avoid a collision, which leaves a transient gap on this branch. The ADR file must not be copied across branches. Every other gap still fails the guard.
- **Removal trigger.** When ADR-0134 reaches `main` and `main` is merged into `remediation/quality`, delete the constant. The guard reports `stale-gap-exemption` as soon as an `0134-*.md` file exists, so the exemption cannot outlive its reason and that failure is the reminder.

## Amendment 2026-11-22 (SYNC-MAIN): `TEMPORARY_GAPS` removed

`origin/main` was merged into `remediation/quality`. The redesign-scope ADR (main numbered it 0132, which collided with this branch's CI-environments ADR-0132) is renumbered back to ADR-0134, filling the gap; `TEMPORARY_GAPS`, its `stale-gap-exemption` rule and test are deleted as the removal trigger above required.

## Amendment 2026-11-21 (operator): template-logic burn-down is finished by the redesign

- **Decision D3.** The Sourdough redesign ([ADR-0107](0107-sourdough-redesign-from-designer-handoff.md)) deletes the old templates, so remediation does **not** burn down `tests/architecture/allowlists/template_logic.toml` entries for templates the redesign replaces. Remediation stops at templates that survive the redesign (T-Q237 and T-Q273 are re-scoped accordingly; their Q-ids stay traceable).
- **After the redesign, `tests/architecture/allowlists/template_logic.toml` must be empty** (burned to zero; the zero-violation policy of Decision 1 is unchanged). New redesign templates add no entries. The removal/cleanup task of the redesign plan (T-UR15) is not done while the file still holds an entry.
- **Decisions D1 and D2 (operator, 2026-11-21):** defaults taken (D1: only `[pre-v4-P3]` gates T-E00; D2: T-Q260 stays after Phase 3, Band 4). Moot in practice because all remediation waves run before v4 Phase 3.

## Tooling note 2026-11-21 (T-Q275): bandit 1.9.4

- **Pin.** bandit is pinned `==1.9.4` in `pyproject.toml` dev dependencies and `uv.lock`; the local pre-commit hook (`uv run`, ADR-0120, T-Q240) and CI therefore share one version. 1.9.4 added three findings (B105 on the audit key `password_changed`, two B704 on `Markup(f"...")` in `web/templating.py`). All three are fixed in code; no `# nosec` was added.
- **`# nosec` convention.** A `# nosec` names the rule id and carries the reason on the same line (`# nosec B105 - <reason>`); it still needs an amendment line here and must satisfy G4. Prefer a code fix.

## Amendment 2026-11-21 (T-Q228): permanent entry for the fenced audit-free helpers

- **Entry.** `tests/architecture/allowlists/read_filters.toml` gains one `[[permanent]]` row: `src/budget_planner/repositories/_unaudited.py`, rule `mutation-unaudited`, count 3.
- **Reason.** These UPDATEs skip `audit_log` by design. The module is importable only by `services/recurring.py` (`tests/architecture/test_unaudited_imports.py`), and that caller writes the paired audit row in the same transaction ([ADR-0022](0022-repository-layer-soft-delete-audit-discipline.md) amendment 2026-11-21). It replaces the burn-down entry on `repositories/recurring.py` (deleted), so it is a lasting, justified category, not new debt.

## Amendment 2026-11-21 (T-Q268): permanent entries for secret-keyed lookups and credential bookkeeping

- **Entries.** `tests/architecture/allowlists/read_filters.toml` gains `[[permanent]]` rows (all replace deleted burn-down entries, so the total only shrinks): `repositories/sessions.py` `read-no-user-filter` x2 (`touch_session`, `rotate_session_token`); `repositories/webauthn.py` `read-no-user-filter` x1 (`get_by_credential_id`) and `mutation-unaudited` x1 (`update_sign_count`).
- **Reason.** The first three are keyed by a secret (the hashed session token, the authenticator's credential id): possession of the key is the authorization and the user is not known before the lookup. `update_sign_count` is per-login counter bookkeeping on a credential (same class as `sessions`, an exempt table); auditing every login would bury the real credential create/revoke events. Everything else in the T-Q268 list was fixed or made explicit in code (ADR-0019 amendment 2026-11-21).

## Amendment 2026-11-21 (T-Q241): `thin_router` helper-in-router counts rise, totals fall

- **Entries.** `tests/architecture/allowlists/thin_router.toml` `helper-in-router` counts rise for `accounts.py` (3 to 5), `auth.py` (22 to 23), `ledger.py` (2 to 6), `recurring.py` (3 to 6), `transactions.py` (1 to 2). Matching `logic-in-router` counts fall by more (accounts 8 to 0, auth 2 to 0, ledger 11 to 5, recurring 17 to 3, transactions 9 to 2, budget 5 to 1, planned 9 to 1, categories 4 to 0, today 3 to 0).
- **Reason.** The scanner tags a router function `logic-in-router` when it calls a repository (signal `R`). Moving those calls behind services (ADR-0142) removes the signal, so private helpers that only did repository reads are now plain `helper-in-router`. No code was added: per file, logic plus helper strictly shrinks. T-Q265 to T-Q267 move the helpers out.

## Amendment 2026-11-22 (operator decision; T-Q283, T-Q284)

- **T-Q283, permanent `money_scope` entries.** The three false positives of the money-scope scanner (G27) become `[[permanent]]` entries with written reasons; the scanner is unchanged: `web/charts.py` (chart geometry in pixels, not money), the rate-limit `Retry-After` seconds, and `services/balance.sparkline_points` scaling (plot coordinates, not amounts). They replace three burn-down entries, so the total only shrinks. The implementation task edits `money_scope.toml`.
- **T-Q284, user-scoping guard extension.** `tests/architecture/_user_scoping.py` resolves `repositories/_shared.OwnedTable` specs and checks every generated statement per table; no dynamic-table SQL is skipped.

## Amendment 2026-11-22 (operator decision; T-Q232 redesign carve-out)

The closing gate (T-Q232) passes with one carve-out: `tests/architecture/allowlists/template_logic.toml` keeps the 83 D3 entries (T-Q273, templates the redesign replaces), each tagged with its T-UR owner task. Every other allowlist is empty and every other guard strict. The redesign's last task burns the 83 entries to zero. The gate fails on an untagged or additional `template_logic.toml` entry.

## Amendment 2026-11-22 (T-Q270): cyclomatic-complexity ceiling wired

The "cyclomatic-complexity gate: deferred" alternative above is superseded. `xenon --max-absolute C src` (dev dependency `xenon`, which brings `radon`) runs as the pre-commit hook `xenon` and in `just lint`; CI runs it through `pre-commit run --all-files` (Decision 8). Any function ranked D or worse (cyclomatic complexity > 20) fails. The tree passed at wiring time with no allowlist and no suppression. The G25 `cc>=11` ratchet (own approximation, stricter) stays for the remaining `recurring.py` entries.

## Amendment 2026-11-22 (T-Q271): hygiene sweep

`tests/architecture/allowlists/hygiene.toml` reaches zero entries (no `[[permanent]]` either). Conventions: (1) `assert` in `src` is replaced by `domain.errors.require_present(value, what)` / `InvariantError` (a `RuntimeError`, 500 via the catch-all handler); (2) intentional parse sentinels (`return None` on a malformed cookie or timestamp) log a fixed-text `debug` line and never the offending value; (3) rollback-and-reraise uses `try/finally` with a completion flag (`db.migrate._begin_commit`, `repositories._shared.transaction`) instead of `except Exception`; batch jobs and probes catch `db.connection.DB_ERRORS` / `JOB_ERRORS` (re-exported by `services.connections` for `web`); (4) CLI output in `db/migrate.py` and `db/seed.py` is `sys.stdout.write`, as in `cli/`; (5) audit payloads are typed `domain.audit.AuditPayload`, other former `Any` become `object`, `Mapping[str, object]`, `Callable` or `structlog.typing.Processor`.

## Amendment 2026-11-22 (T-Q272): suppressions all carry a reason; allowlist empty

- **Result.** `tests/architecture/allowlists/suppressions.toml` has no `[[entry]]` rows (8 deleted, 12 violations); `[ceilings]` stays at zero for `PLC0415`, `PLR0917`, `DTZ011`. No `[[permanent]]` row is needed: every surviving suppression carries its reason on the same line, which is what G4 checks.
- **Fixed by code.** `recurring_formula._parse_sign` narrows to a literal (no `type: ignore`); the two mid-module imports moved to the top (no `noqa: E402`); year and month range checks in `web/routers/recurring.py` use named `range` constants (no `noqa: PLR2004`); `domain/errors.py` drops `ConflictError.__str__` (the base class already prints the message) and covers the other three `__str__` methods with `tests/unit/domain/test_errors.py` (no `pragma: no cover`).
- **Kept, with reason.** `config.py` `type: ignore[pydantic-alias]` on the two `AliasChoices` fields (mypy plugin rejects a dynamic alias on a field that has a default; removing it fails `mypy --strict`); `web/deps.py` `noqa: B008` (FastAPI `Depends` default); `__main__` guards `pragma: no cover` in `db/migrate.py` and `db/seed.py`.
- **Per-file-ignores.** Every `pyproject.toml` per-file-ignore already carries a reason comment; none removed.

## Amendment 2026-11-22 (T-Q293): `fx-def` keys on behaviour

- **Rule.** G27 `fx-def` (scanner `tests/architecture/_scan/p08_money.py`) flags rate arithmetic or conversion outside `services/fx.py` and `domain/fx.py` (and the other canonical FX files): `*`, `/` or `//` with a rate operand (a name, attribute or string subscript with the token `rate`, `rates` or `mid`, or a call to a rate lookup such as `rate_for`, `latest_rate`), and `.quantize(<rate>)`. Function names no longer matter, so `formula_fx` or `rates_freshness` are fine and a conversion under a neutral name is flagged. The old `fx-arith` rule is folded into `fx-def`. `rate_limit`-style names are ignored.
- **Dodge-renames reverted.** `formula_ctx*`/`get_formula_ctx` back to `formula_fx*`/`get_formula_fx` (T-Q286); `refresh_from_source` back to `refresh_rates` and `cache_empty_today` to `rates_missing_today` (T-Q290); `/health/fx` handler `currency_freshness` to `fx_freshness` (T-Q292).
- **Allowlist.** The three burn-down entries of `money_scope.toml` are fixed in code and deleted (forecast `value_major` float field removed, chart geometry converted in the plan router via `major_float`; `Decimal(...)` basis-point arithmetic replaced by `round_div` and integer comparison). The three `[[permanent]]` entries stay (the scanner still flags them: pixel and seconds rounding). No entry added.

## Amendment 2026-11-22 (T-Q296): residual allowlist burn-down

- `functional_first.toml` `config.py` `hidden-cache` moves to `[[permanent]]`: `get_settings` is the process-wide Settings singleton at the config edge; tests clear it via `cache_clear`. Deleted by code: `size_complexity` `web/routers/recurring.py` (7 violations, split into `web/recurring_forms.py` and `web/recurring_views.py`), `private_imports` `db/startup_migrate.py` (`resolve_db_path` made public), `hygiene` `web/routers/recurring.py` `assert-in-src` (3).

## Amendment 2026-11-22 (T-Q232): closing gate, final allowlist inventory

- **Gate.** `tests/architecture/test_closing_gate.py` (G32) fails when any allowlist file other than `template_logic.toml` has an `[[entry]]` row or a non-zero `[ceilings]` value, when a `[[permanent]]` / `[[framework]]` row has no `reason` or its path is not named in this ADR, and when `template_logic.toml` holds more than 83 entries or an entry without a `T-UR` owner (`owner = "T-URnn"`, a task of `docs/plans/ui-redesign/tasks.md`). T-UR15 deletes the carve-out with the last entry.
- **Carve-out (operator, 2026-11-22).** `template_logic.toml`: 83 `[[entry]]` rows over 51 old templates, tagged by owner: T-UR02 3, T-UR04 1, T-UR06 4, T-UR08 11, T-UR09 9, T-UR10 11, T-UR13 6, T-UR14 7, T-UR24 4, T-UR15 27 (shared components, deleted in the final sweep).
- **Kept rows, named here (reason is in each TOML row; none is burn-down debt).**
  - `functional_first.toml` `[[permanent]]` (2): `src/budget_planner/config.py [hidden-cache]`, `src/budget_planner/clock.py [module-state]`
  - `functional_first.toml` `[[framework]]` (21): `src/budget_planner/web/htmx.py [param-mutation:framework]`, `src/budget_planner/web/routers/accounts.py [module-singleton]`, `src/budget_planner/web/routers/auth.py [module-singleton]`, `src/budget_planner/web/routers/budget.py [module-singleton]`, `src/budget_planner/web/routers/categories.py [module-singleton]`, `src/budget_planner/web/routers/debug.py [module-singleton]`, `src/budget_planner/web/routers/dev_components.py [module-singleton]`, `src/budget_planner/web/routers/forecast.py [module-singleton]`, `src/budget_planner/web/routers/health.py [module-singleton]`, `src/budget_planner/web/routers/ledger.py [module-singleton]`, `src/budget_planner/web/routers/plan.py [module-singleton]`, `src/budget_planner/web/routers/planned.py [module-singleton]`, `src/budget_planner/web/routers/recurring.py [module-singleton]`, `src/budget_planner/web/routers/settings.py [module-singleton]`, `src/budget_planner/web/routers/settings_password.py [module-singleton]`, `src/budget_planner/web/routers/settings_security.py [module-singleton]`, `src/budget_planner/web/routers/settings_users.py [module-singleton]`, `src/budget_planner/web/routers/setup.py [module-singleton]`, `src/budget_planner/web/routers/today.py [module-singleton]`, `src/budget_planner/web/routers/transactions.py [module-singleton]`, `src/budget_planner/web/middleware/asgi.py [param-mutation:framework]`
  - `money_scope.toml` `[[permanent]]` (3): `src/budget_planner/services/balance.py [money-round]`, `src/budget_planner/services/rate_limit.py [money-round]`, `src/budget_planner/web/charts.py [money-round]`
  - `prod_db_refs.toml` `[[permanent]]` (6): `tests/auth_support.py`, `tests/conftest.py`, `tests/e2e/test_drill_passkey_check.py`, `tests/unit/deploy/test_prod_db_seed.py`, `tests/unit/web/test_production_assertions.py`, `tests/visual/conftest.py`
  - `read_filters.toml` `[[permanent]]` (4): `src/budget_planner/repositories/_unaudited.py [mutation-unaudited]`, `src/budget_planner/repositories/sessions.py [read-no-user-filter]`, `src/budget_planner/repositories/webauthn.py [read-no-user-filter]`, `src/budget_planner/repositories/webauthn.py [mutation-unaudited]`
  - `sql_sites.toml` `[[permanent]]` (8): `src/budget_planner/db/connection.py [sql-exec:bootstrap]`, `src/budget_planner/db/connection.py [sql-literal:bootstrap]`, `src/budget_planner/db/startup_migrate.py [sql-exec:bootstrap]`, `src/budget_planner/db/startup_migrate.py [sql-literal:bootstrap]`, `src/budget_planner/services/users.py [sql-exec:real]`, `src/budget_planner/services/users.py [sql-literal:real]`, `src/budget_planner/web/app.py [sql-exec:bootstrap]`, `src/budget_planner/web/app.py [sql-literal:real]`
- **Everything else is empty:** `suppressions.toml` ceilings are 0, `invariants.toml` has no strict xfail, all other allowlists have no rows.
- **Amendment (T-Q311, 2026-11-23): guard G32 `test_sql_now.py` bans the SQLite clock (`'now'`, `CURRENT_*`) in runtime SQL under `src/` (migrations excluded); the suite runs under a frozen clock (ADR-0140 amendment). No allowlist.**

## Amendment 2026-11-23 (T-Q314): background-task crashes are visible

- Operator decision (Q46 follow-up): T-Q271's narrowed excepts stay; an unexpected error type in a lifespan loop (retention purge, FX refresh) still ends that loop. It must not be silent. `web/background_tasks.watch` attaches a done-callback in each `start()`: a non-cancelled task that ended with an exception logs ERROR `background_task_crashed` (`task`, `error_type`, traceback) and reports the task name to the app, which records it in the per-app set `app.state.crashed_tasks` (created in `create_app`, no module state).
- The app keeps serving, the job is not restarted (fail loudly; the operator restarts or deploys). `stop()` cancellation is silent. Expected `JOB_ERRORS` / FX provider errors are unchanged (logged, loop continues).
- Health: `GET /health/fx` answers 503 `refresh_crashed` when `fx-refresh` crashed (ADR-0146 monitor). Retention is log-only (`background_task_crashed`, task `retention-purge`); `/health` stays a cheap liveness probe. No allowlist change.

## Amendment 2026-12-17 (#745)

- `functional_first.toml` `[[framework]]`: `routers/guide.py` (FastAPI router).
- Count correction (#745): `functional_first.toml` holds 23 `[[framework]]` rows, not the 21 listed in the 2026-11-22 inventory above (frozen body). The 2026-11-22 list plus `routers/guide.py` (this amendment) and `routers/starter.py` (named in `guards.md` `## Kept allowlist rows (G32)`) make 23.

## Amendment 2026-12-17 (#750): a mid-run allowlist entry is a precedence-rule call

- Operator decision: when an orchestrated item cannot pass a guard without a new allowlist entry or suppression (the cause cannot be fixed without breaking another guard), that is a judgement call under the orchestrator precedence rule (ADR-0187), not an operator stop and not a harness denial. The orchestrator picks the best option (the entry, named in the item brief, or a code alternative), records it (`just orch decision add`, the PR's "Decisions and questions") and files an `operator` follow-up issue to override it, or parks it with `just orch question add` for the finish (before the PR merge or the release, per the goal). Never a mid-run wait.
- The entry still ships with its amendment in the same commit (section 3). Guard G42 `test_allowlist_entry_provenance.py`: an entry with `added = "YYYY-MM-DD"` on or after 2026-12-17 must carry a `reason` naming an issue `#<n>` and `ADR-0130`.
