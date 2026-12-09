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
