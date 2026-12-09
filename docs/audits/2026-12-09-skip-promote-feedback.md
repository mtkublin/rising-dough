# Frontend audit: skip toast date and stale-promote feedback (T-MT41, issue #537)

Date 2026-12-09. Branch wi/maint/trunk-2026-12-09/T-MT41 at 8b68094f. Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a freshly migrated scratch DB per viewport x theme, never data/budget.sqlite). No CSS change. Seed: monthly rules ruleA 12 DEC, ruleB 13 DEC, ruleC 11 DEC (stale promote), ruleD1/D2 14/15 DEC (scroll), ruleE 16 DEC. Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/mt41/shots/<light|dark>-<1440|1024|375>-<today|today-skipped|ledger|ledger-skipped|promote-open|promote-stale|err-flash-smooth|saved-flash-smooth|inview-error>.png`.

## Routes (each x 1440 / 1024 / 375, light and dark = 6 sweeps)

/today (skip confirm, skip, error and saved flash on a scrolled page, error flash in view), /ledger?view=upcoming&all=1 (skip toast, promote dialog made stale by advancing the rule in the DB). At 375 the row promote button is hidden by CSS (existing), so promote is opened from the row menu.

## Diagnostics (all 6 sweeps, 11 checkpoints each: loads, after every swap)

horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. Console resource lines (4 per sweep) are only the forced 500s and the designed stale 422.

## Behaviour (same in all 6 sweeps)

- Ledger "skip this month": toast "Skipped 13 DEC" with undo (date matches ruleB's seeded day).
- /today skip: confirm "Skip 12 DEC?"; the flash is "Next occurrence skipped" (skip-next route, copy unchanged, no date, no undo). The brief expected "Skipped DD MON" here; only the ledger route emits that toast.
- Stale promote (rule advanced to 10 JAN): dialog stays open re-rendered, error "11 DEC is already handled; next occurrence is 10 JAN", date field value 2027-01-10, focus on #field-operation_date, aria-invalid=true, aria-describedby="field-promotion", submit enabled.
- Scroll (page scrolled down, forced 500 for the error flash, real skip for the saved flash): both flashes end at viewport top 0..54 px, scrollY -> 76. Default motion: 18-23 distinct scrollY values (smooth). prefers-reduced-motion: 2 values (instant jump). Flash already in view (1440, 1024): scrollY unchanged; at 375 the page was scrolled and moved to the flash.

## Step 3b

- Swap targets: #modal-root and #flash-region match exactly 1 element at every checkpoint; no duplicate ids after any swap.
- rg of promote.html and field.html for float, /100, *100, set: no hits; the new describedby is a literal id string, dates come from the view model.
- Rendered = service: toast, confirm and error dates equal the seeded rule dates and next_due after the advance (10 JAN).
- Failing saves visible: forced 500 shows the error flash; stale promote shows the error line in the dialog; neither looks saved.

## Screenshots viewed

light 1440 ledger-skipped (toast "Skipped 13 DEC" with undo), dark 1024 promote-stale (error line, date field, readable), light 375 inview-error (flash at top, no overflow).

## Findings

None blocking. Note: /today skip flash has no date or undo (unchanged route copy).

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[skip flash, error flash scrolled and in view], /ledger?view=upcoming[skip toast, stale promote] x 1440/1024/375 x light/dark (re-run at b29318f3, scratch DB; shots in the reviewer's scratchpad `uir41/shots/`)
FINDINGS:
  - none. /today skip now flashes "Skipped 12 DEC" (was "Next occurrence skipped"), matching the ledger toast "Skipped 13 DEC" and the confirm "Skip 12 DEC?". Stale promote: focus on the date field, aria-describedby="field-promotion", error legible in dark. Flash scroll: smooth by default, instant under reduced motion, no move when in view. All five signals 0 in 6 sweeps.
SUGGESTIONS:
  - The /today flash has no undo while the ledger toast has one; consider the same undo on both.
  - The re-rendered date field is aria-invalid though it now holds the valid next date; describedby alone may read better.
VERDICT: PASS
