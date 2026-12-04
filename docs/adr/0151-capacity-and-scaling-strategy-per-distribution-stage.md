# ADR-0151: Capacity and Scaling Strategy per Distribution Stage

- **Status**: Accepted
- **Date**: 2026-11-26
- **Relates to**: [ADR-0003](0003-database-sqlite-only-v1.md), [ADR-0029](historical/0029-sqlite-connection-threading.md), [ADR-0032](0032-v3-remote-deployment-scaleway-stardust-warsaw.md), [ADR-0034](0034-v3-sqlite-replication-litestream.md), [ADR-0061](0061-v3-multi-user-admin-bootstrap-and-data-isolation.md), [ADR-0068](0068-user-scoping-static-check-policy.md), [ADR-0071](0071-production-startup-migrations.md), [ADR-0081](0081-v4-field-level-encryption-scope-and-query-model.md), [ADR-0099](0099-release-and-environment-policy.md), [ADR-0111](0111-terraform-declared-host-state.md), [ADR-0118](historical/0118-local-ssd-root-volume.md), [ADR-0145](historical/0145-nbp-table-a-daily-fx-refresh-in-app-task.md), [ADR-0152](0152-python-upgrade-and-native-arm64-dev-interpreter.md), [ADR-0153](0153-native-hot-paths-via-pyo3.md)
- **Plan**: [https://github.com/mtkublin/rising-dough/issues/106](https://github.com/mtkublin/rising-dough/issues/106) (T-SC01..T-SC16). Requirements: [`requirements.md`, "Capacity and Performance"](../requirements.md#capacity-and-performance-number-assigned-at-merge).
- **Origin**: operator discussion 2026-11-26 (performance only; sign-up, email and GDPR are out of this ADR's scope and stay deferred).

## Context

The app runs on one Scaleway STARDUST1-S (shared vCPU, about 1 GB RAM, 10 GB local SSD, `terraform/main.tf`). One uvicorn process with no `--workers` (`Dockerfile`), sync handlers on the anyio threadpool, a SQLite connection per request (ADR-0029), WAL with `busy_timeout = 5000`, Litestream to Object Storage (`sync-interval: 10s`, `snapshot-interval: 24h`, 30-day retention), Caddy in front. Rate limits and sessions live in SQLite; the NBP FX refresh is an in-app task (ADR-0145). Static files are served by Starlette `StaticFiles` (`web/app.py`); Jinja `auto_reload` is at its default `True`. Monitoring is three UptimeRobot monitors: `/health`, `/health/fx`, `/health/replication`.

The operator's distribution plan has three stages (friends and family, up to 10 users; invited influencers, up to 100; open registration, unknown, with marketing spikes): table in `requirements.md`, "Capacity and Performance".

Nothing has been load-tested. All capacity figures below are estimates until T-SC05 measures them.

## Decision

### 1. Where each stage breaks first

- **Stages 1–2 fit the current stack.** The main risks are correctness on real data from people who are not the operator (non-PLN currencies, varied habits), isolation between users, and first impressions (errors, downtime on deploy, slow pages). Load is not the risk.
- **The database is not the throughput bottleneck at any realistic size.** A budget app writes little. Short WAL transactions on one writer cover far more than the expected write rate, and the data stays in the low GB (roughly 10k users × 1–2k rows a year). Long write transactions (imports, bulk reconciles) can queue other writers behind `busy_timeout` and are fixed in code, not by changing the database.
- **SQLite blocks multi-host, not speed.** It is embedded: the file must sit on the same host as the app, and network filesystems break its locking. The first time we need two app hosts (HA or CPU), SQLite has to go (§6).
- **CPU breaks first on one host,** from per-request Python work (view models, Jinja, SVG charts, aggregation). v4 adds decryption (+50 ms p95 budget, ADR-0081 §3) and bans cross-request plaintext caches, so it lowers the ceiling and removes caching as a lever.

### 2. Scaling order: vertical first, multi-host last

1. Cheap serving fixes (§3).
2. Measure: a k6 load baseline on an explore drill plus a py-spy profile (never against prod).
3. Fix what the profile shows: N+1 queries, missing indexes, native hot paths (ADR-0153).
4. A bigger instance, then 2–4 uvicorn workers. Workers require the in-app FX refresh (ADR-0145) to run once per host (a lock or a host timer), not once per worker. Rate limits and sessions already work across processes.
5. A warm standby (§5).
6. Multi-host with Postgres only when a §6 trigger fires.

**No split into microservices.** Splitting app, database and Litestream across hosts is impossible with SQLite and adds failure points without removing the single host. Litestream is already a sidecar. The app stays a modular monolith.

**Aggregates are not moved into SQL.** Aggregates convert at historical FX rates per transaction date through `FxConverter.to_base`; SQL aggregation would duplicate the FX owner (canonical-modules rule) and is undone by v4 T-E10, which moves aggregation to Python over decrypted rows.

### 3. Config consequences (cheap serving fixes, now)

The knobs are config, not decisions. Each gets a comment at the config naming this ADR when the change is implemented (T-SC01); this ADR does not edit the configs.

- `web/templating.py`: `auto_reload = (settings.env == "dev")`. Comment: dev keeps hot template edits (uvicorn `--reload` watches `.py` only); a release is a new container, so nothing goes stale; raise Jinja's `cache_size` (default 400) if the template count (125) grows past it.
- Caddyfile, `/static`: `file_server` with `Cache-Control: public, max-age=31536000, immutable` and a per-release version in each asset URL. Comment: a deploy must never serve stale CSS or JS.
- Caddyfile, `reverse_proxy`: `lb_try_duration` with a short `lb_try_interval`. Comment: holds requests across an app restart, so a deploy shows a slow request instead of a 502.
- Python upgrade with a native arm64 dev interpreter: ADR-0152.

### 4. Deployments

- **Now**: `lb_try_duration` (§3). Downtime per deploy at stage 1 is seconds and invisible.
- **Before stage 2**: migrations follow **expand/contract** (each release's schema works with the previous release's code), on top of the ADR-0071 N-1 rule. This makes two app versions on one schema safe.
- **Before stage 3**: **same-host blue/green**. The new container starts next to the old one on the same `/data` volume (WAL allows two processes on one host), passes readiness, and Caddy switches its upstream; the old one drains and stops. Canary is the same mechanism with a weighted split. The host agent (ADR-0111) owns the switch.

### 5. Recovery: replicas and point-in-time restore are both needed

- A **replica** (warm standby restoring continuously from Litestream) covers host and disk loss: RPO about 10 s, RTO minutes plus a DNS or upstream switch.
- A replica copies logical damage (a bad migration, a buggy deploy, a bad bulk edit) within seconds. Only **point-in-time restore** (Litestream, 30 days) undoes it. Keep both.
- Restore time is the latest snapshot plus WAL replay since then. Lower `snapshot-interval` from 24 h to 1–6 h before stage 2 so replay stays short as the DB grows.

### 6. Postgres (managed, Scaleway RDB): not now; decide before v4 Phase 3

Postgres is justified when one of these fires first:

- two or more app hosts are needed (HA with fast failover, or CPU beyond the biggest sensible single box);
- zero-downtime deploys across hosts become a requirement;
- we prefer managed backup, PITR and failover to running Litestream;
- heavy analytical queries start competing with app traffic.

Costs to weigh: every query gains a network hop (about 0.5–1 ms), so query patterns that are free in-process with SQLite need an audit first; SQL moves off the sqlite dialect; the Litestream investment (drills, restore, replication probe, v4 erasure ledger) is replaced; tests lose the fast temp-SQLite DBs.

**Timing**: v4 Phase 3 (T-E08) rebuilds every money table for encrypted columns with the SQLite table-rebuild pattern. Moving to Postgres after it means doing that schema work twice, so the decision (T-SC12) is taken before T-E08 starts, from the T-SC05 and T-SC06 evidence.

### 7. Operations and isolation live elsewhere; deferred items

- Scale-up and scale-down, stage 3 spikes (pre-scale first, static first hit, queue only as a last resort) and monitoring thresholds: [`reference/runbooks/scaling.md`](../reference/runbooks/scaling.md).
- The cross-user isolation rule and the stage table: `requirements.md`, "Capacity and Performance".
- Deferred until a measurement asks for them: ETag/304 keyed on a per-user data version, smaller HTMX swaps, a minijinja engine switch, uvicorn workers before the bigger box.

## Consequences

- Stages 1 and 2 need no architecture change: a few cheap serving and monitoring tasks, a measurement baseline and rehearsed runbooks.
- The k6 baseline (T-SC05) doubles as the "v3 baseline" that v4 T-E13 measures against.
- Postgres has a decision date (before T-E08) and written triggers instead of an open question.
- Stage 3 readiness is a separate gate: full load test, scalability plan, blue/green, warm standby.

## Alternatives considered

- **Microservices** (app, DB, replication split): rejected, see §2.
- **Fixed registration cap or waitlist by default**: rejected by the operator as a product cost; kept only as a load-triggered last resort (`reference/runbooks/scaling.md`).
- **Full rewrite in Rust or C**: rejected; the Python-only prevention regime (ADR-0130) and test suite would not carry over. Targeted native hot paths instead (ADR-0153).
- **SQL aggregation now**: rejected, see §2.
- **Postgres now**: rejected until a §6 trigger fires; decided before v4 Phase 3.
