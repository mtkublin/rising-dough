# ADR-0173: Private Repository With a Self-Hosted CI Runner on Scaleway

- **Status**: Proposed (2026-11-27)
- **Date**: 2026-11-27
- **Amends** (reference only; both ADRs are frozen, their current rules live in `docs/reference/`): [ADR-0099](0099-release-and-environment-policy.md) (environments need GitHub Pro once private), [ADR-0120](0120-pre-commit-is-the-local-gate.md) (where the PR CI gate runs)
- **Relates to**: [ADR-0032](0032-v3-remote-deployment-scaleway-stardust-warsaw.md) (Scaleway `pl-waw`, cost model), [ADR-0100](0100-least-privilege-ci-credentials.md), [ADR-0108](0108-faster-ci-parallel-tests-and-change-based-inner-loop.md), [ADR-0111](0111-terraform-declared-host-state.md), [ADR-0121](0121-drill-gate-skip-for-non-deploy-prs.md), [ADR-0132](0132-ci-environments-split-by-data-sensitivity.md)
- **Follow-up when this lands**: `docs/reference/release-and-environments.md` and `docs/reference/local-gate-and-ci.md` need the `runs-on` update.
- **Tasks**: T-CS20..T-CS24 (https://github.com/mtkublin/rising-dough/issues/79)

## Context

- The repository `mtkublin/rising-dough` is public. The operator wants to make it private.
- Public repositories get unlimited GitHub-hosted Actions minutes. A private repository on a personal account gets 2,000 min/month (Free) or 3,000 (Pro). After that, minutes are billed. The default spending limit is $0, so with no limit set, Actions stops for the rest of the month.
- Hosted Actions minutes for a private repository are billed past the plan's included minutes, and measured usage is far above them (estimate and cost tables: issue #79).
- **Secret-free workflows.** These workflows use no environment and no secret, and run on PRs, pushes or schedules: `ci.yml` (also `workflow_call` from `release.yml`), `e2e.yml`, `security.yml`, `visual.yml`, `lock-check.yml`, `a11y-perf.yml`, `mutation.yml`. Together they use about 90% of the minutes. Deploy workflows (`build.yml` with cosign keyless OIDC, `terraform.yml`, `release.yml`, `rollback.yml`, `drill*.yml`, `replace-rehearsal.yml`, `restore-drill.yml`, `tailnet-cleanup.yml`, `image-retention.yml`, `key-expiry.yml`, `litestream-plaintext-cleanup.yml`) use environments and secrets, but only a few hundred minutes a month.
- Prod already runs on Scaleway `pl-waw` (ADR-0032). The drill uses `DEV1-S` there (ADR-0032 amendment 2026-11-16), so `DEV1` types are available in the zone.

## Decision

1. **Go private on GitHub Pro.** Keep GitHub as the host. The workflows, environments, rulesets, `ci_environments.toml`, `check_github_settings.py`, GHCR and the PR flow stay as they are. On a private repository environment reviewers and rulesets need Pro (docs/reference/runbooks/github-settings.md, after the docs diet). Moving to another forge (GitLab, Codeberg, a self-hosted Forgejo, Bitbucket) is rejected; see below.
2. **Hybrid runners.**
   - Secret-free workflows (list in Context) run on a **self-hosted runner**.
   - Every job that uses a GitHub environment, a secret or OIDC stays on `ubuntu-latest`. That keeps prod and drill credentials off a host that runs unmerged code (ADR-0100, ADR-0132). Those jobs fit inside Pro's 3,000 included minutes.
   - A guard (T-CS23) fails if a job on the self-hosted label references `environment:`, `secrets.*` (except `GITHUB_TOKEN`) or `id-token: write`.
3. **One switch, safe fallback.** Self-hosted jobs read the repository variable `CI_RUNS_ON` and fall back to `ubuntu-latest` when it is unset (config consequence: the `runs-on` expression is documented at the workflow and in `docs/reference/runbooks/self-hosted-runner.md`). `release.yml`'s call to `ci.yml` uses the same expression, so a release can always fall back.
4. **Runner host.** One `DEV1-L` in `pl-waw`, always on, in its own Scaleway project and Terraform stack, sharing nothing with prod or drill (no tailnet, no prod bucket, no registry write).
5. **Host lifecycle.** The host is disposable, rebuilt weekly by a hosted workflow, and holds no long-lived GitHub credential. Details: `docs/reference/runbooks/self-hosted-runner.md`.
6. **Accepted risk.**
   - A job with the Docker socket can take over the runner VM. The VM holds no secret beyond its runner registration.
   - A compromised dependency in a PR (for example a Dependabot PR) could tamper with later secret-free jobs on the same host, so it could fake a green `ci` check. It cannot reach prod.
   - `build.yml` builds and signs the release image on a hosted runner from `main`. The weekly rebuild limits how long tampering can persist.
7. **Spending guard.** Limits and billing alerts: `docs/reference/runbooks/self-hosted-runner.md`.

## Consequences

- **Cost.** The self-hosted runner costs well below the hosted-minutes alternative; tables, usage estimate and the open GitHub self-hosted price risk (to check before acceptance) are in issue #79.
- **Speed.** One 4-vCPU host with two job slots is slower than many parallel hosted runners, so orchestrator waves queue in CI. The ADR-0108 job-time targets were measured on hosted runners, and T-CS22 re-measures them on the runner.
- **Operations.** The runner is a new failure domain for PR CI; the fallback switch is the mitigation (runbook: `docs/reference/runbooks/self-hosted-runner.md`).
- The `drill-gate` commit status, `e2e.yml` as a required check, the visual gate and ADR-0121's docs-only skip are unchanged. Only where the jobs run changes.
- The repository's public visibility no longer serves as the reason for any setting. Existing secret hygiene (`detect-secrets`, no secrets in the repo) stays.

## Alternatives rejected

- **Stay public.** No cost and no change, but the operator wants the code private.
- **Private, hosted minutes only.** Simplest, but ~$105–225/month, which is several times the self-hosted cost. With the default $0 limit, CI simply stops mid-month.
- **Trim CI to fit Pro's 3,000 minutes.** The estimate is 20k–40k; halving it is plausible, getting under 3,000 is not without dropping required checks. Trimming stays worthwhile on its own (T-CS21).
- **Move to GitLab, Codeberg, a self-hosted Forgejo/Gitea or Bitbucket.** Each would mean rewriting 22 workflows, the environment and approval model (ADR-0099, ADR-0100), the settings guards (`test_workflow_secrets.py`, `check_github_settings.py`), GHCR and the drill-gate commit status. Their free CI is smaller, so a self-hosted runner would be needed anyway. Protected environments with approvals are paid or missing.
- **A bigger dedicated host (`POP2-8C`, ~€240/month with VAT).** It costs more than the hosted minutes it replaces.
- **On-demand runners (one VM per job).** The cheapest compute, but there is no maintained autoscaler for Scaleway, so it would need a controller of our own. Revisit if the always-on host is idle most of the day.
- **Runner on the prod VM or a laptop.** The prod VM must not run unmerged code (ADR-0132) and is sized for the app (1 GB). A laptop runner works only while the laptop is on.
