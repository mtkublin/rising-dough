# ADR-0165: Test Layers: What Each Layer Owns and What Gates It

- **Status**: Accepted
- **Date**: 2026-12-03
- **Relates to**: [ADR-0106](0106-ui-behaviour-test-harness.md), [ADR-0120](0120-pre-commit-is-the-local-gate.md), [ADR-0131](0131-mutation-testing-policy.md)

Retrospective: records the layout under `tests/`.

## Context

- `tests/` holds `unit`, `integration`, `contract`, `architecture`, `e2e`, `visual`, `smoke`, `perf`, `ui_map` and `fixtures`.
- `pyproject.toml:181-188` declares the markers `unit`, `integration`, `e2e`, `visual`, `smoke`, `real_clock` under `--strict-markers`; default addopts select `-m "not visual and not smoke"` (`pyproject.toml:178-179`).
- The `unit` marker is not auto-applied by directory; the directory is the layer.
- Gate ADRs describe when tests run, not what each layer owns.

## Decision

1. `unit`: pure domain and services, no I/O, no HTTP.
2. `integration`: repositories and routers against a temp SQLite database through the ASGI client.
3. `contract`: route inventory and ledger invariants across the API surface.
4. `architecture`: guards and allowlist ratchets; run by `just guards`.
5. `e2e`: Playwright against a live server; runs on GitHub (`e2e.yml`), not in the local hook. `visual` and `smoke` are opt-in markers excluded by default.
6. `ui_map` and `db_probe` are the assertion helpers for UI and DB state.
7. The pre-commit hook runs testmon-selected non-e2e tests; PR CI runs the full suite with the 90% coverage floor.

## Consequences

- A new test goes in the layer matching its dependencies, not by topic.
- Markers must be declared before use (`--strict-markers`).

## Alternatives Considered

- **Auto-mark by directory.** Not adopted: the directory already selects the layer and a second source of truth could drift.
