# ADR-0177: CI Shape: Release-Only Drill, One PR Workflow, One Required Check

- **Status**: Accepted (operator decision 2026-12-07); amended by [ADR-0180](0180-upgrade-drill-dispatch-on-a-work-branch.md) (upgrade drill dispatch on a work branch)
- **Date**: 2026-12-07
- **Supersedes**: [ADR-0121](0121-drill-gate-skip-for-non-deploy-prs.md)
- **Amends**: [ADR-0099](0099-release-and-environment-policy.md) (pre-merge drill and required contexts; release order), [ADR-0140](0140-canonical-clock-and-today-dependency.md) amendment 2026-11-23 item 4 (shifted-clock matrix leaves the PR path)
- **Relates to**: ADR-0117, ADR-0120, ADR-0130 §8, ADR-0149, ADR-0150, ADR-0158
- **Tasks**: T-CS18 and the plan `ci-speed` (feature #191)

## Context

A PR to `main` ran 7 workflows and 25 check runs (PR #415); `e2e.yml` and `a11y-perf.yml` fired on both `push: wi/**` and `pull_request`. Seven required contexts made every check change a ruleset change. The `drill-gate` took 27 to 34 min per PR (10.5 min of it a CI rerun, 2 min a second image build) behind one shared `drill` concurrency group. v3.3.1 took 15 min to release with no drill.

## Decision

### 1. The drill runs at release only

No PR drill, not for `.github/`, `terraform/`, `deploy/` or any other path. `drill-gate` is no longer a required context; `drill-gate-skip.yml` and its classifier are deleted (ADR-0121 superseded). `drill.yml` keeps `mode=explore`; `mode=gate` and the `drill-gate` commit status go. The drill stays the ADR-0149 upgrade drill.

### 2. Release job graph (`release.yml`)

```
guard -> ci (incl. 4 shifted-clock jobs) ----------------\
      -> build (no wait for ci) -> drill (holds `drill`) --> tf-apply-prod (approval) -> tailnet-cleanup-prod
```

- `build` needs `guard` only. It publishes and signs the release image once.
- `drill` starts right after `build` and runs alongside `ci`. It deploys the digest `build` pushed. It runs no CI of its own and builds no image. It holds the shared `drill` concurrency group (queued, not cancelled) and always tears down.
- `tf-apply-prod` needs `ci`, `build` and `drill` all green. An image that failed CI or the drill never reaches prod.
- Budget: drill at most 15 min excluding queue; a release at most 20 min from publish until `tf-apply-prod` waits for approval, excluding `drill` queue time.
- Fix-forward: a deploy-breaking change on `main` shows at the next release drill, which blocks that release until the fix is on `main`. This is the accepted risk of dropping the PR drill.

### 3. One PR workflow, one required check

- `pr.yml` holds every PR job (`ci`, e2e, a11y, visual, lock check, the PR part of security). Triggers: `pull_request` (to `main`) and `workflow_dispatch` (`ref` input) only. No `push` trigger, so `wi/**` branches run nothing on push. Concurrency is one group per PR with `cancel-in-progress`.
- A `changes` classifier job emits `docs-only`, `frontend`, `image` (Dockerfile, `pyproject.toml`, `uv.lock`, `src/`, `migrations/`, `deploy/docker-entrypoint.sh`) and `python`. Jobs are gated on its outputs. The classifier is an allowlist and fails closed (an unknown path runs everything).
- `pr-gate` is the one aggregate job: `needs` every other job, `if: always()`, fails when any needed job failed or was cancelled; a job skipped by the classifier counts as pass.
- The required-check set of `protect-main` becomes `pr-gate` only (pattern of ADR-0158: path-filtered jobs are never required themselves). The ruleset switch is an operator step after `pr.yml` is on `main` and has run green; until then the old contexts stay required.
- Every PR still runs the full non-e2e suite and the full Chromium e2e suite, both sharded to meet the targets: p50 push to green `pr-gate` at most 5 min for a code PR, at most 2 min for a docs-only PR. a11y runs inside the Chromium e2e job (`A11Y_SWEEP=1`).
- The lock check is `uv sync --locked` in the python job; `lock-check.yml` goes.

### 4. Checks leaving the PR path

Every check that runs before prod today still runs; none is dropped.

| Check | Now runs | Who acts on failure |
|---|---|---|
| drill (upgrade, rollback) | `release.yml`, alongside `ci`, before `tf-apply-prod` | operator; the release blocks; fix forward |
| shifted-clock matrix (4 jobs, full non-e2e suite) | `main` push, nightly schedule, `release.yml` | failed `main` or nightly run opens or comments on one `area:ci` issue, operator triages; a failed release matrix blocks the release |
| firefox, webkit e2e, perf | PR only when the classifier says `frontend`; weekly schedule on `main` | advisory on PRs; a failed weekly run opens or comments on the `area:ci` issue |
| a11y sweep | inside the Chromium e2e job of `pr.yml` | the PR author (required through `pr-gate`) |
| image build, `trivy image` | PR only when image inputs change; always on `main` push and release | the PR author on a PR; operator on `main` or release (blocks) |
| lock check (`uv lock --check`) | `uv sync --locked` in the python job of `pr.yml` | the PR author |
| e2e and visual on `push: wi/**` | removed (duplicate of the PR run) | none; wave verdict see section 5 |
| `drill-gate-skip.yml` classifier | removed with the PR drill | none |

### 5. Orchestrator wave verdict

The verdict is the `pr.yml` run on the branch: `gh workflow run pr.yml --ref <branch>`. This works only once `pr.yml` exists on the default branch; until then the verdict is the existing `ci.yml`/`e2e.yml` run on the work branch's draft PR. `push: wi/**` triggers go away; a reviewer reads the `pr.yml` run for the item sha.

## Consequences

- A deploy-breaking change merges on a green `pr-gate` and surfaces at release (accepted; ADR-0149 already accepted that releases bundle PRs).
- Workflow edits and the ruleset change need the operator (agents lack the workflow scope). Order: this ADR, the `release.yml` drill and `pr.yml`, then the ruleset switch.
- Later items implement this ADR: T-CS19 (#421), T-CS11 (#193), T-CS25 (#422), T-CS26 (#423), T-CS10 (#192), T-CS12 (#194), T-CS15 (#197), T-CS29 (#436), T-CS27 (#424).
