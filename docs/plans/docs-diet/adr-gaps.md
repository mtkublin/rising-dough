# ADR gaps (verified 2026-12-03)

Explorer pass over code vs ADRs; GAP = no deciding ADR, PARTIAL = some aspects decided. Each becomes a short retrospective ADR in T-DD11 unless the operator folds it elsewhere.

| # | Candidate | Verdict | Already decided by | Undecided | Proposed ADR title |
|---|---|---|---|---|---|
| 1 | Ports and adapters (`domain/ports.py`: TokenSource, PasswordHasher, RateSource, MailSender; `adapters/`) | PARTIAL | ADR-0021 amendments 2026-11-22 (T-Q264, T-Q291); ADR-0145 §2 | which effects get a port, adapter placement, repositories are not ports | Ports are Protocols in domain/ports.py; adapters injected at the web edge |
| 2 | Schema migrations (`db/migrate.py`, `migrations/*.sql`, `migrations/down/`) | PARTIAL | ADR-0071 §2, §4 (startup, backup, N-1, CI-only downs) | NNNN naming, sha256 freeze, FK-off list {7, 8, 12}, no-DROP rule (only in the module docstring) | Numbered SQL migrations: frozen checksums, FK-off rebuilds, no-DROP rule |
| 3 | Logging and observability (`logging.py`, structlog, health routes) | PARTIAL | ADR-0119 §3, §6; ADR-0146 §1, §7; ADR-0078 §5 (redaction) | structlog, JSON to journald as the only sink, request-id contextvar | Structured JSON logging to journald with request-id context (structlog) |
| 4 | Testing strategy (`tests/` layers, pyproject markers) | PARTIAL | ADR-0106 §1-5; ADR-0027 §4 + amendment 2026-11-23; ADR-0131 §9; ADR-0152; ADR-0097 §7 | which layer owns which test; `unit` marker not auto-applied | Test layers: what each layer owns and what gates it |
| 5 | pandas and pyarrow runtime deps (only `services/export.py`) | GAP | ADR-0020 (formats CSV + Parquet only) | the library choice and its weight | Parquet export via pandas and pyarrow as runtime dependencies |
| 6 | FastAPI `Depends` (`web/deps.py`, 324 uses) | PARTIAL | ADR-0029; ADR-0140 §2; ADR-0021 T-Q264 | Depends as the general composition root, provider rules | FastAPI Depends as the composition root for ports, settings and DB connections |
| 7 | Accessibility target | PARTIAL, CONFLICT | requirements §10.2 (WCAG 2.1 AA, axe blocking at 375 and 1440, both themes); ADR-0027 amendment 2026-11-23 (axe advisory, 1440 only) | which one holds | WCAG 2.1 AA as the accessibility target and the blocking status of the axe gate |
| 8 | Settings (`config.py`, pydantic-settings) | PARTIAL | ADR-0021 T-Q264 (settings slices, ResolvedSettings); ADR-0069 §1, §3; ADR-0119 §4; ADR-0140 §7 (ADR-0075 is the UI Settings tab, not config) | BaseSettings with `BUDGET_` prefix, SecretStr, production defaults, fail-fast validation | pydantic-settings Settings with a BUDGET_ prefix: validation and production defaults |

Notes:
- ADR-0139 is partly superseded by ADR-0145 (frankfurter adapter and RateFetcher removed); its status does not say so.
- Row 7 needs an operator decision before an ADR is drafted.
- `tests/integration/web/test_fab.py` references a FAB that `src` no longer has (seen during the 0001..0077 triage).
