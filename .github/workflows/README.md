# Workflows

Policy: ADR-0099, ADR-0109 (production releases happen only from a published
GitHub release whose tag is on `main`, through one dependency-ordered pipeline),
ADR-0117 (DRY workflows: one reusable workflow per capability).

Guard G34 (`tests/architecture/test_workflow_inventory.py`): every
`.github/workflows/*.yml` is named in column 2 of the `## Inventory` table and every
`.github/actions/*/` in column 1 of the `## Composite actions` table; a listed name that
does not exist fails too. Update the row in the same change that adds, renames or
removes a workflow. `Verdict` is the plan decision (#191) for that file.

```
release published (tag vX.Y.Z)
  release.yml  (concurrency: release-prod)
    guard         -> tag is SemVer and an ancestor of origin/main
    ci            -> ci.yml        (workflow_call)
    build         -> build.yml     (needs guard only; also tags the image vX.Y.Z; outputs image-tag, image-digest, image-ref)
    tf-apply-prod -> terraform.yml (needs build; env prod = required reviewers; image_ref = vX.Y.Z@sha256:<digest>;
                                    waits for the host agent status, auto-rollback on failure; ADR-0111)
```

## Inventory

Columns: capability, workflow, entry point (trigger, inputs), used by, verdict.

| Capability | Workflow | Entry point | Used by | Verdict |
|---|---|---|---|---|
| One PR workflow, one required check | `pr.yml` | `pull_request` main; dispatch (`ref`: e2e and a11y checkout); jobs `changes` (classifier `scripts/ci/pr_changes.py`: `docs-only`, `frontend`, `image`, `python`, `terraform`, fails closed), `ci`, `e2e` (Chromium shards only), `e2e-browsers` (Firefox and WebKit, frontend PR only, in `pr-gate`'s `needs`: T-UR40) and `a11y-perf` (advisory, frontend PR only, not in `needs`: T-CS34), `visual`, `security`, `terraform` (T-CS16; each a `workflow_call` of the workflow below), `pr-gate` (needs `changes`, `ci`, `e2e`, `e2e-browsers`, `visual`, `security`, `terraform`, `always()`, skipped passes, failure or cancelled fails). Concurrency per PR, cancel in progress. `ci` is called with `shifted_clock: false` on every PR (T-CS10); a docs-only PR runs `changes`, `ci` and `pr-gate` | every PR; wave verdict `gh workflow run pr.yml --ref <branch>` (works once `pr.yml` is on `main`); `tests/unit/deploy/test_pr_changes.py`; `tests/architecture/test_e2e_required_check.py`; ruleset switch to `pr-gate` is T-CS26 | keep (ADR-0177) |
| Lint, types, guards, tests (incl. lock check) | `ci.yml` | `workflow_call` (inputs `shifted_clock` default true, `docs_only`, `store_durations`); dispatch (`store_durations`: refreshes `.test_durations`); jobs `hooks`, `shard` x4 (pytest-split), `coverage` (combine, fail_under), `collect-check`, `durations`, `pytest-shifted-clock` x4; docs-only runs `hooks` and `just guards` only | `pr.yml` (no shifted clock); `main-ci.yml` (shifted clock); `release.yml`; `drill.yml`; `docs/reference/local-gate-and-ci.md`; `tests/architecture/test_ci_precommit_parity.py`; `.claude/skills/orchestrator-mode/SKILL.md` | keep; `uv sync --locked` is the lock check (ADR-0177) |
| Main and nightly CI (shifted-clock matrix) | `main-ci.yml` | `push` main; nightly cron; dispatch (`gh workflow run main-ci.yml --ref <branch>`); jobs `ci` (calls `ci.yml` with `shifted_clock: true`), `report` (on failure opens or comments on the one open `area:ci` issue "Shifted-clock or main CI failing"; `issues: write` on that job only) | schedule; operator triages; `scripts/ci/ci_failure_issue.py`; `tests/unit/deploy/test_ci_failure_issue.py` | keep (ADR-0177, T-CS10); release runs the same matrix and blocks on it |
| e2e (Chromium, firefox, webkit) | `e2e.yml` | `workflow_call` (`ref`, `browsers`, `browsers_only`, `fail_on_error`); dispatch (same inputs); jobs `e2e-shard` (Chromium, `A11Y_SWEEP=1` so the axe sweep runs in the shards, 4 file shards by `tests/e2e/shard_weights.json`, `tests/e2e/sharding.py`), `e2e-shards-check` (union of shard collections equals the full collection), `e2e` (aggregate, the required-check context), `e2e-browsers` (firefox, webkit; `continue-on-error` unless `fail_on_error`; pr.yml `e2e` passes `browsers: false`, its `e2e-browsers` job passes `browsers_only: true` and `fail_on_error: true` on a frontend PR); no `push` or `pull_request` trigger | `pr.yml`; `tests/architecture/test_e2e_required_check.py`; `justfile` `test-e2e`; `docs/reference/ui-harness.md`; agents read the `pr.yml` run (`.claude/agents/implementer.md`, `reviewer.md`, `brief-common.md`) | keep as the called workflow (T-CS25); the `wi/**` push trigger is removed |
| Advisory perf (Lighthouse) | `a11y-perf.yml` | `workflow_call` (`ref`, `fail_on_error`); dispatch; job `perf` only (axe moved into the e2e shards); no `push` or `pull_request` trigger | `pr.yml`; not a required check; `docs/reference/frontend-toolchain.md`; `docs/reference/local-gate-and-ci.md`; `tests/e2e/test_axe_sweep.py`; `tests/e2e/test_lighthouse_budgets.py` | keep as the called workflow (T-CS25); `pr.yml` runs it only for a frontend PR (T-CS12) |
| Weekly advisory browsers and perf | `weekly.yml` | cron weekly (Mon 04:17 UTC); dispatch; calls `e2e.yml` (`browsers_only`, firefox and webkit) and `a11y-perf.yml` (perf) with `fail_on_error`; job `report` opens or comments on one `area:ci` issue (`scripts/ci/ci_failure_issue.py --title`) | schedule; ADR-0177 section 3 | keep (T-CS12) |
| Visual regression | `visual.yml` | `workflow_call`; weekly cron (jobs `changes`, `visual`, `visual-gate`) | `pr.yml`; `tests/visual/`; `scripts/ci/visual_in_container.sh`; `tests/architecture/test_visual_image_pin.py`; `justfile` | keep; weekly leg and baseline dispatch stay |
| Visual baselines update | `visual.yml` | dispatch (`update_baselines`) | orchestrator (`SKILL.md`: only an agent commits baselines); `tests/visual/README.md`; `docs/reference/ui-harness.md` | keep (survives the `pr.yml` merge) |
| Security scans (pip-audit, trivy fs, trivy image) | `security.yml` | `workflow_call`; `push` main; weekly cron | `pr.yml`; `justfile` (local mirror); `docs/reference/runbooks/security-audit-log.md`; `operator-checklist.md` | keep; the PR run is `pr.yml` (T-CS25); one trivy scan per target (JSON, `trivy convert` to SARIF and table); input `image`: trivy-image and its docker build run on a PR only when image inputs changed, always on main push and cron (T-CS15) |
| Release upgrade drill (ADR-0177, ADR-0149) | `drill.yml` | `workflow_call` from `release.yml` job `drill` (input `image_ref` = the release's `tag@digest`; skips the internal `ci` and `build`) | `release.yml`; `docs/reference/runbooks/drill.md`, `deploy.md`; `tests/unit/deploy/test_drill_workflows.py`, `test_drill_gate_upgrade.py` | keep; `tf-apply-prod` needs it; T-CS28: parallel `lint` job (upgrade lints once there), `detect` plans during the baseline boot, `ttl` beside `image`, 5 s `/ready` polls (target <= 15 min excl. queue) |
| Release (the only prod path) | `release.yml` | release published (tag `vX.Y.Z` on `main`); dispatch (`tag`) | operator; `docs/reference/runbooks/deploy.md`; `operator-checklist.md`; `scripts/ci/ref_guard.py`; `tests/unit/deploy/test_release_approval.py` | keep (guard; ci, build->drill in parallel; tf-apply-prod needs all; ADR-0177) |
| Build and sign image | `build.yml` | `workflow_call`; dispatch (main or `v*` tag on main); cosign keyless | `release.yml`; `drill.yml`; `docs/reference/runbooks/image-retention.md`; `tests/unit/deploy/test_build_workflow.py`; `test_cosign_identity.py` | keep |
| Terraform apply/destroy, all envs | `terraform.yml` | `workflow_call` only (T-CS16: no PR trigger, so no skipped `apply` job on PRs); runs the shared lint job `terraform-lint.yml` first when input `lint` (default true; a run lints once: later calls pass `lint: false`, destroy-only cleanup workflows too); inputs `lint`, `env`, `image_ref`, `rollback`, `replace`, `destroy`, `force_unlock_lock_id`, `sweep_orphans`, `drill_expires_at`, `boot_log_upload`, `setup_token_hash`, `reuse_drill_run_id`, `drill_run_id`, `drill_root_volume_type`, `restore_source`, `drill_allow_empty_db`, `terraform_ref` | `release.yml`; `rollback.yml`; every drill workflow; `scripts/ci/ref_guard.py`, `mask_plan.py`, `tf_env.py`; `tests/architecture/test_ci_terraform_inputs.py` | keep |
| Terraform PR check (fmt, validate, tflint, trivy config, masked plan comment) | `terraform-pr.yml`, `terraform-lint.yml` | `workflow_call` only: `terraform-pr.yml` is the `terraform` job of `pr.yml` (classifier output `terraform`: `terraform/**`, terraform workflows and action, or everything; a PR starts pr.yml only, #191); `terraform-lint.yml` is called by `terraform-pr.yml` and `terraform.yml` | `pr.yml`; `scripts/ci/pr_changes.py`; `tests/unit/deploy/test_terraform_lint_once.py` | keep (T-CS16) |
| Rollback prod | `rollback.yml` | dispatch (`env`, `target` = `vX.Y.Z` or `sha-...`, empty = previous ref in state; `drill_run_id`); applies through `terraform.yml` with `rollback: true` | operator; `docs/reference/runbooks/rollback.md`, `deploy.md`, `restore.md`, `host-state-migration.md` | keep |
| Explore drill (throwaway VM, TTL) | `drill.yml` | dispatch `mode=explore` (`ttl_minutes`, `keep`, `setup_token_hash`, `boot_logs`, `force`) | operator; `docs/reference/runbooks/drill.md`, `deploy.md`, `tailscale-ssh.md` | keep (builds its own image) |
| Drill TTL sweep and manual teardown | `drill-sweeper.yml` | cron `*/15` (scan); dispatch (plain = the scan; `teardown_now=true` or a `force_unlock_lock_id` = destroy now with `sweep_orphans`) | schedule; operator; `docs/reference/runbooks/drill.md`, `break-glass.md`, `github-settings.md`; `scripts/ci/drill_orphans.py`, `drill_lock.py`; `tests/architecture/test_drill_force_unlock_input.py` | keep |
| Restore drill (monthly) | `restore-drill.yml` | cron monthly; dispatch (`force`) | schedule; `docs/reference/runbooks/restore.md`, `restore-log.md`, `key-rotation.md`; `scripts/ci/restore_log_entry.py` | keep |
| Drill lock (shared, T-CS32a) | `drill-lock.yml` | `workflow_call` (input `force`) | `drill.yml`, `restore-drill.yml`, `replace-rehearsal.yml`; `scripts/ci/drill_lock.py`; `tests/unit/deploy/test_drill_lock.py` | keep (ADR-0115) |
| VM-replacement rehearsal | `replace-rehearsal.yml` | dispatch only (T-D156, ADR-0127 section 7) | operator before a host change; `docs/reference/runbooks/deploy.md`, `drill.md`; `scripts/ci/rehearsal_marker.sh`; `tests/unit/deploy/test_replace_rehearsal.py` | keep |
| Tailnet node cleanup (drill, prod) | `tailnet-cleanup.yml` | `workflow_call` (`env`: drill default, prod) | `drill.yml`, `drill-sweeper.yml`, `restore-drill.yml`, `replace-rehearsal.yml`; `release.yml` job `tailnet-cleanup-prod` (after a VM replacement); `tests/unit/deploy/test_tailnet_drill_cleanup.py` | keep (ADR-0117) |
| Prod mail preflight (read-only, T-MT58) | `mail-preflight.yml` | `workflow_call` | `release.yml` job `mail-preflight` (before the prod apply); `tests/unit/deploy/test_mail_preflight.py` | keep |
| Image retention (GHCR) | `image-retention.yml` | weekly cron; dispatch (`dry_run`, default true); deletes on schedule only when var `IMAGE_RETENTION_ENABLED` is true | schedule; `docs/reference/runbooks/image-retention.md`; `scripts/ghcr_retention.py` | keep |
| Due-date reminders (`waiting` issues) | `due-dates.yml` | daily cron (Monday digest); dispatch (`digest`, `dry_run`); removes `waiting`, comments, mails the operator | schedule; `docs/reference/issue-taxonomy.md`, ADR-0181 | keep |
| Project dashboard (GitHub Pages) | `dashboard.yml` | hourly cron; `issues` events; push to `main`; dispatch; builds `index.html` from `scripts/dashboard/collect.py` + `render.py`; deploy job on `main` only (environment `github-pages`); concurrency group `dashboard` | schedule; ADR-0185; `tests/unit/scripts/test_dashboard_render.py` | keep (T-PD04) |
| Key-expiry alert (Scaleway IAM) | `key-expiry.yml` | weekly cron; dispatch (`warn_days`); opens or updates one issue | schedule; `docs/reference/runbooks/key-rotation.md`, `deploy.md` | keep |
| Read-only host diagnostics (T-MT36) | `host-diagnostics.yml` | dispatch (`object`); downloads the bundle the host agent uploaded after its last converge, prints it, uploads an artifact; no host or tailnet access | operator; ADR draft `docs/adr/0180-read-only-host-diagnostics.md`; `tests/unit/deploy/test_bp_agent.py` | keep |
| Mutation run (advisory) | `mutation.yml` | weekly cron; dispatch | schedule; orchestrator `SKILL.md`; `scripts/mutate_report.py`; `scripts/mutation_baseline.json` | keep |
| Issue automation (DoR check) | `issues.yml` | `issues` opened, edited, status_changed, unlabeled | GitHub events; `just issue-check` is the local mirror; `docs/reference/guards.md` | keep |
| Orchestrator wave verdict | `pr.yml` | no own workflow: the verdict is `gh workflow run pr.yml --ref <branch>` (the `pr-gate` result of the run on the branch or its PR) | orchestrator `SKILL.md`, `brief-common.md`; `docs/reference/orchestration.md`; `just check-item` | keep |

Uptime monitoring is not a workflow (no scheduled prod probe exists).

## Composite actions

| Action | Purpose | Used by |
|---|---|---|
| `setup` | uv (pinned, cached), Python, optional just and Node; run after checkout, the job syncs its own dependencies | `ci.yml`, `e2e.yml`, `a11y-perf.yml`, `security.yml`, `mutation.yml`, `issues.yml` |
| `drill-ready` | wait for the drill's `/ready` and the host agent generation and image ref (`agent-timeout`, `require-restore`) | `drill.yml`, `restore-drill.yml` |
| `drill-expiry` | validate the drill lifetime (15..480 min) and emit the `expires-at` tag | `drill.yml`, `replace-rehearsal.yml` |
| `drill-ssh` | SSH agent, `tailnet-join`, host keys and operator SSH; every calling step is time-bounded (`tests/architecture/test_drill_ssh_timeout.py`) | `drill.yml`, `restore-drill.yml`, `replace-rehearsal.yml`; `docs/reference/prod-access.md` |
| `resolve-release-image` | digest-pinned image ref of the newest release (or `main`) | `restore-drill.yml`, `replace-rehearsal.yml` |
| `tailnet-join` | the one pinned `tailscale/github-action` step, as `tag:ci` | `drill.yml`, `drill-ssh` |
| `terraform-env` | export the Terraform inputs as `TF_VAR_*` (`scripts/ci/tf_env.py`) | `terraform.yml`, `drill.yml` |

## Verdicts

- keep: `release.yml`, `build.yml`, `mail-preflight.yml`, `terraform.yml`, `rollback.yml`, `restore-drill.yml`, `replace-rehearsal.yml`, `tailnet-cleanup.yml`, `image-retention.yml`, `key-expiry.yml`, `due-dates.yml`, `dashboard.yml`, `host-diagnostics.yml`, `mutation.yml`, `issues.yml`, `drill-sweeper.yml`; `drill.yml` (explore stays; the upgrade drill is called by `release.yml`, ADR-0177).
- called by `pr.yml` (T-CS25, ADR-0177): `ci.yml`, `e2e.yml`, `a11y-perf.yml`, `visual.yml`, `security.yml`; their `pull_request` and `wi/**` push triggers are gone.
- removed: litestream-plaintext-cleanup (one-off T-D56 ran green 2026-11-18, T-CS31); the script `scripts/ci/litestream_cleanup.py` stays, run by an operator (`restore.md` "Cut-over" step 3). `lock-check.yml` is gone (T-CS25): `uv sync --locked` in `ci.yml`. `drill-gate-skip.yml` is gone (T-CS19, ADR-0177).
- merged into `drill-sweeper.yml`: `drill-destroy.yml` (T-CS31): `gh workflow run drill-sweeper.yml -f teardown_now=true` replaces `drill-destroy.yml`.

Drill flows (T-D90, `drill.yml`; concurrency group `drill` shared with
`restore-drill.yml`, `drill-sweeper.yml`):

```
release.yml: guard -> ci | guard -> build -> drill (workflow_call, image_ref); ci, build, drill -> tf-apply-prod
  drill.yml mode=upgrade: drill-lock -> image -> ttl; baseline -> apply-baseline -> smoke-baseline
    -> seed -> detect -> writer -> apply-upgrade -> converge -> verify -> apply-rollback
    -> verify-rollback; teardown (always() once an apply was attempted) -> tailnet-cleanup
    (no ci, no build; a failed phase fails the called workflow and blocks tf-apply-prod)

dispatch (mode=explore, ttl_minutes, keep, boot_logs)
  ci -> build -> image -> ttl -> apply -> smoke
  keep=false: + teardown; else up until TTL
```

There is no PR drill gate (ADR-0177): the drill runs at release only. `gh workflow run
drill.yml --ref <branch> -f mode=explore -f setup_token_hash=<sha256>` is the only
dispatch. No push or pull_request trigger exists.

```
drill-sweeper.yml  cron */15: Scaleway API server tags expires-at= -> destroy if expired
                   (or tagless and older than 8 h)
                   dispatch -f teardown_now=true (or force_unlock_lock_id): destroy now, sweep orphans
```

Runbook: `docs/reference/runbooks/drill.md`.

Expected configuration: environments `prod` (required reviewers) and `drill`
(reviewers optional, T-D98), plus ungated `prod-plan`,
`drill-plan` (PR plan legs) and `drill-teardown` (every drill destroy path and the
drill smoke job; ADR-0101). The three drill environments hold identical secrets; secrets as listed in `terraform.yml` / `restore-drill.yml` headers;
var `TAILNET_DNS_NAME` (drill environments; the drill is tailnet-only, ADR-0101,
so `drill.yml` smoke joins the tailnet as `tag:ci` and probes
`https://budget-planner-drill.${TAILNET_DNS_NAME}/ready` plus the host agent status; ACL `tag:ci -> tag:drill:443`).
