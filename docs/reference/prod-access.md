# Prod access: SSH and the tailnet

Current rules. Why and history: [ADR-0094](../adr/0094-ssh-only-over-tailscale-port-22-closed.md), [ADR-0101](../adr/0101-drill-environment-is-tailnet-only.md) (frozen). Runbooks: [tailscale-ssh.md](runbooks/tailscale-ssh.md), [break-glass.md](runbooks/break-glass.md).

## Network

- Security group: no inbound TCP 22. Inbound is 80/tcp, 443/tcp, 443/udp only; UDP 41641 stays closed (ADR-0094 §1).
- Host firewall: `ufw allow in on tailscale0 to any port 22 proto tcp`; no plain `22/tcp` rule (ADR-0094 §2).
- Drill has no public DNS and no public 80/443 (`public_web = false`); it is served on its MagicDNS name `budget-planner-drill.<tailnet_dns_name>` with the certificate from `tailscaled`. `module.dns` exists for prod only (ADR-0101 §1).
- The app stays public on prod; users never need Tailscale (ADR-0094 context 3).

## Joining the tailnet

- Terraform uses an OAuth client that owns only `tag:automation` (scope `auth_keys`); `tag:automation` owns `tag:prod`, `tag:drill`, `tag:ci` (ADR-0094 amendment 2026-11-06).
- Auth key: preauthorized, not reusable, `expiry = 3600`, tag `tag:<env>`, ephemeral for drill only. It reaches the host as `/run/tailscale-authkey` (tmpfs, 0600) and is removed after `tailscale up` (ADR-0094 §3).
- No Tailscale SSH: normal sshd, key-only; users `operator` and the restricted `deploy`. Hostname `budget-planner-<env>` (ADR-0094 §3).
- `known_hosts` come from `ssh-keyscan` of `budget-planner-<env>` from a tailnet device (prod: stored once as `DEPLOY_SSH_KNOWN_HOSTS`; drill: scanned each run) (ADR-0094 §6).
- The ACL is not in env state. The policy is `runbooks/tailscale-acl.hujson`, pasted by the operator. Allowed: operator devices to `tag:prod`, `tag:drill` on 22; `tag:ci` to `tag:drill` on 22 and 443, never `tag:prod:22` (ADR-0094 §4 and amendment 2026-11-24; ADR-0101 §1).
- CI workflows that SSH (`deploy`, `rollback`, `restore-drill`) join as `tag:ci` with `tailscale/github-action` pinned to a commit SHA; host secrets hold tailnet names (ADR-0094 §5).

## Break-glass and boot diagnosis (drill only)

- Prod has no public SSH path. Terraform validation rejects `break_glass_ssh_cidrs`, `break_glass_console_password` and `boot_log_upload` unless `env = "drill"` (ADR-0094 amendments 2026-11-07; `terraform/variables.tf`).
- `break_glass_ssh_cidrs`: one SG rule and one `ufw allow from <cidr>` per CIDR; the firewall block runs before the Tailscale join; `tailscale up` runs under `timeout 120`.
- `break_glass_console_password`: only the bcrypt hash enters user-data, for `operator`; `ssh_pwauth` stays false.
- `boot_log_upload`: redacted cloud-init and journal snapshots go to the drill bucket under `boot-logs/` (7-day expiry); nothing is rendered when disabled.
- Prod last resort: `terraform apply -replace` the VM and restore from Litestream ([disaster-recovery.md](runbooks/disaster-recovery.md)) (ADR-0094 §7).

## cloud-init ordering

- `write_files` entries owned by a non-root user or group set `defer: true`; a `users[]` entry named like a stock Ubuntu system group sets `no_user_group: true`; the `docker` group is created by a top-level `groups: [docker]` before `users` (ADR-0094 amendments 2026-11-07, T-D84, T-D87). Enforced by `tests/unit/deploy/test_cloud_init_ordering.py`.

## Drill SSH setup is bounded (T-PR14)

Every calling step (`uses: ./.github/actions/drill-ssh`) in `.github/workflows/*.yml` sets `timeout-minutes: 10`: a composite action's steps cannot carry `timeout-minutes`, so the caller bounds them. Why: gate drill 47117379942 hung about 23 min inside the `tailscale/github-action` cache extract with only the job's 30 min below it. 10 min is about 4x the worst observed SSH step (161 s waiting for a fresh host; 6 to 11 s otherwise). The composite's own loops are already bounded: host wait 72 x (10 s sleep + up to 5 s keyscan), operator login 18 x (10 s sleep + 10 s connect). Enforced by `tests/architecture/test_drill_ssh_timeout.py` (no allowlist).
