# Runbook: self-hosted CI runner on Scaleway (ADR-0151, Proposed)

**Context.** Secret-free workflows run on one self-hosted runner so a private repository does not burn GitHub-hosted minutes. Trust boundary and accepted risk: ADR-0151 §2 and §6. Tasks: https://github.com/mtkublin/rising-dough/issues/79.

## Host

- One `DEV1-L` (4 vCPU, 8 GB, 80 GB local SSD) in `pl-waw`, always on, one Flex IPv4 (github.com has no IPv6).
- Two runner processes, so two jobs run at once. pytest uses `-n 2` on it (`PYTEST_WORKERS=2`).
- Own Scaleway project and Terraform stack `terraform/ci-runner` with its own state key in the existing state bucket. No tailnet, no prod bucket, no registry write.

## Lifecycle

- The host is disposable. Cloud-init installs Docker and the runner and registers it.
- It is rebuilt weekly and on demand by the hosted workflow `ci-runner.yml`, in a `main`-only environment `ci-runner` that holds the scoped Scaleway key and a fine-grained token.
- The workflow mints a one-hour registration token and passes it in user data. No long-lived GitHub credential stays on the host.
- Each job runs in a fresh container; the workspace is cleaned between jobs. Caches (uv, npm, Playwright browsers, Docker layers) live on the local SSD and a rebuild drops them.
- Operations: about 1-2 h/month (unattended-upgrades, runner version, disk cleanup). The weekly rebuild takes the latest runner.

## Switch and fallback

- `CI_RUNS_ON` repository variable set to `["self-hosted","linux","x64","rd-ci"]` turns the runner on; deleting it falls back to `ubuntu-latest`. Use the fallback when the runner is down or being rebuilt.

## Spend guard

- Set a GitHub Actions spending limit that covers hosted fallback for a few days (about $25; operator, T-CS24).
- Set a Scaleway billing alert at 2x the expected runner cost, as ADR-0032 does for prod.
