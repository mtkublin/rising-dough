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

## Findings

- F1 (major, 375x800, planned step with the "recent" category chip row showing; dark, probably also light): the peek covers
  the Save button at its furthest scroll. Save sits at 686..734 px, the peek at 710..792, and scrolling Save to the end does
  not move it, so the bottom half of Save is under the peek (hit test false, click centre lands on the peek). The reserved
  padding does not turn into scroll room in this state. Without the chip row (375 pay, 642..690) Save clears it, so the
  defect depends on content height. Screenshot: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a780b/dark-375-planned-scrolled.png`.
- F2 (gap, not a defect found): the 375 save path did not complete in either re-measure (the category option was not found in
  the combobox by my script), so "save returns the card to #guide-root" is measured at 1024 and 1440 only. At 375 close and
  Esc are measured.
- F3 (note): the full sweep's Save hit test was blank (my selector missed the "[ save ]" label); Save results come from
  the four re-measure sweeps (light 375 pay and light 1024 entry: hit true, dark 1440 entry true, dark 375 planned false).
