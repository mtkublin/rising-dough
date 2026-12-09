# ADR-NNNN: Upgrade Drill Dispatch on a Work Branch

- **Status**: Accepted (operator decision 2026-12-09)
- **Date**: 2026-12-09
- **Amends**: [ADR-0177](0177-ci-shape-release-drill-and-single-pr-gate.md) §1 (where the upgrade drill may run)
- **Relates to**: [ADR-0099](0099-release-and-environment-policy.md), [ADR-0115](0115-drill-lock-and-gate-hardening.md), [ADR-0149](0149-upgrade-drill-baseline-seed-detect-rollback.md)
- **Tasks**: T-IE20 ([issue #551](https://github.com/mtkublin/rising-dough/issues/551), plan `invite-email`)

## Context

ADR-0177 §1 runs the ADR-0149 upgrade drill only inside `release.yml`; `drill.yml` dispatch offers `mode=explore` only. For the invite-email run the operator wants the full drill (baseline, seed, detect, upgrade including the VM-replacement path, rollback, teardown) proven on the feature branch before the PR merges. A release like invite email changes compose and metadata and replaces nothing, and in one run in-place rollback and the replacement path exclude each other, so one natural run cannot cover both.

## Decision

1. `drill.yml` `workflow_dispatch` accepts `mode=upgrade`. With no `image_ref` the existing `ci` and `build` jobs run and the upgrade phases deploy this run's own image (`sha-<short>@sha256:<digest>`), as explore does. The dispatch is the operator go (ADR-0099); the `drill-lock` and the `drill` concurrency group apply unchanged, and teardown always runs.
2. A dispatch input `force_replace` (boolean, default false, upgrade only) passes `module.compute.scaleway_instance_server.app tailscale_tailnet_key.vm` as the `replace` input of the `apply-upgrade` call to `terraform.yml`, so the drain, restore and tailnet-cleanup path runs. `detect` reports `replaced=true` in that case, so the expected-versus-observed check passes and the in-place rollback is skipped.
3. The release drill stays mandatory in `release.yml`; the `workflow_call` interface is unchanged. `scripts/ci/drill_gate.py` can print or dispatch `--mode upgrade [--force-replace]` with the same safety checks.

## Consequences

- Full coverage of a branch is two dispatches, one at a time: natural (in place plus rollback) and `force_replace=true`. Both queue in the `drill` group, so check `gh run list --workflow drill.yml` before the second.
- A dispatched upgrade drill is a cloud run of about an hour; it is operator-initiated, never automatic, and posts no commit status.
- `mode=gate` stays retired.
