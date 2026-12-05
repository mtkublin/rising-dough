# ADR-0097: Per-Batch CI in Orchestrator Mode; Fast Pre-commit Pytest

- **Status**: Accepted (amended 2026-11-18, see the Amendment section); further amended by [ADR-0108](0108-faster-ci-parallel-tests-and-change-based-inner-loop.md) (item-agent checks are `just lint-changed` + `just test-changed`; the pre-commit pytest hook runs through testmon with xdist) and by [ADR-0120](0120-pre-commit-is-the-local-gate.md) (§§1, 2, 5, 7: no local full `just ci` anywhere, single-agent included; the hook runs affected tests across the whole suite); frozen 2026-12-04 (T-DD11): current rules in [reference/local-gate-and-ci.md](../reference/local-gate-and-ci.md)
- **Date**: 2026-11-06
- **Amends**: ADR-0066 (orchestrator mode)
- **Relates to**: ADR-0027

## Context

In orchestrator mode every change was tested three times: full `just ci` in the item worktree, the pre-commit fast pytest subset, and full `just ci` on the main work branch after every merge. Parallel agents' pytest runs contended for CPU, and commits hung in the pre-commit pytest hook around `tests/integration/web/test_accessibility.py`. The hook's `-m "not integration and not e2e and not visual"` still collected `tests/integration/**`, because many integration tests lack the `integration` marker (1508 tests, about 205 s under contention).

## Decision

1. **Item agents** run only checks scoped to their area (relevant test files or dirs, linters, terraform checks) plus the pre-commit hooks on commit. They do not run full `just ci`.
2. **The orchestrator** runs one full `just ci` on the main work branch per batch of merges, not per merge. Failures go to a fix agent.
3. **Docs-only** items and batches skip full CI; the pre-commit hooks suffice.
4. GitHub `ci.yml` on push remains the safety net.
5. **Single-agent work** outside orchestrator mode keeps the rule: `just ci` green before handoff.
6. On pre-commit pytest stalls caused by parallel agents: wait until no other pytest runs (`pgrep -fl pytest`), then retry. Never `--no-verify`.
7. **Pre-commit pytest hook** is restricted by path to the fast directories: `pytest -q tests/unit tests/architecture -m "not integration and not e2e and not visual" --no-cov`. Rejected alternative: auto-marking everything under `tests/integration/` in a `conftest.py`; it would be implicit, and `addopts` and `just test` do not select by `integration`, so path selection is simpler and cannot silently change what the full suite runs.

## Consequences

- Hook runtime: 1508 tests, 205 s (under contention) before; 974 tests, 31 s after.
- Full suite unchanged: `pyproject.toml` addopts (`--cov-fail-under=90`, `-m "not visual and not smoke"`), `just test`/`just ci` and `ci.yml` still run `tests/integration` and the 90% gate.
- Integration regressions are caught at the batch `just ci` or GitHub CI, not at commit time.

## Amendment 2026-11-18: no local full `just ci` before a PR (orchestrator mode)

- **User decision, 2026-11-18.** The orchestrator no longer runs a separate local full `just ci` before a PR. The gate drill's `ci / just ci` job and the PR's CI cover it.
- Only `tests/e2e` runs locally. GitHub runners have no Playwright browser and skip those tests, so the local run is the only place they execute.
- Rule 2 (batch `just ci` on the main work branch) is replaced for the pre-PR step by the note above. Items 1, 3 and 6 are unchanged.
- Rule 5 (single-agent work keeps `just ci` green before handoff) is not changed by this note. The `CLAUDE.md` handoff checklist still says that.
- Other `docs/` text that still describes a local per-batch full `just ci` (for example the `docs/adr/0108` orchestrator row and the https://github.com/mtkublin/rising-dough/issues/123 and `docs/plans/ui-test-harness` READMEs) is read through this amendment.

## Amendment 2026-11-22

- The pre-commit hook no longer runs `tests/e2e`; e2e runs once per orchestrator wave and before PRs, and may be offloaded to the `e2e.yml` workflow on `wi/**` pushes. See ADR-0120 amendment 2026-11-22 (T-Q295).

## Amendment 2026-11-22 (T-Q297)

- The 2026-11-18 note "GitHub runners have no Playwright browser, so e2e runs locally before a PR" no longer holds: `e2e.yml` runs `tests/e2e` in the pinned Playwright container on every PR to `main` and is a required check. A local e2e run before a PR is optional (`just test-e2e`). See ADR-0120 amendment 2026-11-22 (T-Q297).
