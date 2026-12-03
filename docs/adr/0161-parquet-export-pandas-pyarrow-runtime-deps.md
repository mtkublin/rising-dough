# ADR-0161: Parquet Export via pandas and pyarrow as Runtime Dependencies

- **Status**: Accepted
- **Date**: 2026-12-03
- **Relates to**: [ADR-0020](historical/0020-import-deferred-export-v1.md)

Retrospective: records why two heavy libraries are runtime dependencies.

## Context

- `pyproject.toml:16-17` lists `pandas>=2.2` and `pyarrow>=17` as runtime dependencies; `pandas-stubs` is dev-only.
- The only importer is `src/budget_planner/services/export.py:21-24`. `export_parquet` is called from `web/routers/transactions.py:279` and `web/routers/planned.py:380`, so the code runs in production.
- The export ADR fixed CSV and Parquet but not the library.

## Decision

1. Parquet is written with `pyarrow` (`pa.Table.from_pandas`, `pq.write_table`) from a typed `pandas` frame, with an explicit Arrow schema per column kind.
2. Both stay runtime dependencies because user-facing export routes need them. Their use is confined to `services/export.py`.
3. Money columns are written as integer minor units.
4. CSV uses the stdlib `csv` module only.

## Consequences

- The image carries both wheels (tens of MB); accepted for a single-host deploy.
- Dropping pandas would mean building Arrow arrays directly; possible later without changing the route contract, because the dependency sits in one module.
- The mypy override for `pandas.*` and `pyarrow.*` (`pyproject.toml:155`) stays.

## Alternatives Considered

- **pyarrow only.** Viable and lighter; not done because the frame gives per-column dtype handling with little code. Revisit if image size matters.
- **Drop Parquet.** Rejected: the export ADR requires it.
