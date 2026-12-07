# Release and environments

Current rules. Why and history: [ADR-0099](../adr/0099-release-and-environment-policy.md), [ADR-0109](../adr/0109-release-from-github-release-tags.md), [ADR-0110](../adr/0110-single-prod-approval-per-release.md) (superseded by ADR-0111), [ADR-0111](../adr/0111-terraform-declared-host-state.md), [ADR-0121 drill-gate skip](../adr/0121-drill-gate-skip-for-non-deploy-prs.md), [ADR-0149](../adr/0149-drill-gate-is-an-upgrade-from-the-prod-version.md) (ADR-0099, 0109, 0110, 0149 frozen), [ADR-0158](../adr/0158-path-filtered-workflows-are-not-required-checks.md). Runbooks: [deploy.md](runbooks/deploy.md), [rollback.md](runbooks/rollback.md), [github-settings.md](runbooks/github-settings.md).

## Release path

- Prod is released only by GitHub Actions. Nothing builds, applies, deploys or pushes prod images from a laptop or another branch (ADR-0099 §1).
- Trigger: publishing a GitHub release tagged `vMAJOR.MINOR.PATCH` (`release.yml`; `workflow_dispatch` re-runs a tag). A merge to `main` builds nothing for prod (ADR-0109 §1, §3).
- Prod refs: `main`, or a `v*` tag whose commit is an ancestor of `origin/main`. One script decides: `scripts/ci/ref_guard.py` (`ref`, `deploy-tag`, `rollback-target`), called by `release`, `build`, `terraform` (prod), `rollback` (ADR-0109 §2).
- Pipeline (`release.yml`): `guard` (SemVer tag on `main`), `ci`, `build` (immutable `sha-<short>` and version image, cosign-signed), `tf-apply-prod` (environment `prod`, required reviewer), then `tailnet-cleanup-prod` only when the VM was replaced. A release is one approved `terraform apply`: Terraform declares the host state and the host agent converges to it; there is no deploy job and no SSH push (ADR-0111 §1, §5, §7; ADR-0109 §3). The monitor in the apply job waits for the agent status and re-applies the previous refs on failure (ADR-0111 §5).
- One approval per release, at the apply. No `prod-deploy` environment exists (ADR-0110, superseded by ADR-0111 §7; `scripts/check_github_settings.py` fails if it exists). Rollback (`rollback.yml`, `target` input: version, `sha-<hex>` or bare SHA) is an apply with explicit refs on `prod` with reviewers (ADR-0109 §3; ADR-0111 §5).
- A `workflow_dispatch` re-run of `release.yml` needs "Use workflow from" set to the tag and the `tag` input equal to it, so the built commit is the tag commit. The version tag reaches Terraform only through the `image_ref` input (ADR-0109 implementation notes).
- Tags `v*` are operator-created and immutable (tag ruleset) (ADR-0109 §4).
- The only non-GitHub actions: the local-only bootstrap stack (`terraform/bootstrap`), logged break-glass with an org-admin key held outside `terraform/.env`, and the one-time prod DB seed (explicit in-session user go) (ADR-0099 §4).

## Versioning (T-MT02)

- Strict SemVer: MAJOR only for breaking changes, MINOR for features, PATCH for fixes. Operational or infra-only changes (monitoring, host agent, CI, drill tooling, docs) are PATCH even when they add endpoints or tooling; MINOR is for user-facing features. Plans are named by feature, not version.
- Milestones are titled "<version> — <feature>" (for example "3.4.0 — Invite email"; unsequenced: "Data protection (version TBD)"); renumbered at release if another release lands first.

## Credentials and supply chain

