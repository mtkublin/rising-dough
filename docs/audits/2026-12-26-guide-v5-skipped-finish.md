# Frontend visual audit: guide v5 skipped-step card, finish rows and entry phone line (#805)

Change: `guide_view.py`, `guide_view_finish.py`, `guide_card.py`, `guide_copy_steps.py`, `guide_page.py` and
`fragments/guide/card.html` (one `u-hide-from-md` line, no CSS edit). Branch `wi/feat/guide-rework/805`. The
`frontend-visual-audit` sweep and the UI review are run by the orchestrator's visual-auditor after this commit; the
rows below list what it covers and stay open until it records the measurements.

## Routes and states

| State | Route | Setup | Expected card |
|---|---|---|---|
| Skipped step | `/ledger` | guide on `entry`, step stored skipped | title `You skipped this step.`, body `Do it now, or go on.`, buttons `do it now` (primary), `back`, `skip` |
| After `do it now` | `/ledger` | `POST /guide/task` step `entry`, task `redo` | the step's own card, no skipped card again |
| Entry phone line | `/ledger` | guide on `entry`, not skipped | line `On a phone, new entry is the + at the bottom.` under the body, hidden from 48rem |
| Finish rows | `/today` | `POST /guide/finish`, two accounts, nothing else | six rows: account and 1 more, categories, ledger parts, planned item, budget, goal |
| Finish passkey hint | `/today` | same, user without a passkey | hint line under the rows; absent with a passkey |

## Viewports

1440, 1024 and 375 in light and dark. The phone line shows at 375 only (below 48rem); at 1024 and 1440 it is
display none. Blocking signals to read per row: horizontalScroll, overflowingElements, duplicateIds, consoleErrors,
requestFailures.

## Behaviour contract

Contract tests (`tests/contract/test_guide_v5_cards.py`) assert the exact strings and button labels, the stored
`redo` task, and that a second user's skipped step does not change the first user's card. No arithmetic in the
template; the finish amounts come from `money.format_figure`.

## Findings

Pending the visual-auditor run.
