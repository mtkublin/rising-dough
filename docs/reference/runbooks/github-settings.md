# Runbook: GitHub settings checklist (manual, ADR-0099 / ADR-0100)

**Context.** These settings turn "prod only from main via Actions" into something the platform enforces. They cannot be set from Terraform in this repo; re-check them after any repo transfer and at each key rotation. Tick each box once, record the date at the bottom.

## 1. Environments (Settings > Environments)

- [x] **`prod`**: Required reviewers = you (and prevent self-review only if a second reviewer exists). Deployment branches and tags: **`main` and tag pattern `v*`** (the release runs from a `v*` tag, ADR-0109). Used by `tf-apply-prod` (the single approval per release, ADR-0110; the release is this apply, ADR-0111) and by the apply of `rollback.yml` (env prod). Holds all Scaleway write credentials (ADR-0100).
  - Check the tag rule (T-D134; missing until 2026-11-18, it blocked release `v3.0.0`): `gh api repos/mtkublin/rising-dough/environments/prod/deployment-branch-policies --jq '.branch_policies[]|"\(.type) \(.name)"'` must list `branch main` and `tag v*`.
- [x] **No `prod-deploy`** (ADR-0111): env and deploy secrets gone, checked 2026-12-10.
- [ ] **`prod-restore-read`** (ADR-0132, T-Q218; operator action pending): Required reviewers = you; Deployment branches and tags: **`main` only**. Used only by the `apply` job of `terraform.yml` when called by `restore-drill.yml` (`restore_source: true`). Holds the prod replica read key (`PROD_REPLICA_RO_ACCESS_KEY` / `_SECRET_KEY`) and the **prod** `LITESTREAM_AGE_IDENTITY` (reaches Terraform as `restore_source_age_identity`, ADR-0135; `LITESTREAM_AGE_RECIPIENT` is not needed there), plus copies of the drill apply secrets and variables (section 2 drill column, except `DEPLOY_SSH_PRIVATE_KEY`). **No other environment may hold `PROD_REPLICA_RO_*` or the prod age identity**: `drill`, `drill-plan`, `drill-teardown` hold no age key at all (ADR-0135). Full steps and rotation list: ADR-0132 "Operator checklist".
- [ ] **`prod-plan`** (ungated, used by PR plan leg and `key-expiry.yml`): no reviewers; deployment branches: all branches. It must hold only the **read-only** `ci-plan` key (ADR-0100). Never put write credentials, the prod age identity or a Tailscale OAuth client here (ADR-0132): placeholders for the age identity, app key and GHCR PAT.
- [ ] **`drill`** (apply; reviewer OPTIONAL since T-D98): drill.yml now starts only from a manual `workflow_dispatch`, which is already a human action. For a single-maintainer repository we recommend **no required reviewers** (the approval would only be you approving yourself). If you add Required reviewers (a second maintainer exists), every drill apply waits for approval. Deployment branches and tags: unrestricted, or branches + tag `v*` (the release drill runs from the release tag, ADR-0177; `scripts/check_github_settings.py` asserts it). Used by the `apply` job of `terraform.yml` for explore drills (no prod read key, ADR-0132) and by the `restore-drill` job of `restore-drill.yml` (SSH only).
- [ ] **`drill-teardown`** (ungated, ADR-0101): no reviewers; deployment branches: unrestricted, or branches + tag `v*` (the release drill runs from the release tag, ADR-0177). Used by every drill destroy path (`drill-sweeper.yml` scan + destroy and manual teardown, the `teardown` job of `drill.yml`) and by the drill `smoke` job, the restore drill's `drill-lock`, `verify-destroy` and `report` jobs and the reusable `tailnet-cleanup.yml`, so teardown never waits for approval. Holds the same drill secrets and variables as `drill` (section 2), with a synthetic age pair and no `PROD_REPLICA_RO_*` (ADR-0132), except `DEPLOY_SSH_PRIVATE_KEY`, which lives only in `drill` (the restore drill's `restore-drill` job runs there).
- [x] **`prod-tailnet`** (ungated, T-D156, ADR-0127; created 2026-11-18, both secrets set 2026-11-18): no reviewers (the release apply was already approved); deployment branches and tags: **`main` and tag pattern `v*`** only. Used only by `tailnet-cleanup.yml` with `env: prod` (job `tailnet-cleanup-prod` of `release.yml`, after a release that replaced the VM). Holds only `TS_CLEANUP_CLIENT_ID` / `TS_CLEANUP_SECRET` of `budget-planner-prod-cleanup` (section 4). Without it the cleanup warns and the operator removes the node by hand (`deploy.md`).
- [ ] **`notify`** (ADR-0181, T-MT61b): no reviewers; branches **`main` only**; secrets `NOTIFY_SCW_SECRET_KEY`, `NOTIFY_SCW_PROJECT_ID`, `NOTIFY_TO`. Create it before the workflow reaches `main`.
- [ ] **`drill-plan`** (ungated, ADR-0101): no reviewers; deployment branches: unrestricted, or branches + tag `v*` (the release drill runs from the release tag, ADR-0177). Used by the drill leg of the PR plan in `terraform.yml` (mirrors `prod-plan`). Same drill secrets as `drill`.
- Private repositories: **Required reviewers on environments need GitHub Pro/Team** (or an org plan); on the free plan the setting is unavailable. Not needed with the recommended no-reviewer setup.
- Only relevant if reviewers are configured on `drill`: a run waiting for approval holds the `drill` concurrency group, so the sweeper queues behind it. Approve or cancel pending drill runs promptly.
- [ ] Delete **repo-level** `SCW_ACCESS_KEY`, `SCW_SECRET_KEY` (and any repo-level copy of the env secrets below) so a missing environment secret fails instead of falling back.

