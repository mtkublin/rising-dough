# ADR-0120: Pre-commit Is the Local Gate; the Full Suite Runs Only in PR CI

- **Status**: Accepted; frozen 2026-12-03 (T-DD11): current rules in [reference/local-gate-and-ci.md](../reference/local-gate-and-ci.md); amended by [the orchestrator run-lifecycle ADR](0178-orchestrator-run-lifecycle.md) (the pytest hook is a no-op on `wi/*` branches)
- **Date**: 2026-11-18
- **Amends**: [ADR-0108](0108-faster-ci-parallel-tests-and-change-based-inner-loop.md) §4 (gates table), [ADR-0097](0097-per-batch-ci-policy-and-fast-precommit-pytest.md) §§1, 2, 5, 7 (item-agent checks, batch CI, single-agent handoff, fast-subset hook); compatible with and extends the ADR-0097 amendment of 2026-11-18 (orchestrator pre-PR checks) to single-agent work
- **Amended by**: [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md) (2026-11-20: CI additionally runs `pre-commit run --all-files` with `SKIP=pytest-fast`); amended 2026-11-21 (T-Q240, see Amendment below); [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) §5 (2026-11-24: orchestrated item agents skip the pytest hook; one tester run per wave)
- **Relates to**: [ADR-0066](0066-orchestrator-mode-skill.md), [ADR-0099](0099-release-and-environment-policy.md), [ADR-0027](0027-frontend-toolchain-hardening.md)

## Context

- ADR-0108 kept a full local `just ci` at two points: single-agent handoff and the orchestrator's batch run on the main work branch. ADR-0097 §5 has the same handoff rule.
- Agent tasks are usually atomic, and every PR to `main` runs the full suite with the 90% coverage gate in GitHub `ci.yml` (and release calls the same workflow, ADR-0099). A local full run before handoff repeats that gate.
- The operator's direction (2026-11-18): agents run only the affected checks; drop the local full-run requirement, because everything an agent needs runs in the pre-commit hooks.
- Two gaps made that untrue before this ADR:
  1. The pre-commit pytest hook ran only the fast subset (`tests/unit`, `tests/architecture`; ADR-0097 §7). Integration and web tests (about 750) never ran on commit.
  2. The e2e suite (Playwright + uvicorn) skips in GitHub CI because CI installs no Chromium. With no local full run, it would run nowhere.
- T-CS02…T-CS04 changed the cost picture: DB-backed tests copy a migrated template, tests run under xdist, and `pytest-testmon` selects affected tests (one-module change: 16 tests in 7 s; no affected tests: 3 s). The full suite takes about 80 s locally with 8 workers.

## Decision

1. **The pre-commit pytest hook runs the affected tests across the whole default selection** — unit, integration, web, architecture and e2e — selected by `pytest-testmon`, under xdist (`PYTEST_WORKERS`, default `auto`), without coverage. It replaces the ADR-0097 §7 fast subset. Recipe: `just test-fast` (name kept for the hook entry; it is no longer a subset).
2. **Fallback**: when the staged files include a path testmon cannot see (the `_unseen-paths` list in the `justfile`: every non-Python file outside `docs/` and Markdown, plus any `conftest.py`), the hook runs the full default selection. Templates are also traced by testmon, but stay on the list for safety.
3. **No local full `just ci` is required anywhere.**
   - Single-agent work: hand off when the commit hooks are green. `just ci` stays available and may be run by choice.
   - Orchestrator: no batch `just ci` on the main work branch. Item agents' checks are the commit hooks; `just lint-changed` / `just test-changed` against the main work branch are available for checking before a commit. Terraform checks still run by hand when Terraform changes (no hook covers them).
4. **The full gate is GitHub CI on the PR to `main`** (`ci.yml`: lint, `mypy --strict`, full suite, 90% coverage) plus the `drill-gate` status (ADR-0099). Unchanged.
5. **e2e stays out of GitHub CI** for now (installing Chromium costs about 30–60 s against the 2-minute job target). Affected e2e tests run on commit through testmon, which tracks the uvicorn subprocess. The ADR-0097 amendment of 2026-11-18 (written in parallel) also stays: before opening or updating a PR whose changes touched e2e-relevant code, run `uv run pytest tests/e2e -q --no-cov` locally.
6. Unchanged: never `--no-verify`; the `frontend-visual-audit` skill for template / CSS / HTMX changes; the prod-DB rules.

## Consequences

