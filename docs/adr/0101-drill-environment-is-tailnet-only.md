# ADR-0101: Drill Environment Is Tailnet-Only; Drill Apply Is Human-Gated

- **Status**: Accepted
- **Date**: 2026-11-07
- **Relates to**: ADR-0035, ADR-0036, ADR-0092, ADR-0094, ADR-0099, ADR-0100
- **Amends**: ADR-0092 (drill DNS), ADR-0099 (drill smoke, drill environment), ADR-0100 (ci-drill permissions). Nothing is superseded.

## Context

The drill VM is a throwaway copy of the app that runs arbitrary feature branches and restores a copy of prod data (restore drill). Until now it was public: an A/AAAA record `drill.budget.<domain>` in the prod project's DNS zone, security-group ports 80/443 open, a Let's Encrypt certificate for the public name, and a smoke test from a GitHub-hosted runner. Consequences:

- Anything on a feature branch is reachable from the internet.
- `ci-drill` needs `DomainsDNSFullAccess` on the **prod** project (Scaleway cannot scope DNS permissions to one zone), which is a prod-blast-radius permission held by an environment that any `*-deploy` branch can use.
- Any push to a `*-deploy` branch or any PR applied infrastructure without a human in the loop.

SSH is already tailnet-only (ADR-0094); the web UI should follow.

## Decision

### 1. Drill is reachable over Tailscale only