## 2. Secrets and variables per environment

Same names in every environment, different values (ADR-0093). The three drill environments (`drill`, `drill-teardown`, `drill-plan`) hold identical copies of the drill column; keep them in sync when rotating (`key-rotation.md`). Verified against `.github/workflows/*.yml`.

| Secret | `prod` | `prod-plan` | `drill`, `drill-teardown`, `drill-plan` | Notes |
|---|:-:|:-:|:-:|---|
| `SCW_ACCESS_KEY`, `SCW_SECRET_KEY` | ci-prod | ci-plan (read-only) | ci-drill | outputs of `terraform/bootstrap/ci` |
| `SCW_DEFAULT_PROJECT_ID` | prod project | prod project | drill project | |
| `SCW_DEFAULT_ORG_ID` | x | x | x | also used by `key-expiry.yml` (prod-plan) |
| `ADMIN_EMAIL`, `APP_DOMAIN` | x | x | x | |
| `OPERATOR_SSH_PUBKEY` | x | x | x | `DEPLOY_SSH_PUBKEY` is unused since ADR-0111; delete it everywhere |
| `GHCR_PULL_PAT` | x | x | x | read:packages only |
| `LITESTREAM_AGE_IDENTITY`, `LITESTREAM_AGE_RECIPIENT` | x | x (placeholder pair) | | prod pair only (ADR-0135). Drill environments (`drill`, `drill-plan`, `drill-teardown`) hold **no age key**: each drill generates its own pair in Terraform state. `prod-restore-read` holds `LITESTREAM_AGE_IDENTITY` (prod) only, no recipient. |
| `BUCKET_ADMIN_PRINCIPALS`, `BUCKET_READONLY_PRINCIPALS` (optional) | x | x | x | |
| `BUCKET_PLAN_PRINCIPALS` (ADR-0157: `["application_id:<ci-plan>"]`) | x | x | | |

ADR-0157: `BUCKET_ADMIN_PRINCIPALS` holds the operator **and** the env's apply identity: prod/prod-plan add `application_id:<ci-prod>`, drill envs add `application_id:<ci-drill>` (`terraform -chdir=terraform/bootstrap/ci output ci_application_ids`).
| `PROD_REPLICA_RO_ACCESS_KEY`, `PROD_REPLICA_RO_SECRET_KEY` | | | x | restore-reader of prod replica; drill only |
| `APP_APPLICATION_ID` | prod app | prod app | drill app | `bootstrap/ci` output `app_application_ids` (ADR-0104) |
| `APP_SCW_ACCESS_KEY`, `APP_SCW_SECRET_KEY` | prod app key | prod app key | drill app key | Litestream identity; prod values read once from prod state, then from `bootstrap/ci` after a rotation (`key-rotation.md`) |
| `RESTORE_READER_APPLICATION_ID` | x | x | | `bootstrap/ci` output `restore_reader_application_id`; prod only |
| `TS_OAUTH_CLIENT_ID`, `TS_OAUTH_SECRET` | prod client | prod client (plan reads only) | drill client | see section 4 |
| `DEPLOY_SSH_PRIVATE_KEY` | | | `drill` only | `restore-drill.yml` job `restore-drill` only (operator SSH over the tailnet; runs in env `drill`, T-D133); not in `prod`, `drill-teardown`, `drill-plan` (ADR-0111) |

