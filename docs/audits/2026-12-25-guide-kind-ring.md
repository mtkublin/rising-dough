# Frontend visual audit: guide kind-tab ring (#765)

Change: `DIALOG_RING` in `src/budget_planner/web/guide_copy.py` now rings the kind tab in the new-entry dialog:
salary step -> `kind-repeats`, entry step -> `kind-happened`, planned step -> `kind-planned` (unchanged).
Code-only change: no template or CSS edit; the ring is drawn by existing `guide.js` (`data-guide-dialog-ring`).
Branch `wi/feat/guide-rework/765`, audited at fb73d809. Run through the `frontend-visual-audit` skill
(scripts/audit_frontend.py DIAGNOSTIC_JS, Playwright Chromium) under the heavy lock, scratch DB, port 8031.

## Setup

Scratch DB (never `data/budget.sqlite`), a seeded login user, the guide started with scope all and advanced with
`POST /guide/skip` to the step under test (card `data-guide-step` equals the step in every row). Route
`/ledger?view=upcoming`, header `[ new entry ]` (tab bar + on 375) clicked, dialog open, then the diagnostics.

## Routes x viewports x steps

Route `/ledger?view=upcoming` with the new-entry dialog open. All 9 rows: horizontalScroll=false,
overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0.

| Viewport | Step | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures | ringed tab |
|---|---|---|---|---|---|---|---|
| 1440 | salary | false | 0 | 0 | 0 | 0 | kind-repeats |
| 1440 | entry | false | 0 | 0 | 0 | 0 | kind-happened |
| 1440 | planned | false | 0 | 0 | 0 | 0 | kind-planned |
| 1024 | salary | false | 0 | 0 | 0 | 0 | kind-repeats |
| 1024 | entry | false | 0 | 0 | 0 | 0 | kind-happened |
| 1024 | planned | false | 0 | 0 | 0 | 0 | kind-planned |
| 375 | salary | false | 0 | 0 | 0 | 0 | kind-repeats |
| 375 | entry | false | 0 | 0 | 0 | 0 | kind-happened |
| 375 | planned | false | 0 | 0 | 0 | 0 | kind-planned |

## AC3 evidence (DOM, 1440): PASS

`dialog[open] [data-guide-target^="kind-"]` and whether it has class `rd-guide-ring` (the same single ringed tab held at 1024 and 375):

- salary step: kind-repeats `rd-guide-ring` = true; kind-happened = false; kind-planned = false.
- entry step: kind-happened `rd-guide-ring` = true; kind-planned = false; kind-repeats = false.
- planned step (regression): kind-planned `rd-guide-ring` = true; others false.

## Step 3b

No template or CSS file changed (diff: guide_copy.py + 2 tests), so no arithmetic or `float` was added to a template
and no number is rendered by this change. No HTMX swap target or save form changed; the dialog's own tab swap
(`#modal-root`) was exercised by the open dialog with duplicateIds=0 and no console error. Result: ok.

## Screenshots (viewed: 1440 salary, 375 entry)

`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots/{desktop,tablet,mobile}__{salary,entry,planned}.png`.
Checked: the dialog opens over Today-style ledger, the guide card shows the step, the ringed tab matches the table.

## Findings

None blocking. Observation (not a regression of this change, tab-row ring is drawn by existing CSS): the ring on the
outer tabs (`happened`, `repeats`) is partly clipped by the tab row (`overflow-x`), visible at 375 on `happened`
and at 1440 on `repeats`; the ring still reads. Triage as polish if wanted.