- **No public DNS.** `module.dns` is instantiated for `prod` only (`count = var.env == "prod" ? 1 : 0`, with a `moved` block so prod state is unaffected). Drill creates no records.
- **No public HTTP(S).** The compute security group opens 80/tcp, 443/tcp and 443/udp only when `public_web = true` (prod). Drill has no public inbound rule except the optional, temporary `break_glass_ssh_cidrs` (unchanged, ADR-0094). Host `ufw` for drill allows 443/tcp only on `tailscale0`.
- **Hostname = MagicDNS name.** Terraform variable `tailnet_dns_name` (e.g. `tail1234.ts.net`, not a secret, validated as `<label>.ts.net`, required when `env = drill`, rejected on prod) yields the drill FQDN `budget-planner-drill.<tailnet_dns_name>` (the VM's tailnet hostname is already `budget-planner-drill`). Prod keeps `<subdomain>.<domain>`. `BUDGET_TRUSTED_HOSTS` follows the same FQDN.
- **TLS from tailscaled.** Caddy serves the `*.ts.net` name and obtains its certificate from the local `tailscaled` through its socket (Caddy has native Tailscale certificate support for `*.ts.net` names, no ACME account or public reachability needed). On drill only, the compose file mounts `/var/run/tailscale` (the directory that holds `tailscaled.sock`, so a tailscaled restart does not leave a stale bind mount) into the Caddy container, publishes 443/tcp+udp only, and the Caddyfile drops the global ACME `email` and the port-80 redirect site. The official Caddy image runs as root, which tailscaled accepts for certificate requests; `TS_PERMIT_CERT_UID` is only needed if Caddy is ever run as a non-root user. Security headers, CSP nonce, rate limit and log filter are identical in both environments. Prod rendering is byte-identical to before.
- **ci-drill loses DNS.** `terraform/bootstrap/ci`: the `DomainsDNSFullAccess` rule on the prod project is removed from the `ci-drill` policy. `ci-prod` and `ci-plan` are untouched. `IAMManager` on `ci-drill` stays (separate pending decision, ADR-0100 alternatives).
- **Smoke from the tailnet.** The `smoke` job of `drill.yml` joins the tailnet as `tag:ci` (same `tailscale/github-action` pin and OAuth secrets as `deploy.yml`) and curls `https://budget-planner-drill.${TAILNET_DNS_NAME}/ready`. `TAILNET_DNS_NAME` is a GitHub environment variable; `vars.DRILL_URL` is no longer used by `drill.yml`. The tailnet ACL must allow `tag:ci -> tag:drill:443`.
- Operator prerequisites in the Tailscale admin console: MagicDNS enabled and HTTPS certificates enabled (otherwise `tailscale cert` and therefore Caddy fail). A stale node of the same name makes the new node register as `budget-planner-drill-1` and the certificate name would not match; drill nodes are ephemeral, so this clears itself within minutes of a destroy.

### 2. Drill apply is human-gated

- Every drill apply (push to `*-deploy`, `workflow_dispatch`, PR pre-merge) runs in GitHub environment `drill`, which has **Required reviewers**. Nothing is applied to the drill project until the owner approves.
- Everything that must never wait runs in ungated environments holding the same drill secrets and variables:
  - `drill-teardown`: every destroy path (`drill-sweeper.yml`, `drill-destroy.yml`, the `teardown` job of `drill.yml`), the sweeper's scan job and the smoke job (a second approval for the same run would be pointless).
  - `drill-plan`: the drill leg of the PR plan in `terraform.yml` (mirrors `prod-plan`, ADR-0093).
- `terraform.yml` selects the environment per job: plan -> `drill-plan`/`prod-plan`; apply with `destroy=true` -> `drill-teardown`; apply otherwise -> `<env>`. Prod destroy is not made ungated (a prod destroy through `terraform.yml` still uses environment `prod`).
- Because the gate protects only the apply, the single credential an unreviewed branch can use is the `drill-plan` one; it holds the same `ci-drill` key. This is accepted: that key is scoped to the drill project (and, after this ADR, no longer to prod DNS), and `drill-plan` and `drill-teardown` can only be reached by workflows already on the repository.
- Note: required reviewers on environments need GitHub Pro/Team for private repositories.

## Consequences

- Drill is invisible from the internet; a compromised feature branch cannot expose a public endpoint or reach prod DNS.
- Prod-project blast radius of the drill credential shrinks (no DNS write on prod).
- Drill needs a working tailnet: MagicDNS, HTTPS certificates, ACL rule `tag:ci -> tag:drill:443`, and the CI runner must join for smoke. Browsers need to be on the tailnet to use the drill UI.
- Every drill apply costs one approval click; teardown, sweeping and plan never wait.
- `restore-drill.yml`'s `/ready` probe moves to the MagicDNS name and passes `tailnet_dns_name` (minimal edit); `deploy.yml` and `rollback.yml` still read `vars.DRILL_URL`, which should now hold `https://budget-planner-drill.<tailnet>.ts.net`.
- Existing drill state has DNS records from earlier runs: the next drill destroy under the old credentials removes them; with the narrowed `ci-drill`, leftover records (if any) must be deleted by the operator (`scw dns record delete`, org admin).

## Alternatives considered

- **Keep public DNS but restrict by IP allow-list**: runner and operator IPs change; still public ACME and prod DNS permission. Rejected.
- **Tailscale Funnel / serve proxy instead of Caddy**: second TLS terminator with different headers; Caddy stays the one reverse proxy (ADR-0036). Rejected.
- **Internal CA / self-signed**: runner and browsers would need trust configuration. Rejected.
- **Gate only PR/branch pushes, not dispatch**: dispatch from a branch is exactly the path to run arbitrary code. Rejected; every trigger is gated.

## Amendment 2026-11-07 (T-D98)

The drill now starts only from `workflow_dispatch` (ADR-0099 amendment, T-D98), which is a human action, so the required reviewer on `drill` is optional; for a single-maintainer repository it is recommended to leave it off (the approval would be redundant). The ungated `drill-teardown` and `drill-plan` environments are unchanged.

## Amendment 2026-11-22 (T-Q255, Q-078): where the drill port control sits

Caddy runs with `network_mode: host` (ADR-0133), so Docker publishes no port for it and `DOCKER-USER` never sees that traffic; the control for 443 on the drill is the host INPUT filter: `ufw allow in on tailscale0 to any port 443` with default deny, plus no public security-group rule. The app is the only published port and is bound to `127.0.0.1:8000`. `render.tftest.hcl` now asserts that the drill renders no published port other than that loopback bind. Binding Caddy to the tailnet address is not done: the address is assigned at join time, after the template is rendered.

## Amendment 2026-12-03 (T-PR15): drill-destroy recovers a cancelled apply

Gate drill 47139237523 was cancelled during `terraform apply` while the Scaleway server create hung. The killed apply left the S3 lockfile `drill/terraform.tfstate.tflock` held (the teardown failed with "Error acquiring the state lock") and a server `budget-planner-drill-vm` that never reached state, so the next drill lock refused (run 47144938592). Until now this needed the org-admin key (CHANGELOG 2026-11-18, break-glass runbook "Stuck lock"). `drill-destroy.yml` now does it with the drill environment secrets only (`drill-teardown`: the `ci-drill` key, scoped to the drill project, ADR-0092); no secret and no environment are added.

- **Unlock.** `drill-destroy.yml` takes a `workflow_dispatch` input `force_unlock_lock_id` (default empty) and passes it to `terraform.yml`, which has the same input. After `terraform init`, only when `destroy` and `env == drill`, a step validates it as a UUID and runs `terraform force-unlock -force <id>`. The input is passed through `env:`, never interpolated into `run:`. Prod destroy ignores it.
- **Orphan sweep.** `drill-destroy.yml` also passes `sweep_orphans: true`. Before the destroy plan, `scripts/ci/drill_orphans.py sweep` lists servers named `budget-planner-drill*` in `SCW_DEFAULT_PROJECT_ID` and removes those whose id is not in `terraform show -json`, by their live state (run 47148186622: `terminate` and `poweroff` both answered HTTP 400 for an orphan stuck in `starting`, run 47151350074: `precondition_failed … invalid state 'starting' for the action 'poweroff'`; `terminate` is documented for a running server, scaleway-cli `server terminate`): `running` -> `terminate` (deletes its `l_ssd` volumes); `stopped` or `stopped in place` -> `DELETE /servers/{id}`; `starting` or `stopping` is awaited, then re-evaluated; `locked`, stuck, or a refused terminate -> `poweroff`, wait for stopped, `DELETE`. This is what `scw instance server delete` does. The state and state_detail are logged before acting, and every HTTP error message carries the first 300 characters of the response body. An API error is a `::warning::` and the destroy still runs. The sweep then waits up to 3 minutes until the orphans are gone (the destroy needs their IP and security group free) and exits 1 if one remains. Volumes the orphan leaves (`l_ssd` after a DELETE, `sbs_volume` after either) are deleted when unused, identified by the orphan's own attachment (by id, not by name). Flexible IPs stay and the destroy removes those in state. Other names and other projects are never touched. After the destroy, `drill_orphans.py verify` fails the run while any prefixed server remains. Sources: scaleway-sdk-go `api/instance/v1`, `api/block/v1`; scaleway-cli `internal/namespaces/instance/v1/custom_server_delete.go`.
- **Drill lock.** `drill-destroy.yml` already sets `DRILL_LOCK_CHECK_VM: "false"`: the lock still refuses on another active drill run, but a VM does not block the workflow that clears it.
- **Why it is safe.** The run holds the `drill` concurrency group and `drill-lock` has just verified that no other drill-group run is active, so no apply can be live: the lock can only be a leftover. An orphan is by definition not managed by state, so removing it cannot corrupt state. The input is a one-off recovery value; a wrong id makes `force-unlock` fail with a warning and the plan then fails if the lock is still held.
- Recovery command: `gh workflow run drill-destroy.yml -f force_unlock_lock_id=<id from the failed run's error>`.

## Amendment 2026-12-04 (T-PR17): the drill durability bucket gets a new name (superseded, see the next amendment)

The drill durability bucket is now `budget-planner-drill-b-pl-waw` (Terraform local `bucket_name`, drill only). Prod keeps `budget-planner-prod-pl-waw`, so no replacement. The old drill name `budget-planner-drill-pl-waw` is reserved by Scaleway for about 24 h after a console delete of a non-empty versioned bucket: the operator deleted it on 2026-12-03 (the hung apply 47139237523 had created it without writing state), and gate drills 47166226195, 47174858219 and 47183435105 failed at baseline apply with `409 BucketAlreadyOwnedByYou: Your bucket is currently being deleted`. Normal teardown (`force_destroy`) empties the bucket and frees the name at once; the break-glass runbook now says to empty a drill bucket before deleting it by hand. The drill state bucket `budget-planner-tfstate-drill-pl-waw` is unchanged.

## Amendment 2026-12-04 (T-PR17, DRILLBUCKETREVERT): the rename is reverted

The drill durability bucket is `budget-planner-drill-pl-waw` again. The rename could not work: the drill's baseline apply checks out `terraform_ref: v3.3.0`, the released terraform, which still uses the old name, so gate drill 47294775654 (head 55b7fe94) failed again with `409 … currently being deleted`. The upgrade phase would also have replaced the bucket under the new name: `force_destroy` would delete the baseline's litestream replica bucket and create an empty one, breaking the write-through and restore checks. The drill now waits for Scaleway to free the old name (about 24 h after the console delete). A future rename has to land in a release first. The break-glass note (empty a drill bucket before deleting it by hand) stays.