| Variable | `prod`, `prod-plan` | `drill`, `drill-teardown`, `drill-plan` |
|---|:-:|:-:|
| `MANAGED_DNS_ZONE` (optional; `true` on prod, unset = `false`). A variable, not a secret (T-D159, ADR-0093 amendment): a secret `true` masks every `true` in the logs and drops job outputs equal to `true` (`server_replaced`). After T-D159 is on `main`, delete the old `MANAGED_DNS_ZONE` secret from `prod` and `prod-plan` | `true` | |
| `TAILNET_DNS_NAME` (ADR-0101), e.g. `tail1234.ts.net` (admin console > DNS; not a secret) | | x |

`drill.yml` no longer reads `DRILL_URL`: the drill has no public DNS (ADR-0101). It derives `https://budget-planner-drill-<run id>.${TAILNET_DNS_NAME}` and joins the tailnet as `tag:ci` for the smoke test.

Repo-level variable (T-D126): `IMAGE_RETENTION_ENABLED` (`true` lets the scheduled `image-retention.yml` delete; unset = dry run). Set to `true` on 2026-11-18 (operator). The `budget-planner` package must be linked to the repo with Actions access role Write ([`image-retention.md`](image-retention.md)). Otherwise none. `GITHUB_TOKEN` is automatic; Trivy SARIF uploads to Code Scanning use it (T-D120).

Unused since ADR-0111, deleted 2026-11-18 (user-approved; no workflow read them, checked by grep): [x] `DEPLOY_SSH_PUBKEY` (all envs), `DEPLOY_SSH_KNOWN_HOSTS`, `PROD_HOST`, `DEPLOY_SSH_PRIVATE_KEY` in `prod`, `DRILL_HOST` (all drill envs), variables `PROD_URL` (prod) and `DRILL_URL` (drill envs). Deleted: `DEPLOY_SSH_PUBKEY` in prod, drill, drill-plan, drill-teardown; `DEPLOY_SSH_KNOWN_HOSTS`, `PROD_HOST`, `DEPLOY_SSH_PRIVATE_KEY` in prod; `DRILL_HOST` in the three drill envs; variable `PROD_URL` (prod); variable `DRILL_URL` in the three drill envs. None existed at repo level. **`DEPLOY_SSH_PRIVATE_KEY` now exists only in `drill`**: the copies in `drill-plan` and `drill-teardown` were deleted on 2026-11-18. `restore-drill.yml` (drill environment) still uses it. `rollback.yml` is an apply through `terraform.yml` and reads the same secrets as a release.

## 3. Branch protection on `main` (Settings > Branches / Rules)

- [ ] Require a pull request before merging; dismiss stale approvals; no bypass for admins (so break-glass changes also land via PR afterwards).
- [x] Require status checks (ruleset `protect-main`): `just ci (Python 3.12, ubuntu-latest)`, **`drill-gate`** (RETIRED by ADR-0177 / T-CS19: nothing posts it any more; remove it from the ruleset together with the switch to `pr-gate`, an operator step, or no PR can merge), `uv lock --check`, `pip-audit (uv.lock)`, `trivy fs (repo)`, `trivy image (rising-dough:scan)`. **Not** `fmt + validate + lint` / `plan (drill)` / `plan (prod)`: `terraform.yml` is path-filtered, so a PR without Terraform changes never posts them and stays blocked. Removed 2026-11-18 ([ADR-0158](../../adr/0158-path-filtered-workflows-are-not-required-checks.md)); the release drill covers the drill apply, and the release plans prod before the approved apply.
- [ ] "Require branches to be up to date before merging" is optional.
- [ ] Require linked conversation resolution; block force pushes and deletions.
- [ ] Restrict who can push to matching branches (operator only).

## 3b. Tag ruleset on `v*` (ADR-0109)

