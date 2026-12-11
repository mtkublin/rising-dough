# Goal menus, allocation edit, goal delete and bring back

- Date: 2026-12-11 · Status: accepted
- Canvas: https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg version `1797010353-58b0` (artboards: `goal-history-menu`, `goal-allocation-edit`, `goal-allocation-edit-error`, `goal-allocation-deleted`, `plan-goals-menu`, `goal-delete`, `plan-goals-archived-menu`, `goal-release-error`; each `.light`, `.p390`, `.p390.light`)

## Problem
The goals canvas draws a ⋮ row menu on every allocation-history row and every goal row, but no board shows the menu contents. G1.3 makes allocation events editable and deletable, the goal routes (T-GS05) include delete, the copy deck promises "you can bring it back" for archived goals, and T-GS27 needs a no-JS reorder fallback; none of these had a design. A release above what an account holds for the goal (G1.4) had no error state. Each gap would have reached the `ui-reviewer` as new design (ADR-0175 §2).

## Proposal
Reuse the app's patterns (direction A, operator 2026-12-11):

- History row ⋮ (`goal-history-menu`): `edit`, `delete`; phone bottom sheet with the event as title and date · account as sub.
- Edit allocation (`goal-allocation-edit`): the allocate or release dialog, prefilled; the event kind is fixed; account, amount and date editable; free counts the row's own amount back in (`1,800.00 free with this row`); error state `goal-allocation-edit-error`.
- Delete allocation (`goal-allocation-deleted`): no confirm; the row goes, figures recompute, undo toast (ADR-0143 toast contract).
- Goal row ⋮ (`plan-goals-menu`): `edit · allocate · release | move up · move down | archive · delete`; move up disabled on the first row, move down on the last; net-worth goals have no allocate or release.
- Delete goal (`goal-delete`): confirm dialog (danger), names the money released per account and the loaf leaving the shelf, links to archive instead.
- Archived row ⋮ (`plan-goals-archived-menu`): `bring back`, `delete`.
- Release error (`goal-release-error`): `Only X is held for <goal> in <account>.` with a quick fix.

## Scope impact
Requirements §12.1 gains two rules (docs impact `requirements`, task T-GS29 #311):

- G1.8: deleting a goal soft-deletes the goal and its live allocations in one transaction (audited), so its money is free again; a reached goal's loaf leaves the shelf (G1.13). Archive stays the way to keep the record.
- G1.8: bring back (unarchive) restores an archived goal at the end of the live order with no allocation; `first_reached_at` is kept.

No ADR, no §3.8 item. Plan issues: T-GS28 #310, T-GS27 #309, T-GS06c #280, T-GS06f #283, T-GS06g #284, T-GS33 #315, T-GS31 #313, T-GS04/T-GS04b (#168, #274) for the service rules.

## Operator decision
Accepted 2026-12-11 in the `/designer` session ("approved"); issue #312 (T-GS30).