- Agents get the affected unit **and** integration / e2e tests at every commit, in seconds for a typical atomic change, instead of a fixed unit-only subset.
- A commit touching a migration, SQL, a dependency, a `conftest.py` or CI config runs the full suite in the hook: about 80 s with 8 workers, longer with `PYTEST_WORKERS=2` under contention. Such commits are rare.
- Integration regressions that testmon misses, and anything that only shows in the full suite with coverage, surface at PR CI instead of before handoff. Accepted: the PR is the merge point to `main`, and CI runs in about 1.5–2.5 minutes.
- A main work branch can carry a cross-item break until its PR runs CI. Mitigation: the orchestrator may still run `just ci` when a batch looks risky; it is no longer mandatory.
- e2e coverage depends on testmon selection plus anyone choosing to run the suite locally. Revisit (Chromium in CI, or a scheduled e2e workflow) if an e2e regression reaches a PR.
- The first commit in a fresh worktree without `.testmondata` runs the whole default selection once; `just worktree-init` avoids that.

## Alternatives considered

- **Keep the full local run at handoff (ADR-0108 §4 as written).** Rejected by the operator: it repeats the PR gate for atomic tasks.
- **Drop local full runs but keep the unit-only hook.** Rejected: integration and e2e tests would run only in PR CI (e2e not at all).
- **Add Chromium and e2e to GitHub CI now.** Deferred: cost against the 2-minute target; revisit with the evidence above.
- **Run the full suite in the hook on every commit.** Rejected: 80 s+ per commit with parallel agents is the ADR-0097 contention problem again.

## Amendment 2026-11-21: tool versions come from `uv.lock` (T-Q240, OQ-22, Q-044)

- **OQ-22 answered (operator, 2026-11-20):** CI runs `pre-commit run --all-files` with `SKIP=pytest-fast` plus the full suite (`just ci`). Parity is CI-side only; local hook speed must not regress. `ci.yml` already does this (ADR-0130 section 8); no workflow change is needed beyond pinning `uv`.
- **Single source of tool versions:** the Python tool hooks (ruff, ruff-format, mypy, bandit, detect-secrets, sqlfluff, djlint) are `repo: local`, `language: system`, `entry: uv run <tool>`, so they run the exact versions locked in `uv.lock` (no separate `rev` pins, no hook-private mypy environment). stylelint, tailwind-check and lint-imports are unchanged.
- **Dependency hygiene:** `httpx2` stays (Starlette 1.9 `TestClient` imports it; added in T-004). The leftover plotly mypy override and warning filter are removed (ADR-0123).

## Amendment 2026-11-22: e2e leaves the hook; one run per wave (T-Q295)

- **Operator decision, 2026-11-22.** Item agents run the pre-commit hooks only, plus extra checks only where a hook cannot cover the change (examples: the `frontend-visual-audit` skill on template or CSS changes, a migration rehearsal). The full e2e suite runs after each wave of tasks, not per commit.
- **Hook scope.** `just test-fast` (the `pytest-fast` hook) and `just test-changed` pass `--ignore=tests/e2e`, in both the testmon-selected and the full-suite fallback modes. `tests/visual` stays excluded by the default marker expression. `just test`, `just ci` and `ci.yml` are unchanged and collect the same tests as before.
- **Cadence.** The orchestrator runs `just test-e2e` after each wave and before every PR, alone (no agents running). On failure it dispatches fix agents, then reruns e2e alone, until green. The ADR-0097 amendment 2026-11-18 stays: GitHub `ci.yml` runners have no Playwright browser, so the local pre-PR run remains until `.github/workflows/e2e.yml` has a green run on `remediation/quality` content.
- **Offload.** An agent that genuinely needs the full suite pushes its `wi/**` branch; `e2e.yml` (push to `wi/**` or `workflow_dispatch`, never PRs or main) runs `tests/e2e` with 2 workers in the pinned Playwright container (same image as the visual job, T-Q251).

## Amendment 2026-11-22: e2e is a required PR check (T-Q297)

- **Operator decision, 2026-11-22:** "fold it into this PR, add it also to the main branch's policy".
- `.github/workflows/e2e.yml` (proven green twice on GitHub in the pinned Playwright container) now also runs on `pull_request` to `main`. Its job `tests/e2e (Chromium, Playwright container)` is added to the required status checks of the `protect-main` ruleset (with the Actions `integration_id`, ADR-0099) and to `REQUIRED_CHECKS` in `scripts/check_github_settings.py`. The job name is the check context and must not change without updating both.
- The local pre-PR e2e run required by the amendment above ("Cadence") is dropped; the PR run replaces it. The orchestrator no longer runs `just test-e2e` before opening or updating a PR. `just test-e2e` stays available as an optional local check; the per-wave run and the `wi/**` push offload are unchanged.

