# Frontend audit: Ledger > Upcoming without the formula expand (T-MT45, issue #541)

Date 2026-12-09. Branch wi/fix/post-340/T-MT45. Skill: frontend-visual-audit (Playwright Chromium against uvicorn on a fresh scratch DB, never data/budget.sqlite).
Seed: Salary rule 16,213.97 monthly from 12 dec, formula rule "Taxes" (+19 % Salary, -19 % Bank fees) = -3,080.65.
Screenshots (viewed 1024 dark and 375 dark): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/au/<light|dark>-<1440|1024|375>.png`.

## Route and states

`/ledger?view=upcoming` x 1440 / 1024 / 375 x light and dark = 6 captures. No form changed; the row loses its expand button and hidden detail row.

## Diagnostics (all 6 captures)

horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. `.rd-expand`/`[data-js=expand]` count 0 and `tr.rd-detail` count 0 on the page; the Taxes row still carries the "ƒ formula" tag, Salary has none.

## Step 3b

- Template: upcoming-row.html lost the button and detail row; no arithmetic, float or set blocks.
- Rendered = service: Taxes -3,080.65 PLN, hero out -3,080.65, in +16,213.97, net +13,133.32.
- HTMX: no swap target left for the row (the `#formula-*-slot` ids are gone); `GET /ledger/upcoming/formula/{id}` answers 404.

## Findings

None blocking. 375: the fixed bottom nav overlaps rows in full-page captures (viewport artifact).

## Design deviations

None: only removal of an element; no new design.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[formula rule in range, long titles, row menu open on a formula row, Tab order] x 1440/1024/375 x light/dark (head 6b161dc4 vs base fix/post-340 02411b9c, same seeded scratch DB, never data/budget.sqlite)
Evidence: screenshots `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/rv45/shots/{head,base}-{light,dark}-{1440,1024,375}[-view].png`, `head-light-1440-menu.png`; all 12 captures: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. Head: `.rd-expand`/`[data-js=expand]` 0, `tr.rd-up-detail` 0; the "ƒ formula" tag stays on both formula rows, legible in both themes.
Alignment (measured): head, every row at 1440 has promote right 1288 / row menu left 1292 (1024: 928 / 932; 375: menu left 299), formula and non-formula rows identical, no gap or empty slot where the button was. Base offset formula rows (promote right 1282.6, menu left 1313; 375 menu left 323), so the removal also restores column alignment. Actions cell width and row heights unchanged (150 px at 1440/1024, 44 px at 375).
UX: Tab order on a formula row is promote, Row menu (no orphan stop). Row menu on a formula row keeps "open in rules →", the path to the derivation now that F3.12e lives in Plan › Rules (requirements amended in this branch). Removal of an element only: no new design, no designer needed.
FINDINGS:
  - none
SUGGESTIONS:
  - 375 full-page captures show the fixed bottom nav over a row (capture artifact, unchanged from base); viewport captures are clean.
  - Consider a title/tooltip on the "ƒ formula" tag pointing to Plan › Rules for the derivation, since the row no longer explains itself (polish, not blocking).
VERDICT: PASS
