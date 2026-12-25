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
ROUTES: /ledger[entry, dialog open, peek closed, peek open by Tab+Enter/Space, peek tap, close, Esc, save], /ledger?view=upcoming[pay, planned with chips, same states, save] x 1440/1024/375 x light/dark
Round 9 on `5cce0a05`; `49b72ff5` changes only that contract test. Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780r9/shots/<theme>-<width>-<step>-<state>.png`.
FINDINGS:
  - RETURN UX /ledger[entry], /ledger?view=upcoming[pay, planned] @ 1024 and 375, light and dark: in the closed peek the `⌃` button and pause sit in the same grid cell (1 / 3 / 3; ⌃ 303..347 x 729..773, pause 303..350 x 729..773 at 375; 952..996 vs 952..999 at 1024). The `⌃` ring is drawn over the "pause" word, and the point at the ring's centre hits pause. A tap or click on `⌃` pauses the guide: in 12 of 12 runs the adopted card left the dialog and the guide paused. The rule `.rd-guide-card__top > :is(form, button)` (0,4,1) also matches the expand button and beats the expand rule (0,4,0). Fix: limit that rule to the pause (`:is(form, [data-guide-close])`, as guide.css:701 does). (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780r9/shots/light-375-planned-kbdfocus.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780r9/shots/dark-1024-pay-kbdclosed.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780r9/shots/light-375-entry-mouse.png, src/budget_planner/web/static/rd/css/components/dialog.css:558, :566)
  - RETURN UX copy /ledger[entry], /ledger?view=upcoming[pay, planned] @ 1024 and 375, light and dark: the button is named "Show all points" in the dialog peek, but none of these cards has a point list (hasPins false in 12 of 12). Opening it shows the step title, the step text and back and skip. The name also stays "Show all points" when the peek is open, while the page peek swaps it to "Show one point" (guide-spotlight.js:238). Recommend a name for what it does: "Show the step" when closed and "Hide the step" when open, set in guide.js:77 beside aria-expanded. The page peek keeps "Show all points" and "Show one point". (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui780r9/shots/dark-1024-pay-kbdopen.png, src/budget_planner/web/templates/fragments/guide/card.html:23, src/budget_planner/web/static/rd/js/guide.js:77)
  - Closed by `49b72ff5` (pushed during this review): the toggle on every card put "⌃" in the finish card's top row text and failed `tests/contract/test_guide_chapter5_6.py::test_finish_shows_the_summary_and_closes_the_run`. The test now reads the step span. The button stays hidden on that card.
  - Fixed (round 8 RETURN): the keyboard now reaches the peek. Tab from the dialog's first field reaches `⌃` right after Save (12 of 12; 12 to 14 Tabs). Enter opens it (`open`, aria-expanded true, title shown). Space closes it, Space opens it again, Enter closes it, and aria-expanded follows every change. Focus stays on the button. With the peek open, Tab goes pause, back, skip, then the dialog's tour, Close and first field. The focus ring shows in both themes.
  - Closed (orchestrator run rule in the #780 brief): the peek replaces the spec D4 in-dialog strip (Design deviations 1).
  - Earlier measures still hold on `5cce0a05`: at 1440 the card sits beside the dialog (24..404) and close, tour, tabs, field and Save all hit. Below 1200, close, tour, the three tabs and the first field hit at rest. At 375 planned with chips, Save scrolls into view at 654..702 against the peek top 710 and hits. Exactly one `[data-guide-card]` throughout. Close (1440), Esc (1024, 375), tour Esc and save (375 planned light, 1024 entry dark, 1440 pay dark) return it to `#guide-root` with no reload.
  - Signals: horizontalScroll false, 0 overflowing, 0 duplicate ids, 0 console errors and 0 request failures at 1440 (light and dark) and at 1024 and 375 light (page, dialog, peek open, after Esc). At 1024 and 375 dark the probe had 0 console errors; the dark re-measure stopped on a login rate limit (429).
SUGGESTIONS:
  - 1024: the closed peek spans the viewport (8..1016) while the dialog is 252..772.
  - The base Tab order reaches the dialog's tour and Close after Save and the card (not this change).
VERDICT: RETURN
