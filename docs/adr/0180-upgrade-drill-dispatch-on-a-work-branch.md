# ADR-0180: Upgrade Drill Dispatch on a Work Branch

- **Status**: Accepted (operator decision 2026-12-09)
- **Date**: 2026-12-09
- **Amends**: [ADR-0177](0177-ci-shape-release-drill-and-single-pr-gate.md) §1
- **Relates to**: [ADR-0099](0099-release-and-environment-policy.md), [ADR-0115](0115-drill-vm-is-exclusive-drill-lock.md), [ADR-0149](0149-drill-gate-is-an-upgrade-from-the-prod-version.md)
- **Tasks**: T-IE20 ([#551](https://github.com/mtkublin/rising-dough/issues/551))

## Context

ADR-0177 §1 limits the upgrade drill to `release.yml`; the operator wants it on a feature branch before merge. In-place rollback and the replacement path exclude each other in one run.

## Decision

1. `drill.yml` dispatch accepts `mode=upgrade`; without `image_ref` the `ci` and `build` jobs run and the run deploys its own image. Lock, group and teardown are unchanged.
2. Input `force_replace` (upgrade only) passes the server and tailnet-key addresses as `replace` to `apply-upgrade`; `detect` then reports `replaced=true` (rollback skipped).
3. The release drill stays mandatory; `workflow_call` is unchanged. `scripts/ci/drill_gate.py` accepts `--mode upgrade [--force-replace]`.

## Consequences

Full coverage is two dispatches, one at a time (they queue in the `drill` group). `mode=gate` stays retired.
