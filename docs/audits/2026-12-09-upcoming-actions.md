# Frontend audit: Ledger > Upcoming row actions (T-LU17, issue #493)

Date 2026-12-09. Branch wi/ledger-upcoming-ui/T-LU17 (sweep at a033e6de). Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a freshly migrated and seeded scratch DB, never data/budget.sqlite). Seed: overdue, due-today, future and promoted planned items; recurring rules (salary, flat with override, streaming skipped, cloud storage promoted, formula income tax). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu17aud/shots/<light|dark>-<1440|1024|375>-menu-<kind>-<state>.png`, `B-*.png` for the behaviour steps.

## Routes and states (each x 1440 / 1024 / 375, light and dark = 6 sweeps, 60 captures with menus)

/ledger?view=upcoming with the row menu opened on every row: planned overdue / due today / to come / promoted, recurring to come / promoted / skipped. Behaviour steps on /ledger?view=upcoming&step=1 (1440) and a 375 phone pass.

## Diagnostics

All 60 rows (list + menu open per row state, both themes): horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. After the HTMX skip/undo swaps: duplicateIds=0, consoleErrors=0.

## Menus per state (read from the DOM, identical in both themes)

- recurring to come: override this month, skip this month, edit rule, open in rules > (promote is the row button at 1440/1024, first item in the 375 sheet).
- planned to come/overdue/due today: edit, delete (promote button; first sheet item at 375).
- recurring promoted: view transaction >, edit rule. Planned promoted: view transaction >.
- recurring skipped: undo skip, edit rule, open in rules >.
- Placement (1440/1024): menu 200 px wide, right edge aligned with the ⋮ button (x 1136..1336 under button 1292..1336), 4 px below it, flipped above it when it would not fit. Next to the button in every state (screenshots viewed).
- 375: bottom sheet (full width 375, anchored to the bottom, grabber, title with amount, cancel); promote first for all non-promoted rows; no horizontal scroll with the sheet open (9 rows).

## Step 3b

- Swap targets: hx-target ids on the page (#modal-root, #upcoming-p-*-row delete targets) each match exactly 1 element.
- Templates (fragments/ledger/upcoming-*.html, menus/row-menu.html): grep for float, /100, *100, set blocks, arithmetic: no hits.
- Rendered = service: hero +6,169.45 (in +9,120.45, out -2,951.00); row amounts +8,000.00 salary, -680.00 flat override, -1,600.00 formula, day nets +1,091.45 on 9 dec (1,120.45 - 29.00) all consistent with the seed.
- Skip a future month (step=1, Salary 10 Jan 2027): toast "Skipped January 10" with undo; DB row (rule 1, 2027-01-10, skipped) present, row shows "skipped . undo"; toast undo reloads the page, DB row absent, row back to to_come. Menu "undo skip" and the inline "undo" both restore (DB row absent each time).
- Override dialog from the Jan row: titled "override occurrence . Salary", month "January 2027", hidden year=2027 month=1, amount preset 8,000.00.
- open in rules: lands on /plan/rules?rule=2 with status 200, no console error, page renders.
- edit rule, planned edit, view transaction and promote dialogs all open from their menus.
- Failing saves (forced 500/404/409 on promote submit and on skip): a visible flash each time ("Something went wrong on our side. Try again.", "That item was not found...", "That item changed in the meantime..."); the promote dialog stays open; the skipped row stays to_come and no override row is written. (app-toast.js turns the error into a flash; there is no success toast.)

## Findings

None. (Declared absent: "paid by existing..." item, T-LU19.)

## UI review
LAYERS design-system=on base-ui=on handoff=none (spec docs/design/specs/upcoming-and-rules.md, canvas boards UpcomingPieces/Linked/Phone/PhoneLink)
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[row menus per state, phone sheet, skip toast, override dialog, promote/skip failure flashes], /plan/rules?rule=<id> x 1440/1024/375 x light/dark
FINDINGS:
  - none. Viewed: light 1024 and dark 1440/1024/375 menus (to-come, skipped), skip toast, override dialog (preset "January 2027", 8,000.00), promote 409 flash (dialog stays open), skip 500 flash, rules landing. Menus open next to the dot menu button and stay readable in both themes; 375 sheet lists promote first, no overflow; flashes visible; toast carries undo.
SUGGESTIONS:
  - /plan/rules?rule=<id> renders the rules list with no row highlight or scroll to the rule (B-rules-landing.png, 1440 light); a highlight would confirm the landing. Not in the spec, so not blocking.
  - At 1024 and 1440 the open menu covers the "view" link of the row above; harmless, transient.
VERDICT: PASS
