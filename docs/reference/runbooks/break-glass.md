# Runbook: Break-glass (org-admin key)

**Context.** ADR-0099/ADR-0100: prod changes ship only from GitHub Actions on `main`. The org-admin Scaleway key is stored only in the operator's password manager. It is not in `terraform/.env`, not in GitHub, not in shell profiles. Using it is an exception that is logged.

## When allowed

- GitHub Actions is down or the `prod` environment cannot run, and the change is urgent (outage, security fix).
- A Terraform state lock is stuck and CI cannot clear it (see "Stuck lock").
- The CI credentials are broken (expired, deleted, policy drift) and must be re-issued: apply `terraform/bootstrap/ci`.
- Applying the bootstrap roots (`terraform/bootstrap`, `terraform/bootstrap/ci`), which CI never applies (ADR-0096).

Not allowed: convenience, "quick" prod edits, testing. Use the drill environment for experiments.

## Preconditions

- Password manager entry `Scaleway org-admin (break-glass)` holds access key, secret key, organization id, project ids.
- Work from `main` at the commit you intend to ship (the same one CI would run), clean tree.

## Procedure

1. **Fetch the key** into the current shell only. Never write it to a file.
   ```sh
   read -rs SCW_SECRET_KEY; export SCW_SECRET_KEY      # paste, Enter
   export SCW_ACCESS_KEY=SCWXXXXXXXXXXXXXXXXX
   export AWS_ACCESS_KEY_ID=$SCW_ACCESS_KEY AWS_SECRET_ACCESS_KEY=$SCW_SECRET_KEY
   ```
2. **Scratch copy of the exact commit** (no local junk, no `.env`):
   ```sh
   SCRATCH=$(mktemp -d) && git archive HEAD terraform | tar -x -C "$SCRATCH"
   cd "$SCRATCH/terraform"
   ```
3. **Inputs** as `TF_VAR_*` environment variables (same names CI uses, ADR-0093), from the password manager. Never use a tfvars file with secrets.
4. **Init and plan, piped through the masker** (ADR-0098), saving the binary plan:
   ```sh
   terraform init -reconfigure -backend-config=envs/prod/backend.hcl
   terraform plan -out=tfplan -no-color 2>&1 | python3 <repo>/terraform/scripts/mask_plan.py
   ```
   Read the plan. Anything unexpected: stop.
5. **Apply the saved plan only** (never `apply` without a plan file):
   ```sh
   terraform apply tfplan
   ```
6. **Clean up**: `rm -rf "$SCRATCH"; unset SCW_ACCESS_KEY SCW_SECRET_KEY AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY`; close the shell.

## Stuck lock

State uses `use_lockfile` (an object `<key>.tflock` in the state bucket).

**Drill state: no org-admin key needed** (ADR-0101 amendment 2026-12-03, T-PR15). Take the lock ID from the failed run's "Error acquiring the state lock" and dispatch:

```sh
gh workflow run drill-sweeper.yml -f force_unlock_lock_id=<LOCK_ID>
```

The run checks that no other drill run is active, force-unlocks, terminates any `budget-planner-drill*` server that is not in state (a cancelled apply leaves one), destroys, and fails if a server remains. Everything below is for the prod state, or when `drill-sweeper.yml` itself cannot run.

Before deleting a drill bucket by hand, empty it first (every object version and delete marker). Deleting a non-empty versioned bucket reserves its name for about 24 h (ADR-0101 amendment 2026-12-04, T-PR17), and the next apply fails with `409 BucketAlreadyOwnedByYou: Your bucket is currently being deleted`.

First check no CI run is active (GitHub Actions UI). Then:

```sh
terraform force-unlock <LOCK_ID>          # the ID is printed in the failed run's error
```

If the ID is lost, delete the lock object `prod/terraform.tfstate.tflock` (or `drill/...`) with the admin key. Only force-unlock when you are sure no apply is running: unlocking during a live apply corrupts state. Versioning on the state bucket allows rollback of a bad state write.

## After use (mandatory)

1. Append a dated line to `docs/CHANGELOG.md` stating why break-glass was used, what was applied (plan summary, commit SHA), and who ran it. Land it through a normal PR.
2. If the change was not already on `main`, land it on `main` so the next CI run sees no drift.
3. **Rotate the org-admin key** if it touched a laptop with other tooling, appeared in any output, or per yearly cadence ([`key-rotation.md`](key-rotation.md)).
4. Confirm the next scheduled `terraform plan` in CI shows no unexpected diff.

## Revert to normal

Normal state = the laptop holds no prod-write key and CI applies via the `prod` environment. Verify: `env | grep -E 'SCW_|AWS_'` is empty and `grep -c SCW terraform/.env` is 0.

## Troubleshooting

- **403 on state bucket**: the admin principal must be in `state_admin_principals` of `terraform/bootstrap/ci` (bucket policy allow-list, ADR-0091). Fix by applying that stack with the admin key (the owner can still edit the bucket policy through the console).
- **Plan wants to recreate the instance**: stop; do not apply. See `deploy.md`/`disaster-recovery.md`.

## Break-glass log

### 2026-11-22 break-glass (v3.1.0 compose network recreate failure)

- **Who / when**: operator, on the prod host, 20:39 to 20:56 UTC. Outage (502) for that window.
- **Trigger**: release v3.1.0 `compose` failed with `error while removing network: network budget-planner_edge has active endpoints`. ADR-0133 added an `ipam` subnet to the existing `edge` network; compose tried to recreate it while the old bridged Caddy was still attached. The v3.0.8 rollback failed the same way.
- **Repair (on the host, not the org-admin key)**: `sudo docker compose -f /etc/budget-planner/docker-compose.yml down --remove-orphans` (never `-v`; data stays on the volumes), then `sudo systemctl start bp-converge.service` to converge with main's template.
- **Result**: prod back at 20:56 UTC; v3.1.0 released successfully at 21:05 UTC. `budget-planner_edge` now exists on `172.28.0.0/24`.
- **Root cause and permanent fix**: T-Q305 (ADR-0133 amendment). `edge_v2` uses `172.30.0.0/24`; the guard checks subnet overlap against the latest tag. This entry is the manual recovery only; do not repeat it for a compose network change.
