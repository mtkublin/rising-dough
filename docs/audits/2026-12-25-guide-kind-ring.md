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

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[new-entry dialog open, guide step salary], /ledger?view=upcoming[new-entry dialog open, guide step entry], each then [Esc cancel] x 1440/1024/375 x light/dark
Reviewed at ce65c857 on a migrated scratch copy of data/demo.sqlite, port 8033, Playwright Chromium, color_scheme light and dark.
All 12 captures: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0.
Exactly one kind tab carries rd-guide-ring in every capture: salary -> kind-repeats, entry -> kind-happened
(the dialog opens on planned from Upcoming, so the ring points at the tab to press). Ring colour is the --ring token
(orange in light, lime in dark), legible in both themes. Tab order from the open dialog: happened, planned, repeats,
category search; Esc closes the dialog and the card says "No salary yet. The dialog's closed, nothing was saved."
Copy agrees with the ring: the salary dialog copy says "Add your salary as a repeating income", the entry body says
"this time the happened kind". No new component, token, template or CSS; the ring is the existing guide ring, so no
/designer gate applies. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/uir765/shots/{1440,1024,375}_{light,dark}_{salary,entry}.png and *_tabs.png (all viewed).
FINDINGS:
  - none. The ring clipping noted by the visual audit was judged non-blocking for this item (see the first suggestion).
SUGGESTIONS:
  - Tab-row ring clipping (base CSS, not this change): .rd-tabs has overflow-x: auto
    (src/budget_planner/web/static/rd/css/components/segmented.css:57), which also makes overflow-y auto, so the
    2 px outline at --ring-offset (components/guide.css:153-156) is cut 6 px on the top and bottom of every tab and on the
    outer side of the first and last tab. On kind-happened and kind-repeats only the inner arc of the ring shows, all
    widths and themes (1440_light_salary_tabs.png, 1024_light_entry_tabs.png, 375_dark_salary_tabs.png). The base already
    clips the planned ring top and bottom the same way, the arc sits only on the target tab and nothing else in the
    dialog carries the ring colour, so the target stays unambiguous: not blocking. #783 does not cover it (it is about
    pin rings and badges overlapping neighbours), so it needs its own follow-up issue: inside .rd-tabs draw the ring
    inset (negative outline-offset) or give the dialog tab row block and inline padding, the way guide.css:558-575
    already moves pin badges inside .rd-tabs.
  - Demo data already satisfies the salary and entry steps, so the card showed the done copy while the dialog was open;
    the in-dialog step copy (StepCopy.dialog) was not visible on demo data. Worth one e2e on a fresh user if not covered.
VERDICT: PASS
