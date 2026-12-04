# Post-v3.3.0 storage and monitoring: Tasks

> Plan: [HANDOFF.md](HANDOFF.md). Decision: [ADR-0155](../../adr/0155-host-resource-health-path.md); amendments to [ADR-0111](../../adr/0111-terraform-declared-host-state.md) and [ADR-0119](../../adr/0119-replication-freshness-health-path.md) (2026-12-03).
> Legend: `[P]` parallel-safe, `[S]` sequential, `→ T-PRxx` depends on upstream task.

---

### ✅ T-PR01 [P] Host agent prunes unused images after a successful converge
- Scope: after a successful converge (and after the no-op "already converged" success), run `docker image prune -af`; a prune failure is logged and never fails the converge. Rollback to `previous_ref` then re-pulls (accepted).
- Source: HANDOFF A1; ADR-0111 amendment 2026-12-03.
- Done 2026-12-03: merge 4b8fd39c.

### ✅ T-PR02 [P] Agent refuses to pull on low disk and reports failure on a full disk
- Scope: before `compose pull`, if free space on the Docker data filesystem is under 1.5 GiB, first prune unused images, re-check, and if still low fail with status error code `disk_low` (back-off as other failures). Status writes: when the atomic tmp+rename write fails with `OSError` (ENOSPC), fall back to rewriting the existing status file in place, padded with JSON whitespace to a fixed size (pre-allocated by every successful write), so `release.yml` sees `failed` / `disk_low` instead of timing out.
- Source: HANDOFF A2; ADR-0111 amendment 2026-12-03.
- Done 2026-12-03: merge 4b8fd39c.

### ✅ T-PR03 [P] Harden the replication probe
- Scope: wrap `litestream generations` in `timeout` (60 s; on timeout report error code `generations_timeout`); a failed `write_status` logs to stderr and the loop continues (no exit under `set -eu`, no hang); compose `healthcheck` on the status file's age (unhealthy when older than 15 min, matching ADR-0119's probe heartbeat limit). `restart: unless-stopped` does not restart an unhealthy container by itself, so the healthcheck makes the state visible in `docker ps` and to the host agent and diagnostics; no autoheal tooling.
- Source: HANDOFF A3; ADR-0119 amendment 2026-12-03.
- Done 2026-12-03: merge 5160058a.

### ◻ T-PR04 [S] Find the rest of the disk use (operator)
- Scope: operator-run, needs sudo on prod. Find what else fills the root filesystem beyond old images.
- Source: HANDOFF A4.

### ◻ T-PR05 [S] Read-only host diagnostics (operator decision pending)
- Scope: operator decision pending: journal group on the host versus a `workflow_dispatch` diagnostics workflow.
- Source: HANDOFF A5.

### ✅ T-PR10 [P] Host resource health path
- Scope: `/health/host` (critical) and `/health/host/warning`, thresholds and behaviour per ADR-0155.
- Source: ADR-0155.
- Done 2026-12-03: merge c7adc531.

### ◻ T-PR11 [S] Add the two UptimeRobot monitors after the release (operator) → T-PR10
- Scope: operator adds the monitors for `/health/host` and `/health/host/warning` after the release (ADR-0155 §7).
- Source: ADR-0155 §7.

### ◻ T-PR12 [S] Gate drill and PR for this plan (operator approval) → T-PR01, T-PR02, T-PR03, T-PR10
- Scope: operator-approved gate drill and PR to `main`.
- Source: HANDOFF §D.

### ✅ T-PR13 [S] Formula preview vs Save race (WKFLAKE)
- Scope: a formula preview answering after Save closed the dialog hit a gone `#field-formula-error` (htmx `oobErrorNoTarget`, WebKit e2e flake). The preview slot gets `hx-sync="closest form:replace"` (new-entry and edit-recurring): a newer preview replaces an older one and the form's submit waits for the in-flight preview. Regression: `test_save_while_a_preview_is_in_flight_leaves_no_htmx_target_error`.
- Source: e2e.yml run 47106925846.

### ✅ T-PR14 [S] Bound the drill SSH setup (SSHTIMEOUT)
- Scope: every step using `./.github/actions/drill-ssh` (drill.yml x6, replace-rehearsal.yml x5) sets `timeout-minutes: 10`, so a runner hang fails in 10 min, not the job's 30. Guard: `tests/architecture/test_drill_ssh_timeout.py`. ADR-0094 amendment 2026-12-03.
- Source: gate drill run 47117379942 (hung about 23 min in the tailscale action's cache extract).

### ✅ T-PR15 [S] drill-destroy recovers a cancelled apply (DRILLRECOVER)
- Scope: `drill-destroy.yml` input `force_unlock_lock_id` (UUID-validated, drill destroy only, `terraform force-unlock -force` after init) and an orphan sweep (`scripts/ci/drill_orphans.py`: terminate `budget-planner-drill*` servers not in state, verify none remain after the destroy). No new secret, no new environment. ADR-0101 amendment 2026-12-03; runbook "Stuck lock".
- Source: gate drill 47139237523 (cancelled during apply), 47144938592 (teardown: state lock; next drill lock held by the orphan VM).

### ✅ T-PR16 [S] host_release accepts an empty plan (EMPTYPLAN)
- Scope: `scripts/ci/host_release.py replaced` treats a no-changes plan (no `resource_changes` key) as no replacement, so drill-destroy on an already-empty state succeeds.
- Source: drill-destroy run 47161574767.
- Done 2026-12-03: merge 9b90e128.

### ✅ T-PR17 [S] drill durability bucket gets a new name (DRILLBUCKET)
- Scope: the drill durability bucket is `budget-planner-drill-b-pl-waw` (Terraform local `bucket_name`); prod stays `budget-planner-prod-pl-waw`. The old name is reserved by Scaleway for about 24 h after a console delete of a non-empty versioned bucket. Test `tests/unit/deploy/test_drill_bucket_name.py`; break-glass and tailscale-ssh runbooks updated.
- Source: gate drills 47166226195, 47174858219, 47183435105 (`409 BucketAlreadyOwnedByYou` at baseline apply).
- Done 2026-12-04: see merge.
