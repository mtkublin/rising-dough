# Local gate and CI

Current rules. Why and history: [ADR-0120](../adr/0120-pre-commit-is-the-local-gate.md) (frozen), with [ADR-0097](../adr/0097-per-batch-ci-policy-and-fast-precommit-pytest.md) and [ADR-0108](../adr/0108-faster-ci-parallel-tests-and-change-based-inner-loop.md) (both amended by it, both frozen). Orchestrated runs: [orchestration.md](orchestration.md), decided in the [run-lifecycle ADR](../adr/0178-orchestrator-run-lifecycle.md) (`orchestrator-run-lifecycle`, draft).

## Local gate (single-agent work)

- Pre-commit is the local gate. The `pytest-fast` hook (`just test-fast`) runs the testmon-selected tests of the default selection under xdist, without coverage, with `tests/e2e` excluded (ADR-0120 §1, amendment 2026-11-22).
- When a staged path is on the justfile `_unseen-paths` list (non-Python files outside `docs/` and Markdown, any `conftest.py`) the hook runs the full default selection (ADR-0120 §2).
- No local full `just ci` is required before handoff or PR; it stays available (ADR-0120 §3). Inner loop: `just lint-changed main`, `just test-changed main`. Terraform checks run by hand when Terraform changes.
- Never `--no-verify`. `just worktree-init` seeds `.testmondata` in a new worktree (ADR-0120 consequences).
- Tool hooks (ruff, ruff-format, mypy, bandit, detect-secrets, sqlfluff, djlint) are `repo: local`, `uv run <tool>`, so versions come from `uv.lock` (ADR-0120 amendment 2026-11-21). `xenon --max-absolute C src` is a hook (ADR-0130 amendment 2026-11-22).
- Local hook speed must not regress; a new local hook must be fast or run in CI only (ADR-0130 §8).

## CI gate

- The full gate is GitHub CI on the PR to `main`: `ci.yml` runs `pre-commit run --all-files` with `SKIP=pytest-fast`, then the full suite with the 90% coverage gate (ADR-0120 §4; ADR-0130 §8). `tests/architecture/test_ci_precommit_parity.py` keeps both true (ADR-0130 §8).
- `pr.yml` is the only PR workflow; it runs the CI jobs and `tests/e2e` (`e2e.yml`, pinned Playwright container, called by `pr.yml`). The one required check is `pr-gate`, which needs them all; it changes only together with `REQUIRED_CHECKS` in `scripts/check_github_settings.py` (ADR-0177). No `wi/**` push runs.
- Firefox and WebKit e2e (`e2e-browsers` job, frontend PRs and weekly) are required: the job is in `pr-gate`'s `needs` and a skipped job (docs-only or non-frontend PR) passes. `a11y-perf.yml` (Lighthouse) stays advisory. Failures are triaged, never skipped or xfailed (ADR-0120 amendment 2026-11-23). Promotion evidence, 2026-12-09 (#127, T-UR40): Firefox had 11 consecutive green PR runs and WebKit 3 (13:32Z, 14:06Z, 14:37Z) after its last failure at 12:34Z, meeting the 3-run rule. Since ADR-0177 the ruleset requires only `pr-gate`, so promotion is `e2e-browsers` in `pr-gate`'s `needs` plus `fail_on_error: true` on the call; check contexts `tests/e2e (firefox|webkit, Playwright container)`.
- `pr-gate` also runs `scripts/ci/check_guide_impact.py` (G37): a PR that changes `web/templates/pages/**` without touching the tour catalogue (`domain/guide.py`, `web/guide_copy.py`) needs a `Guide-Impact: none — <reason>` trailer in the PR body or a commit message (em dash or `-`).
- A workflow with a `paths` filter is never a required check (ADR-0158 §1).
- Local e2e is optional (`just test-e2e`); an agent's e2e evidence is the `pr.yml` run on the PR (or `workflow_dispatch` on its branch), never a push (ADR-0177).

## Inner loop and change-based checks

- `just lint-changed [BASE]` runs `pre-commit` over the range from the merge-base with BASE to `HEAD` (default `origin/main`; an item branch uses its main work branch as BASE); no custom file selection (ADR-0108 §3).
- `just test-changed [BASE]` runs the testmon-selected tests (`--no-cov`, e2e ignored; nothing affected is a pass). It is an inner-loop tool, never a gate (ADR-0108 §3, §4).
- Fallback: when the diff holds a path testmon cannot see (the `_unseen-paths` rule above, one list in the justfile) it runs the full default selection (ADR-0108 §3).
- `mypy --strict` stays whole-repo: changed-file checking misses errors in callers. Speed comes from the incremental `.mypy_cache`, persisted in `ci.yml` with `actions/cache` (ADR-0108 §3).
- Testmon data is per worktree (`just worktree-init` copies `.testmondata`; stale entries only add tests). No live data file is shared between concurrent agents (ADR-0108 §3).
- CI never uses change-based selection: every gate runs the full suite (ADR-0108 §4, amended by ADR-0120).
- A docs-only item or batch needs only the hooks (ADR-0097 §3).
- When a pre-commit pytest stall comes from other agents' pytest runs, wait until none runs (`pgrep -fl pytest`) and retry; never `--no-verify` (ADR-0097 §6).

## Workers and speed

- The suite runs parallel under `pytest-xdist`: `just test` and `just ci` use `-n "${PYTEST_WORKERS:-auto}" --dist loadgroup`; `PYTEST_WORKERS=0` runs serially, orchestrated item agents set `2` (ADR-0108 §1).
- Not adopted (ADR-0108 §1; operator question): `xdist_group` markers or per-worker ports for tests sharing a session resource. No test uses `xdist_group` or `worker_id`; `--dist loadgroup` is set in the justfile but unused.
- `pytest-random-order` is installed (`pyproject.toml:46`), not run by any recipe or CI step (ADR-0108 §1).
- Slow tests are fixed at the source before adding workers: profile with `--durations=50`; typical causes are production-cost password hashing in fixtures, migrations per test instead of a copied template DB, real sleeps, a browser per test. A redundant-test candidate (Mutmut, per-test coverage) is a finding; deleting it is remediation, never automatic (ADR-0108 §2).
- `-n auto` resolves to 2 workers inside a linked git worktree (`pytest_xdist_auto_num_workers`, `tests/conftest.py`); main checkout and CI keep `auto`. `PYTEST_WORKERS` or an explicit `-n` wins (ADR-0120 amendment 2026-11-24; ADR-0150 §6).

## Orchestrated item agents

- On a branch named `wi/*` the `pytest-fast` hook is a no-op (exits 0); every other hook runs, so item agents commit with no `SKIP` variable (T-OR03; until it merges: `SKIP=pytest-fast`). Other branches keep the hook as above. `--no-verify` stays banned. ADR-0120 is frozen: its status line points to the run-lifecycle ADR §3, which holds this rule.
- Item agents run only the test files their brief names, serially, then push; they never wait on CI. Green is `pr-green` on the PR head (T-OR10, T-OR19; the ADR-0150 §5 wave tester is superseded).
