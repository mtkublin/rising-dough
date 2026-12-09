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
LAYERS design-system=on: base-ui=on handoff=none (operator-agreed canvas boards Main, UpcomingNext, UpcomingAll, UpcomingPieces, UpcomingEmpty, UpcomingPhone and docs/design/specs/upcoming-and-rules.md used as the handoff reference)
CHECK-UI: PASS (colours, lengths, tokens; HINTs for new rd-up-* components and upcoming-* templates are covered by the agreed canvas/spec)
ROUTES: /ledger?view=upcoming (this period, &step=1, &all=1, &all=1&type=planned, empty period, picker open, row menu open) x 1440/1024/375 x light/dark
Round 1 at 7eaed6da: RETURN (picker from/to inputs 99 px wide with the year cut off; "apply range" clipped at the popover edge at 1440/1024). Round 2 re-render at 25b3c8d9 (42 captures, fresh scratch DB): horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/shots2/<light|dark>-<1440|1024|375>-<state>.png, menu and picker /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/rev/b/m-<theme>-<1440|1024>-<menu|picker>.png.
Verified fixed: from/to stacked, inputs 240 px, full date readable, apply range fully inside the popover (1440/1024/375, both themes); skipped row shows "- skipped . undo" inline underlined, row height normal; 375 picker inset from the edge; 1024 picker no longer covers the topbar. row-menu.js change only alters the .rd-up-range-pick branch: row menus measured identical before and after (200 px box at x 1136/776, 4 px under the button, 1440 and 1024, both themes). Other states unchanged and clean.
FINDINGS:
  - none open (round-1 RETURNs closed by 0697b7c3)
SUGGESTIONS:
  - At 1024 the picker now overlaps the hero's note line; acceptable for a popover.
  - Formula derivation card and filter bar are later items (T-LU18, T-LU16).
VERDICT: PASS
