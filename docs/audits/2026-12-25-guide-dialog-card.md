# Frontend visual audit: the adopted step card never covers the dialog's controls (#780)

Change: `guide.js`, `components/dialog.css` and `app.bundle.css` (spec `docs/design/specs/guide-rework.md` D4). While a
`<dialog>` is open its step card moves into it as a manual popover. From 1200 px it sits beside the dialog. Below 1200 px it
is a one-row peek docked to the viewport bottom (`data-guide-peek="closed"`): the step line over the dialog's instruction
line (`[data-guide-dialog-line]`, clamped to two lines), the pause link beside them. The dialog pads its end by the peek
height (`--guide-card-reserve`, 130 px measured) so Save can scroll clear. A tap on the peek opens it, and an opened peek may
cover the dialog. No template changed.

## Run

Visual-auditor round 5 on `8e8602de`, Chromium. Scratch DB: a migrated copy of `data/demo.sqlite` with a fresh account
(user 99: one account, categories travel and Salary, no entries, a new guide run). Steps entry (4), pay (6) and planned (9),
routes `/ledger` (entry) and `/ledger?view=upcoming` (pay, planned), new-entry dialog opened from the header link. Light and
dark at 1440x900, 1024x800, 375x800: 18 sweeps, all completed (`results_full.json`). Four more sweeps re-measured Save and
the save path (`results_save.json`, see F1 and the gaps). Screenshots viewed: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a780b/{light,dark}-{1440,1024,375}-{pay,entry,planned}-{open,scrolled,peekopen,tour}.png`.

## Diagnostics (dialog open and after close/save; identical in light and dark, every step)

| Route | Viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /ledger?view=upcoming, new entry open (pay, planned) | 1440 | false | 0 | 0 | 0 | 0 |
| /ledger, new entry open (entry) | 1440 | false | 0 | 0 | 0 | 0 |
| /ledger?view=upcoming, new entry open (pay, planned) | 1024 | false | 0 | 0 | 0 | 0 |
| /ledger, new entry open (entry) | 1024 | false | 0 | 0 | 0 | 0 |
| /ledger?view=upcoming, new entry open (pay, planned) | 375 | false | 0 | 0 | 0 | 0 |
| /ledger, new entry open (entry) | 375 | false | 0 | 0 | 0 | 0 |

## Rule measures (all 18 sweeps unless noted)

- From 1200 px (1440): card beside the dialog (popover, no peek attribute), box 24..404 wide, dialog 460..980; close, tour link,
  all three kind tabs, first field hit-test true. Save visible, hit true (entry, 1440 dark).
- Below 1200 px (1024, 375): `data-guide-peek=closed`, one row of 82 px, bottom gap 8 px (limit 16) in every sweep. Close,
  tour link, kind tabs, first field hit-test true with the peek closed. The dialog's bottom padding is 130 px.
- Peek text is "step line | instruction line" and nothing else: for example "6 OF 15 · WHAT'S COMING | pause | Pick an income
  category, the amount, the start date and the cadence ...", the instruction equal to `[data-guide-dialog-line]` (18 of 18).
- Peek open then close: a tap opens it (`open`, covers the dialog, as allowed), a second tap restores `closed`, same box, field
  values unchanged, dialog still open (12 of 12 sweeps below 1200).
- Exactly one `[data-guide-card]` in the document before, during and after open, tour, close and save (18 of 18).
- Close button and Esc: dialog closed, the card is back in `#guide-root`, one card, no reload (marker survived, one
  main-frame navigation per sweep). Save (1024 entry light, 1440 entry dark, both saved): same, peek attribute restored.
- Tour link: exactly one `a[data-guide-overlay-tour]` inside the dialog (18 of 18; the document has a second, outside the
  dialog). The tour click puts one tour card on screen; its close brings the adopted step card back inside the dialog,
  same peek state.

## Step 3b

