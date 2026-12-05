# ADR-0159: FastAPI Depends as the Composition Root for Ports, Settings and DB Connections

- **Status**: Accepted
- **Date**: 2026-12-03
- **Relates to**: [ADR-0140](0140-canonical-clock-and-today-dependency.md), [ADR-0021](0021-functional-style-no-oop.md)

Retrospective: records how wiring is done.

## Context

- `rg "Depends\(" src/budget_planner/web` finds 324 uses.
- `web/deps.py` provides `get_settings_dep` (line 55, honours an `app.state.settings` override), `get_db` (73, yields a connection), `get_today` (63), `get_request_ctx` (104), `get_token_source` (45) and `get_password_hasher` (50).
- Earlier ADRs name individual providers; none says `Depends` is the general rule.

## Decision

1. FastAPI `Depends` is the only composition root. Routers receive settings, the DB connection, the clock date, request context and port adapters as parameters.
2. Providers live in `web/deps.py` (or a router-local module for one router's needs); a provider returns the port type, not the adapter type.
3. Tests replace behaviour through `app.state` overrides or `dependency_overrides`, not by patching modules.
4. Domain and services never import `web.deps`, and no module keeps a global singleton of a connection or adapter.
5. A provider that opens a resource is a generator, so cleanup runs on every response.

## Consequences

- Adding a port means adding one provider; routers stay thin.
- A router that builds an adapter or connection inline is a violation.

## Alternatives Considered

- **A DI container library.** Rejected: `Depends` already covers scoping and overrides.
- **Module-level singletons.** Rejected by the immutable-by-default rule.