- Prod-write credentials exist only in the GitHub `prod` environment; `terraform/.env` holds none (ADR-0099 §5; ADR-0100). The `prod` branch and tag policy is `main` and `v*`, so a release run from a tag matches (ADR-0110 §3). No inbound deploy credential exists and CI holds no SSH key for prod (ADR-0111).
- The host agent accepts a signed image only when the cosign identity is `build.yml@refs/heads/main` or `build.yml@refs/tags/v<release>`; only drill hosts set `allow_branch_builds` (ADR-0099 amendment 2026-11-21, T-Q238).
- A `sha-*` rollback on prod needs that identity and a commit that is an ancestor of `main` (`bp_agent.verify_main_ancestry`; an unreachable API fails closed) (same amendment).
- Every pulled image is `<tag>@sha256:<digest>`; `uv` and `tailscale` are version-pinned; Terraform `render.tftest.hcl` fails an unpinned image (ADR-0099 amendment 2026-11-22, T-Q255).
- `ci.yml` has `permissions: contents: read`; the `ci` job in `release.yml` is capped likewise. `security.yml` reads `.security-allowlist.yml` from `origin/main` and passes ignore args through `env:` (same amendment).
- Operator-only settings: `sha_pinning_required: true`, `allowed_actions: selected` (read by `scripts/check_github_settings.py`). Never widen an environment's branch policy or add a secret without a `tests/architecture/ci_environments.toml` entry and an operator go (ADR-0130 §9).

## Merge gate on `main`

- ADR-0099 (T-Q298) lists 7 required contexts of `protect-main`, each bound to `integration_id` 15368 (GitHub Actions): `drill-gate`; `just ci (Python 3.12, ubuntu-latest)`; `uv lock --check`; `pip-audit (uv.lock)`; `trivy fs (repo)`; `trivy image (rising-dough:scan)`; `tests/e2e (Chromium, Playwright container)`. `REQUIRED_CHECKS` in `scripts/check_github_settings.py` verifies only 3 (`just ci (Python 3.12, ubuntu-latest)`, `drill-gate`, Chromium e2e); the other 4 are enforced by the ruleset only. A new context is recorded in ADR-0099 and, if it should be verified, in `REQUIRED_CHECKS`.
- `visual-gate` becomes required only by operator decision (ADR-0099 amendment 2026-11-22).
- `.github/CODEOWNERS` covers `.github/`, `scripts/ci/`, `terraform/`, `ci_environments.toml`, `workflow_trust.toml`; `test_codeowners.py` guards it. Code-owner review is not enforced (single maintainer, accepted risk) (ADR-0099 amendment 2026-11-23).
- Required workflows from `main` is an accepted gap (personal-account repo) (same).
- Terraform path-filtered checks (`fmt + validate + lint`, `plan (drill)`, `plan (prod)`) are not required (ADR-0158 §2, §3).

## Drill and drill gate