## Amendment 2026-11-23: advisory a11y and perf jobs (T-Q300)

- New workflow `.github/workflows/a11y-perf.yml` (push `wi/**`, `pull_request` to `main`, `workflow_dispatch`; pinned Playwright container, `contents: read`) with two jobs: `a11y (axe-core, advisory)` and `perf (Lighthouse budgets, advisory)`. Details and budgets: ADR-0027 amendment 2026-11-23.
- **Both are advisory.** They are not in the `protect-main` ruleset or `REQUIRED_CHECKS`; making either required needs a recorded operator decision. The required `tests/e2e (Chromium, Playwright container)` job is unchanged: the new tests live under `tests/e2e` but skip unless `A11Y_SWEEP=1` / `PERF_LHCI=1`.

## Amendment 2026-11-23: Firefox and WebKit e2e, advisory (T-Q299)

- **Operator decision, 2026-11-23:** the Firefox and WebKit e2e checks are advisory (not required) until they are green on 3 consecutive PRs; then the operator adds them to `protect-main`.
- **Browser matrix.** `.github/workflows/e2e.yml` keeps the job `e2e` (`tests/e2e (Chromium, Playwright container)`, required, unchanged) and gains a separate job `e2e-browsers` with `matrix.browser: [firefox, webkit]` (`fail-fast: false`), the same pinned Playwright image and digest and the same steps, passing `--e2e-browser=<browser>` (`tests/e2e/conftest.py`). Contexts: `tests/e2e (firefox, Playwright container, advisory)` and `tests/e2e (webkit, Playwright container, advisory)`. Failure artifacts upload as `e2e-failure-<browser>`.
- **Promotion rule.** After 3 consecutive green PR runs of a browser's context, the operator adds it to the `protect-main` required checks (with `integration_id` 15368) and to `REQUIRED_CHECKS` in `scripts/check_github_settings.py`, with an amendment here. Until then the ADR-0099 required-contexts list is unchanged. Failures are triaged as tasks, never skipped or xfailed to turn the check green.

## Amendment 2026-11-24: orchestrated runs test once per wave (ADR-0150, T-Q327)

- **Scope: item agents in an orchestrated run only.** Single-agent work keeps §1 unchanged: the pytest hook is the local gate.
- Item agents commit with `SKIP=pytest-fast`; every other hook still runs, and `--no-verify` stays banned. While developing they run only the test files their brief names, serially.
- After every item of a wave is merged, one `tester` agent runs `just test-changed <wave-base-sha>` under the heavy lock in the main checkout (testmon selection, or the full suite for paths testmon cannot see), then the wave e2e (amendment 2026-11-22, "Cadence"). The next wave starts only on a green work branch.
- `-n auto` resolves to 2 workers inside a linked git worktree (`pytest_xdist_auto_num_workers` in `tests/conftest.py`); the main checkout and CI keep `auto`.

## Amendment 2026-12-09: Firefox and WebKit e2e are required (T-UR40)

- **Evidence (last 40 `pr.yml` runs, 2026-12-09):** Firefox succeeded on every sampled run, 11 consecutive green PR runs (09:35Z-14:37Z). WebKit: last PR-run failure 12:34Z (`feat/t-ie02-mail-iam`), then 3 consecutive green PR runs (13:32Z, 14:06Z, 14:37Z). Both meet the promotion rule of the 2026-11-23 amendment (3 consecutive green PR runs).
- **Promotion.** Since ADR-0177 the ruleset requires only `pr-gate`, so promotion is repo-side: `e2e-browsers` is in `pr-gate`'s `needs` in `pr.yml`, and the call passes `fail_on_error: true` so the job-level `continue-on-error` is off and a browser failure fails the gate. A skipped job (docs-only or non-frontend PR) passes the gate verdict. The contexts drop the `, advisory` suffix: `tests/e2e (firefox, Playwright container)` and `tests/e2e (webkit, Playwright container)`. `REQUIRED_CHECKS` is unchanged (`pr-gate`).
- Failures stay triaged as tasks, never skipped or xfailed. `a11y-perf.yml` stays advisory.
