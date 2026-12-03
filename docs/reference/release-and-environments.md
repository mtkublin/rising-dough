# Release and environments

Current rules. Why and history: [ADR-0099](../adr/0099-release-and-environment-policy.md) (frozen), [ADR-0109](../adr/0109-release-from-github-release-tags.md), [ADR-0110](../adr/0110-single-prod-approval-per-release.md), [ADR-0121 drill-gate skip](../adr/0121-drill-gate-skip-for-non-deploy-prs.md), [ADR-0149](../adr/0149-drill-gate-is-an-upgrade-from-the-prod-version.md), [ADR-0158](../adr/0158-path-filtered-workflows-are-not-required-checks.md). Runbooks: [deploy.md](runbooks/deploy.md), [rollback.md](runbooks/rollback.md), [github-settings.md](runbooks/github-settings.md).

## Release path

- Prod is released only by GitHub Actions. Nothing builds, applies, deploys or pushes prod images from a laptop or another branch (ADR-0099 §1).
- Trigger: publishing a GitHub release tagged `vMAJOR.MINOR.PATCH` (`release.yml`; `workflow_dispatch` re-runs a tag). A merge to `main` builds nothing for prod (ADR-0109 §1, §3).
- Prod refs: `main`, or a `v*` tag whose commit is an ancestor of `origin/main`. One script decides: `scripts/ci/ref_guard.py` (`ref`, `deploy-tag`, `rollback-target`), called by `release`, `build`, `terraform` (prod), `deploy` (prod), `rollback` (ADR-0109 §2).
- Pipeline: ci, build (immutable `sha-<short>` and version image, cosign-signed), `terraform apply prod` (environment `prod`, required reviewer), deploy prod (SSH image swap over the tailnet), smoke `/ready` (ADR-0099 §2, ADR-0109 §3).
- One approval per release, at apply. The deploy job runs in `prod-deploy` (no reviewers; only deploy-side secrets; branch policy `main` and `v*`) and `needs: tf-apply-prod`. Rollback stays on `prod` with reviewers (ADR-0110 §1 to §5).
- Tags `v*` are operator-created and immutable (tag ruleset) (ADR-0109 §4).
- The only non-GitHub actions: the local-only bootstrap stack (`terraform/bootstrap`), logged break-glass with an org-admin key held outside `terraform/.env`, and the one-time prod DB seed (explicit in-session user go) (ADR-0099 §4).

## Credentials and supply chain

- Prod-write credentials exist only in the GitHub `prod` environment; `terraform/.env` holds none (ADR-0099 §5; ADR-0100). `prod` and `prod-deploy` branch policy is `main` and `v*` (ADR-0110 §3).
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
- `tests/unit/deploy/test_compose_upgrade_in_place.py` fails when a compose network of the latest `v*` tag changes definition under the same name (ADR-0099 amendment T-Q305).
- Every PR to `main` needs `drill-gate` on its head SHA. `drill-gate-skip.yml` (`pull_request_target`, base-branch code, `statuses: write` only) posts `success` without a VM only when every changed path is under `docs/` (carve-out: `docs/plans/v3/runbooks/restore-log.md`). Anything else, an empty diff, `..` paths or 3000 files means the real gate. Pipeline files may not consume a skippable path (`tests/unit/deploy/test_drill_gate_skip.py`). The verdict is posted only if the live PR head SHA equals the event SHA (ADR-0121 §1 to §4, amendment 2026-11-21).

## Config choices (folded from ADRs, T-DD11)

Choices that live in `.github/**` and `terraform/**`, where a comment would make a deploy or workflow PR. Each is the choice, why, and the ADR (historical).

- CI runs one matrix row, `ubuntu-latest` + Python 3.12, running `just ci`: one OS and Python are what prod runs (ADR-0018). The only matrix in `ci.yml` is the frozen-clock list.
- Compute zone is `pl-waw-2` (variable `scaleway_zone`, default and `terraform.tfvars.example`; also `SCW_DEFAULT_ZONE` in `restore-drill.yml`) and the image `ubuntu_noble` (plain marketplace Ubuntu 24.04, no InstantApps). The region stays `pl-waw`, so buckets (Litestream replica, state) are unaffected. If the zone sells out, override `scaleway_zone` in tfvars (ADR-0084).
- Terraform floor is `required_version = ">= 1.10.0"` in `terraform/versions.tf` (below it `init` fails instead of running without state locking). Every `terraform_version` in `.github/workflows/*.yml` and `terraform/.terraform-version` is the same pin (1.17.1); bump all in one PR (ADR-0090).
- The compute `cloud_init` is `sensitive(local.user_data)` so plans mask rendered user-data secrets. `terraform/scripts/mask_plan.py` masks secret patterns in every plan, show and apply output in `terraform.yml`, and `plan.bin` is not uploaded; use `just tf-plan-safe <env>` locally. A user-data change needs `-replace=module.compute.scaleway_instance_server.app` (ADR-0098).
- `security.yml` trivy image scan sets `ignore-unfixed: true` (fail only on HIGH/CRITICAL findings a rebuild or bump can fix; the runtime stage runs `apt-get upgrade -y` so builds pick up fixes). `trivy fs`, `pip-audit --strict` and `.security-allowlist.yml` stay strict (ADR-0103).
- The Litestream replicate config carries both `recipients` and `identities: [$LITESTREAM_AGE_IDENTITY]`, so the replicator can read back what it wrote. `terraform/cloud-init/compose/litestream-entrypoint.sh` removes the local meta dir once per host (marker `/data/.litestream-age-generation`) so a new, fully encrypted generation starts; the DB and WAL are untouched (ADR-0114).
- The drill tailnet name is unique per run: variable `drill_run_id` (digits, empty on prod) gives `budget-planner-drill-<id>` from `github.run_id`; it matches the cleanup pattern `budget-planner-drill(-[0-9]+)?` (ADR-0116).
- The server root volume is declared `l_ssd`, 10 GB, not the provider default, and a render test pins it so a provider default change cannot move the host to SBS silently. Changing it replaces the VM (data restores from Litestream) (ADR-0118).
- On `env == "drill"` the replica age key pair is a Terraform resource (`age_secret_key.drill`) in the drill's own state, so drills hold no `LITESTREAM_AGE_*` secrets and teardown destroys the pair. The `age` provider is pinned `= 0.1.3` (`koendelaat/age`: current age library, one resource, no network). The root `.terraform.lock.hcl` is committed with `linux_amd64` and `darwin_arm64` hashes (ADR-0135).