- Drill workflows are `workflow_dispatch` only and share the `drill` concurrency group (queued, never cancelled); `restore-drill.yml` joins it. Check no drill run is queued or running before a dispatch (ADR-0099 §3, amendment 2026-11-07 T-D98).
- `mode=gate` (default) is the pre-merge validation: always torn down once apply was attempted, posts commit status `drill-gate` on the dispatched SHA. `mode=explore` takes `ttl_minutes` (default 60) and `keep`, never posts a status (ADR-0099 amendment T-D98).
- Drill apply needs the `drill` environment's required reviewer (optional since T-D98); destroy, sweeper and smoke use the ungated `drill-teardown`, the plan leg `drill-plan`. TTL is the server tag `expires-at`; a 15-minute sweeper destroys expired drills (ADR-0099 amendments 2026-11-07).
- The gate is an upgrade drill on one VM: baseline is the newest successful `prod` deployment (ancestor of `main`, image present, else fail closed); seed `data/demo.sqlite` and marker rows; upgrade to the PR head (in place, or the replacing path when the PR plan replaces the VM; a plan that contradicts detection fails); roll back to the baseline image (in place only). `drill-gate` is `success` only if every phase passed; the failure text names the phase (ADR-0149 §1 to §7).
- Gate jobs (`drill.yml`, `mode=gate`): `baseline` (`scripts/ci/prod_baseline.py`), `apply-baseline` (the tag's Terraform through the `terraform_ref` input of `terraform.yml`, image = the tag's digest, `drill_allow_empty_db=true`), `smoke-baseline`, `seed`, `detect` (a real plan of the PR head, `host_release.py replaced`), `writer`, `apply-upgrade`, `converge`, `verify`, `apply-rollback`, `verify-rollback`, `teardown`, `gate-result` (ADR-0149 implementation notes).
- The baseline is the tag's Terraform and templates plus its signed image; only the drill tooling (`.github/`, `scripts/ci/`) comes from the PR head. `terraform_ref` is drill-only, refuses `env=prod` and any value that is not a `vMAJOR.MINOR.PATCH` tag; Terraform inputs go in as `TF_VAR_*` env, never `-var` (ADR-0149 §2, T-Q306b).
- Seed: the drill-only `seed-demo` path installs `data/demo.sqlite` from the baseline tag (anonymized, tracked; never prod data, ADR-0132), checks `PRAGMA integrity_check`, writes marker rows (`scripts/ci/rehearsal_marker.sh`) and records the Litestream generation. In place: `server_replaced` must be `false`, every marker row present, same Litestream generation, integrity `ok`, then the rollback with the PR's templates. Replacement: `server_replaced` must be `true`, restore report with the seeded generation, 0 lost rows, integrity `ok`, no rollback phase (ADR-0149 §4 to §6).
- `verify` and `verify-rollback` compare the host's compose networks with the PR's `docker-compose.yml.tpl` (`scripts/ci/compose_networks.py`); a mismatch fails the phase (ADR-0149, T-Q306g). Gate TTL is 240 minutes (a backstop; measured 18 to 25 minutes). The baseline needs GHCR to keep every `v*` image (`image-retention.yml`) and the `prod` deployment records. Accepted risks: releases bundle PRs and no drill runs on the release candidate; host drift on prod is not reproduced (ADR-0149 consequences).
- `tests/unit/deploy/test_compose_upgrade_in_place.py` fails when a compose network of the latest `v*` tag changes definition under the same name (ADR-0099 amendment T-Q305).
- Every PR to `main` needs `drill-gate` on its head SHA. `drill-gate-skip.yml` (`pull_request_target`, base-branch code, `statuses: write` only) posts `success` without a VM only when every changed path is under `docs/` (carve-out: `docs/reference/runbooks/restore-log.md`) or is exactly `tests/architecture/data/docs_budget.toml` (docs word ratchet, docs-guard data only). Anything else, an empty diff, `..` paths or 3000 files means the real gate. Pipeline files may not consume a skippable path (`tests/unit/deploy/test_drill_gate_skip.py`). The verdict is posted only if the live PR head SHA equals the event SHA (ADR-0121 §1 to §4, amendments 2026-11-21 and 2026-12-07).

## Config choices (T-DD11)

Choices in `.github/**` and `terraform/**` (no comment there: it would make a workflow or deploy PR). Choice, why, ADR (historical).

- CI has one matrix row, `ubuntu-latest` + Python 3.12, matching prod (ADR-0018).
- Zone `pl-waw-2`, image `ubuntu_noble`; the region stays `pl-waw` so buckets are unaffected; if the zone sells out, override `scaleway_zone` in tfvars (ADR-0084).
- Terraform `>= 1.10.0` (state locking), one pin (1.17.1) in `terraform/.terraform-version` and every `terraform_version` in workflows; bump together (ADR-0090).
- `cloud_init` is `sensitive(local.user_data)` and `terraform/scripts/mask_plan.py` masks plan output, so plans never print user-data secrets; `plan.bin` is not uploaded (ADR-0098).
- Trivy image scan uses `ignore-unfixed: true`: fail only on findings a rebuild can fix; the runtime stage runs `apt-get upgrade -y` (ADR-0103).
- Litestream replicate config has `identities` as well as `recipients`, and `litestream-entrypoint.sh` forces one new encrypted generation per host (marker file) (ADR-0114).
- Drill tailnet name is `budget-planner-drill-<github.run_id>` (variable `drill_run_id`), so runs never collide (ADR-0116).
- Root volume is `l_ssd`, 10 GB, pinned by a render test against provider default drift (ADR-0118).
- Drill age key pair is a Terraform resource in the drill's own state; the `age` provider is pinned `= 0.1.3`; the root `.terraform.lock.hcl` is committed (ADR-0135).
