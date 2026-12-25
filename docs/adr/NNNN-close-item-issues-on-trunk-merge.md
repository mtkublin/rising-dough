# ADR-NNNN: Close Item Issues When They Merge Into Their Trunk Branch

- **Status**: Proposed (draft; numbered at merge with `just adr-number`)
- **Date**: 2026-12-25
- **Amends**: [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md) (issue lifecycle, §5 gate `in-review -> closed`), [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) and [ADR-0178](0178-orchestrator-run-lifecycle.md) (orchestrator issue moves and `merge-item`)
- **Tasks**: #807 (plan `guide-rework`)

## Context

An item issue closes today only when the work PR carrying its `Closes #n` merges into `main`. In a feature run that PR stays open for days, so every finished item shows as open: in the 3.10.0 run 29 of 44 issues were already merged into `feat/guide-rework` and still open. The operator decided on 2026-12-25 that an item closes when it merges into its trunk branch.

## Decision

1. **Trunk.** The trunk of an item is the branch it merges into: the run's work branch, or `main` for single-item work.
2. **Closing rule.** An item issue closes as soon as its item branch is merged into its trunk, provided every acceptance criterion is ticked and the item's checks passed (`just check-item` rc=0; for tier 1 the reviewer `MERGE`; for UI items the G33 `VERDICT: PASS`). The lifecycle gate `in-review -> closed` accepts, as evidence, either a merged pull request carrying `Closes #n` or a merge commit on the trunk whose subject is `merge(#n): ...` (what `just merge-item` writes). It refuses while any criterion is unticked.
3. **`just merge-item <n>`** calls `just issue-move <n> closed` with the merge sha and branch as evidence after a successful merge. A refusal prints the reason and exits non-zero; the merge stays in place, and the orchestrator ticks the criteria and re-runs `just issue-move <n> closed --evidence <sha>`. Legacy T-ids are not closed.
4. **Backfill.** `just issue-close-merged <branch> [--dry-run]` lists every `merge(#n)` commit on a branch whose issue is still open and closes each one the gate accepts (with its merge sha as evidence); the rest are printed and skipped.
5. **The work PR keeps `Closes #n` lines**, so an item still open when the PR merges closes on `main` as before.
6. **Unchanged.** Parent Features (native type Feature) and issues labelled `operator` keep their own close rules: a trunk merge never closes them (the gate refuses), and the operator closes operator issues. The `Closes #n` and merged-PR path stays valid for every issue.

## Consequences

- The board shows the real state of a running feature; the work PR's closing lines become a safety net.
- An item closed on a work branch later abandoned is reopened by hand. Closed means merged into the trunk, not released.
