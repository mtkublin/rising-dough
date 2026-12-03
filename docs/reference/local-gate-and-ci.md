# Local gate and CI

Current rules. Why and history: [ADR-0120](../adr/0120-pre-commit-is-the-local-gate.md) (frozen), with [ADR-0097](../adr/0097-per-batch-ci-policy-and-fast-precommit-pytest.md) and [ADR-0108](../adr/0108-faster-ci-parallel-tests-and-change-based-inner-loop.md) (both amended by it). Orchestrated runs: [orchestration.md](orchestration.md).

## Local gate (single-agent work)

- Pre-commit is the local gate. The `pytest-fast` hook (`just test-fast`) runs the testmon-selected tests of the default selection under xdist, without coverage, with `tests/e2e` excluded (ADR-0120 §1, amendment 2026-11-22).
- When a staged path is on the justfile `_unseen-paths` list (non-Python files outside `docs/` and Markdown, any `conftest.py`) the hook runs the full default selection (ADR-0120 §2).
- No local full `just ci` is required before handoff or PR; it stays available (ADR-0120 §3). Inner loop: `just lint-changed main`, `just test-changed main`. Terraform checks run by hand when Terraform changes.
- Never `--no-verify`. `just worktree-init` seeds `.testmondata` in a new worktree (ADR-0120 consequences).
- Tool hooks (ruff, ruff-format, mypy, bandit, detect-secrets, sqlfluff, djlint) are `repo: local`, `uv run <tool>`, so versions come from `uv.lock` (ADR-0120 amendment 2026-11-21). `xenon --max-absolute C src` is a hook (ADR-0130 amendment 2026-11-22).
- Local hook speed must not regress; a new local hook must be fast or run in CI only (ADR-0130 §8).

## CI gate

- The full gate is GitHub CI on the PR to `main`: `ci.yml` runs `pre-commit run --all-files` with `SKIP=pytest-fast`, then the full suite with the 90% coverage gate (ADR-0120 §4; ADR-0130 §8). `tests/architecture/test_ci_precommit_parity.py` keeps both true (ADR-0130 §8).
- `tests/e2e` runs in `e2e.yml` (pinned Playwright container) on every PR to `main` and on pushes to `wi/**`. The Chromium job `tests/e2e (Chromium, Playwright container)` is a required check; its name is the context and changes only together with `REQUIRED_CHECKS` in `scripts/check_github_settings.py` (ADR-0120 amendments 2026-11-22, T-Q297).
- Firefox and WebKit e2e (`e2e-browsers` job) and `a11y-perf.yml` (axe, Lighthouse) are advisory. A browser becomes required after 3 consecutive green PR runs and an operator decision; failures are triaged, never skipped or xfailed (ADR-0120 amendments 2026-11-23).
- A workflow with a `paths` filter is never a required check (ADR-0158 §1).
- Local e2e is optional (`just test-e2e`); an agent that needs the full e2e pushes its `wi/**` branch and reads the `e2e.yml` run (ADR-0120 amendment 2026-11-22).

## Workers

- `-n auto` resolves to 2 workers inside a linked git worktree (`pytest_xdist_auto_num_workers`, `tests/conftest.py`); main checkout and CI keep `auto`. `PYTEST_WORKERS` or an explicit `-n` wins (ADR-0120 amendment 2026-11-24; ADR-0150 §6).

## Orchestrated item agents

- Item agents commit with `SKIP=pytest-fast`; every other hook runs; they run only the test files their brief names, serially (ADR-0120 amendment 2026-11-24; ADR-0150 §5).
