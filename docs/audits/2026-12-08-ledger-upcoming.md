# Frontend audit: Ledger › Upcoming (T-LU15, issue #491)

Date 2026-12-08. Branch wi/ledger-upcoming-ui/T-LU15 (sweep taken at 5f494804). Skill: frontend-visual-audit, run under the heavy lock
(Playwright Chromium against uvicorn on a freshly migrated scratch DB, never data/budget.sqlite). Seed: planned items (overdue, due today,
promoted, future), recurring rules incl. a formula rule (income tax 20% of salary), an override (flat, Dec and Jan), a skipped occurrence
(streaming) and a rule due today (cloud storage). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu15/shots/<light|dark>-<1440|1024|375>-<state>.png`.

## Routes and states (each x 1440 / 1024 / 375, light and dark = 42 captures)

| State | URL |
|---|---|
| this period | /ledger?view=upcoming |
| next period | /ledger?view=upcoming&step=1 |
| cleared | /ledger?view=upcoming&all=1 and &all=1&type=planned |
| empty period | /ledger?view=upcoming&from=2027-06-03&to=2027-06-04&type=planned |
| picker open | this period, range label clicked (pay-period cells, custom from/to) |
| row menu open | this period, third row menu button (bottom sheet at 375) |

## Diagnostics (all 42 captures identical)

horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0 for every route x viewport x theme row.
(The only console entries in the Step 3b session are the deliberately forced 422/500 responses.)

## Step 3b

- Swap targets: the only hx-target on the page is #modal-root, exactly 1 match.
- Templates (fragments/ledger/upcoming-*.html, pages/ledger/index.html): grep for float, /100, *100, set blocks, currency/period literals and arithmetic in {{ }}: no hits.
- Rendered = service: hero +6,169.45 = in +9,120.45 (salary 8,000.00 + refund 1,120.45) minus out 2,951.00 (412+29+180+50+680+1,600; the skipped 49.00 excluded);
  day nets 8 dec +1,091.45, 10 dec +7,820.00, 12 dec -99.00 (skipped excluded), 20 dec -680.00 (override), 28 dec -1,600.00 (formula 20% of 8,000) all consistent with the row amounts. The integration suite compares the same values to build_upcoming.
- Failing saves: to < from and a bad date (UI form and direct URL) answer 422 with a visible "Can't save that ... to must not be before from" page; a forced 500 on promote shows the visible flash "Something went wrong on our side. Try again." and the list is not left looking saved.
- Mobile: row menu opens as a bottom sheet (screenshot dark-375-menu).

## Findings (none blocking, diagnostics are zero)

1. Layout, 375 (light-375-picker.png, dark-375-this.png): the range bar is tight, the left arrow touches the "dec" label; in the picker the native date inputs are truncated ("01/12/20") and "apply range" abuts the right edge. Visual polish only.
   Fixed in commit "fix(T-LU15): phone range bar and picker spacing": wider gaps in the range bar, export on its own row, from/to stacked full width, actions row wraps.
2. Declared deviations confirmed: pay-period cells without year stepper, promote hidden on phone with state in the sub line, skipped-row "undo" present (disabled until T-LU17 per brief), no filter bar yet (T-LU16).

Verdict: CLEAN on the blocking signals; finding 1 is a polish note for the implementer.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (operator-agreed canvas boards Main, UpcomingNext, UpcomingAll, UpcomingPieces, UpcomingEmpty, UpcomingPhone and docs/design/specs/upcoming-and-rules.md used as the handoff reference; re-rendered at 7eaed6da)
CHECK-UI: PASS (colours, lengths, tokens; HINTs new-component .rd-up-* and new-template upcoming-* are covered by the agreed canvas/spec)
ROUTES: /ledger?view=upcoming (this period, &step=1, &all=1, &all=1&type=planned, empty period, picker open, row menu open) x 1440/1024/375 x light/dark
Re-render diagnostics at 7eaed6da (42 captures, fresh scratch DB): horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/shots/<light|dark>-<1440|1024|375>-<state>.png, menu and picker re-captures /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/m-<theme>-<1440|1024>-<menu|picker>.png, canvas references /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/canvas/*.png.
Checked: 375 range bar (arrows, label, export row) and 375 picker (from/to stacked full width, values readable) from 59757a08 are fixed. Row menu opens under its button, right aligned (box 200 px, 4 px below the button). Phone state sits in the sub line, bottom sheet at 375. Both themes legible, today group in the now colour, promoted muted, skipped struck. Declared deviations (pay-period cells, promote hidden on phone, undo disabled, no filter bar, three-item menu, rd-up- prefix) judged on kept intent: accepted. Formula derivation card and filters are later items (T-LU18, T-LU16), not findings. Tab order: tabs, prev, label, next, export, table, promote, row menu: sound.
FINDINGS:
  - RETURN design-system/base-ui + UX, period picker open @ 1440 and 1024, light and dark: the custom from/to date inputs are 99 px wide, so the year is cut off ("01/12/202" with the calendar icon over the last digit); the value the user types into is unreadable. Canvas shows full "07/10/2026". At 375 (stacked) it is fine. Fix: stack from and to at every width or give the popover room (src/budget_planner/web/static/rd/css/pages/ledger.css:558-564 two-column grid) (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/m-light-1440-picker.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/m-dark-1024-picker.png)
  - RETURN layout, period picker open @ 1440 and 1024, light and dark: the "apply range" button runs into the right edge of the popover and its right border is clipped (src/budget_planner/web/static/rd/css/pages/ledger.css:566-570 .rd-up-range-form__actions, no inline padding on tablet/desktop; only the <48rem block adds padding-inline-end at :660) (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/m-dark-1024-picker.png)
SUGGESTIONS:
  - Skipped row, 1440/1024: the disabled "undo" renders as a tall pill that wraps "– skipped ·" onto its own line and grows the row (canvas: an inline underlined link). Style .rd-up-undo as the link until T-LU17 enables it (src/budget_planner/web/templates/fragments/ledger/upcoming-row.html:36, ledger.css .rd-up-status) (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/shots/light-1440-this.png)
  - Picker at 375 sits flush to the left and top viewport edges (base period-pick positioning); a small inset would match the sheets elsewhere (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/shots/light-375-picker.png)
  - Picker at 1024 flips to the top of the viewport and covers the topbar; acceptable (base behaviour) but worth a look when the filter bar lands (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/m-dark-1024-picker.png)
VERDICT: RETURN
