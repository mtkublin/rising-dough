# ADR-0164: Structured JSON Logging to journald with Request-ID Context (structlog)

- **Status**: Accepted
- **Date**: 2026-12-03
- **Relates to**: [ADR-0119](historical/0119-replication-freshness-health-path.md), [ADR-0146](historical/0146-fx-freshness-health-path.md), [ADR-0078](0078-v3-data-protection-quick-wins.md)

Retrospective: records the logging stack as built.

## Context

- `src/budget_planner/logging.py:1-12` configures `structlog` with a JSON renderer and an ISO-8601 UTC timestamp; `configure()` is idempotent (the installed handler is the marker).
- `logging.py:139` puts `structlog.contextvars.merge_contextvars` first, so a bound `request_id` appears on every line. `web/middleware/request_id.py` is registered at `web/app.py:243`.
- The processors `redact_sensitive`, `strip_access_query` and `scrub_exception_text` remove secret keys, query strings and exception messages.
- Health routes: `/health`, `/ready`, `/health/fx` in `web/routers/health.py`.
- The surrounding ADRs set health paths and redaction; they do not name the library or the sink.

## Decision

1. Logging uses `structlog`; the stdlib root logger shares the same renderer, so uvicorn and third-party lines land in one JSON stream.
2. One JSON object per line to stdout is the only sink; journald collects it on the host. No log files and no shipper in the app.
3. The request id is a contextvar bound by middleware; it is the correlation key for support and for the error page.
4. Redaction runs inside the processor chain, not at call sites.

## Consequences

- `jq` over `journalctl` is the debugging tool.
- A new sensitive key is added to the redaction processor, not worked around per call.
- Tests that assert log output configure structlog through `configure()`.

## Alternatives Considered

- **Plain stdlib logging with a JSON formatter.** Rejected: no contextvar merge and a weaker processor chain.
- **A hosted log service.** Rejected for v1: local-first, single host.