No template touched in this round (the diff is `guide.js`, `dialog.css`, `app.bundle.css`, one e2e test): no arithmetic or
`float` added; rendered numbers unchanged. Swap targets: one `[data-guide-card]` before and after every swap, no duplicate
ids after open, tour, close and save. Forced 404, 409 and 500 saves not run (no form was added or changed). The dialog's
failing-save text was not examined.

## Findings (re-measured on `6870940e`)

Re-run by the UI reviewer on `6870940e` (rounds 6 to 8 fixes): fresh users on entry, pay and planned (planned with the
recent chips SALARY and TRAVEL), 1440x900, 1024x800, 375x800, light and dark, 18 sweeps plus 3 saves and 2 tour-close
runs. Diagnostics stay at zero in every row above (no horizontal scroll, 0 overflowing, 0 duplicate ids, 0 console
errors, 0 request failures, no navigation). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780/shots/<theme>-<width>-<step>-<state>.png`.

- F1 (fixed): 375 planned with chips, Save at furthest scroll 598..646 against the peek top 710 (light and dark, hit
  true); `scrollIntoView` stops at 654..702, 8 px clear (`dark-375-planned-scrolled.png`).
- F2 (fixed): a save at 375 (light, planned) returns the one card to `#guide-root`, no reload; so do 1024 dark (entry)
  and 1440 dark (pay).
- F3 (closed): the Save hit test now reads the "[ save ]" label; every sweep has it.
- Tour card close at 375 and 1024 (dark, pay): the adopted card comes back inside the dialog, `closed`, one card.

## Design deviations

1. Spec D4 below 1200 px draws the instruction as a strip at the top of the dialog body; this is a one-row peek docked
   to the viewport bottom (step line plus the dialog's instruction line, pause beside them). Intent kept: the
   instruction stays visible while the dialog is open and never covers its controls at rest. Run rule from the
   orchestrator (#780 brief).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS
ROUTES: /ledger[entry, dialog open, peek open, tour, close, save], /ledger?view=upcoming[pay, planned with chips, dialog open, peek open, tour, close, save] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN UX + base-ui /ledger?view=upcoming[pay, planned] and /ledger[entry] @ 1024 and 375, light and dark: the adopted peek opens and closes only on a pointer click on the aside. It has no toggle button, no tabindex and no aria-expanded; the only focusable inside the closed peek is pause, and Shift+Tab from pause goes to Save. Keyboard and screen-reader users cannot open it, so the step title, the full step text and back and skip are out of their reach while the dialog is open. The page peek (D2) uses the `⌃` expand button with aria-expanded for this, and dialog.css hides it here. (`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780/shots/dark-1024-pay-open.png`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780/shots/light-375-planned-peekopen.png`, src/budget_planner/web/static/rd/js/guide.js:69-74, src/budget_planner/web/static/rd/css/components/dialog.css:562)
  - Closed (orchestrator run rule in the #780 brief): the peek replaces the spec D4 in-dialog strip. The intent is kept (the instruction stays visible, controls stay clear at rest). Listed under Design deviations.
  - Every run-rule measure passes on 6870940e: card beside the dialog at 1440 (24..404 vs 460..980); 82 px peek docked 8 px from the bottom below 1200; close, tour, three kind tabs and the first field hit at rest; dialog padding 130 px, Save scroll margin 98 px, Save clear at 375 planned with chips; one [data-guide-card] throughout; close, Esc and save return it to #guide-root.
SUGGESTIONS:
  - 1024: the closed peek spans the viewport (8..1016) while the dialog is 252..772, and the open peek jumps to the right corner (620..1000). Sizing the peek to the dialog's column would tie it to the dialog the spec strip belonged to.
  - The closed peek gives no visual sign that it opens (no chevron). The fix for the RETURN finding covers this if it reuses the `⌃` button.
  - guide.js:167 has a mis-indented `requestAnimationFrame(() =>` line left by the comment removal.
  - Tab order in the dialog reaches the header's tour and Close after Save and the card's pause (base order, not this change).
VERDICT: RETURN
