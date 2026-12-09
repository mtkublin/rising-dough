# Frontend audit: Today and Ledger skip/promote polish (T-MT25, issue #433)

Date 2026-12-09. Branch wi/maint/trunk-2026-12-09/T-MT25 at 550e59a4. Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a freshly migrated and seeded scratch DB, one fresh copy per viewport x theme, never data/budget.sqlite). Seed: rules Cloud storage (09 DEC), Phone plan (09 DEC, with an override on that day), Salary (10 DEC), Flat (20 DEC), Insurance (28 DEC). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/mt25/shots/<light|dark>-<1440|1024|375>-<today|today-menu|ledger|success-flash-scrolled|stale-skip-B|promote-dialog-fresh|stale-promote-today-B|stale-promote-ledger-B|ledger-skip-toast>.png`.

## Routes (each x 1440 / 1024 / 375, light and dark = 6 sweeps)

/today (upcoming rows, row menu, skip confirm, success flash on a scrolled page, stale skip in two tabs, stale promote dialog in two tabs), /ledger?view=upcoming (rows, stale promote dialog in two tabs, skip toast).

## Diagnostics (all 6 sweeps, every step: page load, menu open, after each swap)

horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. The only console lines are the designed 409 resource lines after a stale skip and a stale promote (1 per step, expected, excluded by the brief).

## Behaviour (same result in all 6 sweeps)

- Skip confirm (hx-confirm, read from the browser dialog): "Skip 09 DEC?" and, for the row with an override, "Skip 09 DEC? Its override is removed."; the other rows carry "Skip 10 DEC?", "Skip 20 DEC?", "Skip 28 DEC?". No ISO date in any confirm.
- Success flash: page scrolled to 1500 px, skip clicked; flash "Next occurrence skipped" ends at top 0..54 px of the viewport (scrollY went 1500 -> 76): in view.
- Stale skip, two tabs: second tab shows a visible error flash "▲ 09 DEC is already handled; next occurrence is 09 JAN"; the handled row is gone without reload (row count 1 -> 0).
- Stale promote from /today (Salary) and from /ledger?view=upcoming (Flat): the dialog stays open and reloads for the next occurrence, date field 10/01/2027 (Salary) resp. next 20 JAN (Flat), visible line "▲ 10 DEC is already handled; next occurrence is 10 JAN" resp. "▲ 20 DEC ... 20 JAN", promote button enabled (not disabled).
- Ledger skip toast copy unchanged: "Skipped December 28" with undo.

## Step 3b

- Swap targets: #modal-root and #flash-region each match exactly 1 element; duplicateIds=0 after every swap.
- Templates (rows/upcoming-row.html, entries/promote.html, flash/*): rg for float, /100, *100, set blocks, isoformat: no hits; the diff changes no template, dates come from the view model (vm.day_month_upper).
- Rendered = service: confirm and flash dates equal the rule dates seeded and the rule's next_due after the skip (09 JAN, 10 JAN, 20 JAN); row dates 09/10/20/28 DEC equal the seeded start dates.
- Failing saves are visible: stale skip (409) shows the error flash; stale promote shows the error line in the reloaded dialog; neither is left looking saved.

## Screenshots viewed

light 1440 stale-skip-B (error flash at top, handled row gone), dark 1024 success-flash-scrolled (flash at top of the viewport after the scroll), dark 375 stale-promote-today-B (sheet with error line, date 10/01/2027, active promote button). Readable in both themes.

## Findings

None.
