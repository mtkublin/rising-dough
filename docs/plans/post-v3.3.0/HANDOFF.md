# Post-v3.3.0 handoff

Written 2026-12-03. State as of the v3.3.0 release (2026-11-28) and the checks done that evening.

## Where we are

- `main` is at `73f05c55` (merge of PR #54, `ui/sourdough`, the UI redesign). Nothing has merged since.
- Prod runs **v3.3.0** (`ghcr.io/mtkublin/budget-planner:v3.3.0@sha256:8a5757d1…`), released by
  `release.yml` run 46153763234, attempt 2. The checks on 2026-11-28:
  - `/.well-known/bp-deploy-status.json` reported `ok`.
  - `/health`, `/ready` and `/health/replication` returned 200; the newest replica object was 20:18:11Z.
  - The new `/auth/login` page served the new CSS bundle (`/static/rd/css/app.bundle.css`).
  - HSTS was present, and a cross-origin `POST /auth/login` got 403.
- Run log of the pre-release work: `docs/runs/2026-11-27-pre-release.md`.
- Accepted-UI visual baselines (180 PNGs) are committed under `tests/visual/__snapshots__/` (ADR-0154 and its 2026-11-28 amendment). A UI change now needs new baselines from `visual.yml` with `update_baselines=true`.

## What went wrong in the release (context for the follow-ups)

1. **Attempt 1 rolled back on a full disk.** The prod root filesystem was at 95% (8.0 GB, 411 MB free).
   - Seven old app images (~733 MB each, sharing layers, 855 MB reclaimable) had piled up, because the host agent (`terraform/host/agent/bp_agent.py`) never removes images.
   - The v3.3.0 pull filled the disk. The agent could not write its `failed` status either, so `status.json` showed `applying` every ~45 s (each `bp-converge` run plus the 30 s timer) with an empty `error`.
   - `release.yml` waited 600 s, then rolled back to v3.2.1, which converged at 14:42Z.
   - The operator ran `docker image prune -af` (disk went to 70%, 2.5 GB free), re-ran the failed jobs and approved; it converged.
2. **`/health/replication` returned 503 `probe_stale` afterwards.**
   - The probe container (`budget-planner-litestream-probe`) showed as up but had not written its status file since 14:27:44Z, most likely hung in `litestream generations` (no timeout) or on the full disk.
   - Backups themselves were fine. `docker restart budget-planner-litestream-probe` fixed it.
3. **Debugging was blind.** `operator` cannot read the journal (not in `systemd-journal`), `dmesg`, `/data` or `/var/lib/budget-planner/replication/`. The cause was inferred from the status-file pattern and `df`.

## Remaining work

### A. Prod storage and monitoring (do before the next release)

These are not yet tasks and have no ADR text yet. Per CLAUDE.md, the first step is an ADR-0111 amendment (agent) and an ADR-0119 amendment (probe), plus task entries in a plan.

| # | Item | Notes |
|---|------|-------|
| A1 | **Host agent prunes unused images after a successful converge.** | Keep the running ref and `previous_ref` (rollback target). `docker image prune -af` removes only images with no container, but a rollback must then re-pull, which is acceptable. Prod has room for about 2 more releases (2.5 GB free on 2026-11-28). A bigger disk is not a cheap option: prod is `STARDUST1-S` (`terraform/main.tf:128`), which allows at most 10 GB of local SSD (ADR-0118, `root_volume_size_gb = 10`). Growing it means changing the instance type or using `sbs_volume`. |
| A2 | **Agent checks free disk space before pulling, and reports a failure even when the disk is full.** | Add a `disk_low` error code when free space is under ~1.5 GB before `compose pull`. The failure-status write must not depend on free space (pre-allocate, or write to tmpfs). Then `release.yml` shows a real error instead of timing out after 600 s. |
| A3 | **Harden the replication probe.** | In `terraform/cloud-init/compose/litestream-replication-probe.sh`: wrap `litestream generations` in `timeout`; make a failed `write_status` log and carry on, not exit or hang under `set -eu`. Add a compose healthcheck on the status file's age so Docker restarts a stuck probe. Note: `restart: unless-stopped` does not catch a hang. |
| A4 | **Find the rest of the disk use.** | After the prune: 5.6 GB used, of which images are ~2.7 GB and `/var/log` 196 MB. The rest is probably the OS, `/data` (database plus Litestream shadow WAL) and Docker overlay files; it needs `sudo du -xsh /*`. Decide whether log rotation, journald limits or shadow-WAL retention need limits. |
| A5 | **Read-only host diagnostics.** | Either add `operator` to `systemd-journal` (read-only), or add a `workflow_dispatch` "host diagnostics" workflow that uploads `journalctl -u bp-converge`, `df`, `docker ps -a` and the probe log as an artifact. The second fits ADR-0111 (no SSH deploy path) better. Operator decision. |

Suggested shape: one docs item (amendments and tasks), then one implementer item covering A1+A2 (agent and its tests in `terraform/host/agent/`), one covering A3, and a gate drill. A4 and A5 come after.

### B. UI follow-ups (already in `docs/plans/ui-redesign/tasks.md`)

| Task | What | Notes |
|------|------|-------|
| T-UR99 | Remove `'unsafe-inline'` from the CSP `style-src`. | Chromium and Firefox showed 0 violations with a nonce-only policy. WebKit shows 3 `style-src-attr` violations on the native `<select class="rd-select">` in `fragments/ledger/filter-bar.html`, with an empty sample. Work so far is on the remote branch `wi/ui/sourdough/CSP` (`351d7930`, plus `e922f370`). |
| T-UR100 | Today and the forecast raise or return 503 when an FX rate is missing. | Low risk on prod (PLN only), but real once multi-currency accounts exist. |
| T-UR101 | `audit_frontend` `overflowingElements` skips scroll-container descendants. | Tooling. |
| T-UR102 | `tests/e2e/test_today_legend.py` uses `date.today()` (with a noqa). | Switch to the clock seam (ADR-0140). |
| T-UR103 | An invalid "can I afford" input re-renders empty. | Keep the typed value and show the error. |
| T-UR104 | The ledger category chip has no `title` when truncated below 48rem. | Add `title="{{ row.category_name }}"` in `fragments/rows/transaction-row.html:18`; the accessible name is already in the DOM. |

T-UR17 (release) is still open in `tasks.md`. The operator skipped the post-merge explore drill, so close it as "released v3.3.0 2026-11-28; gate drill only, no explore drill" in the next docs pass.

### C. Open operator decisions

1. **The category picker creates expense categories only** (inline create, T-UR68, `POST /categories/picker`). OK, or should it offer income too?
2. **ADR number clashes.** ADR-0154 is on main. Open PRs use overlapping numbers:
   - #59 `chore/designer-handoff` (draft, also ADR-0152 UI reviewer, ADR-0154/0155)
   - #60 `docs/perf-scaling` (ready, ADR-0151..0153)
   - #61 `docs/landing-page` (draft, ADR-0151)
   - #62 `docs/invite-email` (draft, ADR-0151)
   - #64 `docs/pwa` (draft, ADR-0151)
   - #65 `docs/self-hosted-runner` (draft, ADR-0151)

   They were waiting for #54, which is merged, so each needs renumbering (the next free ADR is 0155) and a merge from `main`. Decide the merge order first, because each merge shifts the numbers for the rest.
3. **Stale remote branches.** `wi/ui/sourdough/O2`, `QFIX10`, `QFIX11`, `QFIX12` hold diagnostic commits from 2026-11-25 and were never merged. Recommend deleting them. Keep `wi/ui/sourdough/CSP` until T-UR99 is done.
4. **`SETUP_TOKEN_HASH` prod secret: not needed.** `/setup` only opens on a database with no credentialed user (`services/setup.py:72-81`), and prod has one. Only explore drills need a hash, and since T-UR22 `drill.yml` requires `setup_token_hash` for `mode=explore`.

### D. Process notes for the next session

- Releases need an actual GitHub release: `gh release create vX.Y.Z --target <full main sha> --generate-notes`, then the operator approves the prod `terraform apply` (ADR-0109). Re-run a failed release with "Re-run failed jobs" or `release.yml` `workflow_dispatch` with `tag`.
- Changing `.github/workflows/terraform.yml` on a PR leaves the Terraform runs `action_required` until the operator approves them in the GitHub UI. Agents cannot approve them, and the auto-mode check blocks it correctly.
- The `ready_for_review` event re-runs `drill-gate-skip`; docs-only tips skip the visual suite (the gate passes on skipped).
- Gate drill before merge: `gh workflow run drill.yml --ref <branch> -f mode=gate`, after checking no drill-group run is queued (`drill`, `drill-destroy`, `restore-drill`, `drill-sweeper`).