- [x] Settings > Rules > Rulesets > New tag ruleset: target tags matching `v*`, enforcement Active.
- [x] Restrict creations: only the operator (repository admin role or the operator's bypass entry). Nobody else can mint a release tag.
- [x] Restrict deletions and restrict updates (block force pushes): tags are immutable. A wrong release is superseded by a new version.
- [x] Do not add the GitHub Actions app to the bypass list.
- **Done when:** a non-operator `git push origin v9.9.9` is rejected and `git push --delete origin <existing v* tag>` is rejected for everyone.
- Done 2026-11-16 via the API as two rulesets, because one bypass list covers every rule in a ruleset: `release-tags-create` (creation; bypass: repository admin role) and `release-tags-immutable` (update, deletion, non-fast-forward; no bypass).

## 3c. Tamper-resistant merge gate (ADR-0099 amendment 2026-11-21, T-Q239; operator action pending)

`.github/CODEOWNERS` is in the repo (T-Q239). The ruleset edits below are the operator's (Settings > Rules > Rulesets > `protect-main`):

- [ ] Add a **Require workflows to pass** (`workflows`) rule: repository `mtkublin/rising-dough`, path `.github/workflows/ci.yml`, ref `refs/heads/main`.
- [ ] On **each** required status check context (`just ci (Python 3.12, ubuntu-latest)`, `drill-gate`, `uv lock --check`, `pip-audit (uv.lock)`, `trivy fs (repo)`, `trivy image (rising-dough:scan)`) set the source/integration to **GitHub Actions** (`integration_id` 15368). `drill-gate` is retired (ADR-0177); drop it from this list.
- [ ] Do **not** enable "Require review from Code Owners" yet (OQ-24): GitHub never lets a PR author approve their own PR, so with one maintainer it blocks every PR touching CODEOWNERS paths. Enable it once a second reviewer or a review bot exists. Until then `.github/CODEOWNERS` only documents the boundary and auto-requests review; tamper-resistance is the `workflows` rule plus `integration_id` 15368.
- [ ] Repository-admin bypass stays as the operator's merge path. Every bypass is visible in the ruleset's bypass log: Settings > Rules > Rulesets > `protect-main` > Rule insights (filter "Bypassed"), or Settings > Rules > Insights. Check it after merging a PR that touched CODEOWNERS paths.
- **Verify (read-only):** run `scripts/collect_gh_config.sh` (writes to `$OUT`, default `/tmp/gh-config`) and check `$OUT/rulesets.json` shows the `workflows` rule and `integration_id: 15368` on every required context (`require_code_owner_review` stays false until OQ-24 is resolved). Snapshots are not committed; the old ones are at https://github.com/mtkublin/rising-dough/tree/fcc04698/docs/plans/quality-audit/repro/H1/gh_api.

## 3d. Live Tailscale ACL drift check (T-Q238, OQ-24; operator)

`scripts/check_github_settings.py` also compares the live tailnet policy with [`tailscale-acl.hujson`](tailscale-acl.hujson) (the runbook copy; `you@example.com` is replaced by your login). Create a Tailscale API access token (admin console > Settings > Keys, read-only is enough), then run it with the token in the environment only:

```sh
TAILSCALE_API_TOKEN=... TAILSCALE_OWNER_EMAIL=you@yourdomain uv run python scripts/check_github_settings.py
# or just the ACL: TAILSCALE_API_TOKEN=... uv run python scripts/tailscale_acl_drift.py --owner you@yourdomain
```

Without the variables the ACL line is SKIP. The token is never committed or printed; rotate it after use. Drift lines name live-only and runbook-only rules and changed `tagOwners`; fix the live policy or update the runbook copy (docs first), never leave it.

## 4. Tailscale OAuth client (admin console > Settings > OAuth clients)

Three OAuth clients. `budget-planner-automation` is used by every environment; `budget-planner-drill-cleanup` only by the drill environments (it deletes the drill's leftover tailnet node after destroy); `budget-planner-prod-cleanup` only by `prod-tailnet` (it deletes the old prod node after a VM replacement):

| Client | Scope | Tag assigned to the client | Goes to |
|---|---|---|---|
| `budget-planner-automation` | `auth_keys` write | `tag:automation` | `TS_OAUTH_CLIENT_ID` / `TS_OAUTH_SECRET` in `prod`, `prod-plan`, `drill`, `drill-teardown`, `drill-plan` |
| `budget-planner-drill-cleanup` (T-D124) | `devices:core` write | `tag:drill` only | `TS_CLEANUP_CLIENT_ID` / `TS_CLEANUP_SECRET` in `drill-teardown` (used by the reusable `tailnet-cleanup.yml` (T-D133) called from `drill.yml`, `drill-sweeper.yml`, `restore-drill.yml`; formerly the `tailnet-cleanup` jobs of `drill.yml`, `drill-destroy.yml`, `drill-sweeper.yml`) and `drill` (keep in sync) |
| `budget-planner-prod-cleanup` (T-D156; created 2026-11-18) | `devices:core` write | `tag:prod` only | `TS_CLEANUP_CLIENT_ID` / `TS_CLEANUP_SECRET` in `prod-tailnet` only (reusable `tailnet-cleanup.yml` with `env: prod`, called by `release.yml` after a VM replacement) |

- The client is assigned only `tag:automation` (not the machine tags directly). In the ACL (`tailscale-acl.hujson`), `tagOwners` lists `tag:automation` as owner of `tag:prod`, `tag:drill` and `tag:ci`; that is what lets the client mint auth keys for those tags (Terraform `tailscale_tailnet_key`, the workflows' `tailscale/github-action` with `tags: tag:ci`).
- Rotate yearly; see [`tailscale-ssh.md`](tailscale-ssh.md).

### Tailscale admin console prerequisites for the tailnet-only drill (ADR-0101)

- [ ] **DNS > MagicDNS**: enabled.
- [ ] **DNS > HTTPS Certificates**: enabled (Caddy on the drill gets its `*.ts.net` certificate from tailscaled; without this the TLS handshake fails).
- [ ] ACL (`tailscale-acl.hujson`): grant `tag:ci -> tag:drill:443` (the smoke test and `restore-drill.yml` probe `/ready`) in addition to the existing SSH rules. Operators' own devices need `443` to `tag:drill` to browse the drill UI. `tag:ci` has no rule to `tag:prod` (OQ-32, removed 2026-11-24).
- [ ] Copy the tailnet DNS name (e.g. `tail1234.ts.net`) into the `TAILNET_DNS_NAME` variable of `drill`, `drill-teardown` and `drill-plan`.

## 5. Actions settings (Settings > Actions > General)

- [ ] Workflow permissions: read repository contents by default; "Allow GitHub Actions to create and approve pull requests" off.
- [ ] Allow actions: "Allow selected actions"; require full-length commit SHA pinning if available (all workflows already pin SHAs).
- [ ] Fork pull request workflows: require approval for all outside collaborators; do not send secrets to fork PRs.

## 6. GHCR package visibility (T-LC08 audit, T-LC09 flip)

`ghcr.io/mtkublin/budget-planner` is public until T-LC09 (#650). The audit (T-LC08, #649) found every pull already authenticated, so the flip needs no code change. Pull sites and credentials:

| Puller | Credential |
|---|---|
| Prod and drill hosts (`bp_agent.py`: cosign verify, `docker compose pull`) | `ghcr_pull_pat` (`GHCR_PULL_PAT`), rendered into the agent's `DOCKER_CONFIG` (`user_data.tf`) |
| `drill.yml` baseline job (`prod_baseline.py`), `rollback.yml` target job (`host_release.py resolve-ref`), action `resolve-release-image` (used by `restore-drill.yml`, `replace-rehearsal.yml`) | `docker login ghcr.io` with `GITHUB_TOKEN`, job `packages: read` |
| `build.yml`, `release.yml`, `drill.yml` image job | `docker/login-action` / `GITHUB_TOKEN`, `packages: write` |
| `image-retention.yml` (`scripts/ghcr_retention.py`) | token exchange with `GITHUB_TOKEN`, `packages: write` |
| `terraform/scripts/preflight.py` (operator and CI preflight) | Basic auth with the PAT |

Prerequisites before the flip:

- [ ] The PAT is a classic token with `read:packages` only, owned by an account with read access to the package. Record its expiry. `key-expiry.yml` does not cover it yet (it checks Scaleway keys and the feedback token only), so keep a calendar reminder until it does.
- [ ] Package settings (Packages > budget-planner > Package settings > Manage Actions access): the repository `mtkublin/budget-planner` has Read (Write for `build.yml` and retention) so `GITHUB_TOKEN` with `packages: read` can pull a private package.
- [ ] `GHCR_PULL_PAT` is set in every environment that runs `terraform.yml` (prod, drill) and valid.

Operator steps (T-LC09, #650):

1. Run the check below and note the anonymous result (expected: tags listed).
2. Package settings > Change package visibility > Private.
3. Re-run the check: expected 401/403. Then dispatch one release drill or rollback dry path to prove authenticated pulls.

Check anonymous access:

```sh
TOKEN="$(curl -s 'https://ghcr.io/token?scope=repository:mtkublin/budget-planner:pull' | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')"
curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer ${TOKEN}" https://ghcr.io/v2/mtkublin/budget-planner/tags/list
```

200 means public; 401 or 403 means private.

Rollback: Package settings > Change package visibility > Public. Hosts and workflows keep working either way.

## Record

| Date | Operator | Notes |
|---|---|---|
| (fill in) | | |
