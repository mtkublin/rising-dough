# Frontend audit: Ledger > Upcoming formula row expansion (T-LU18, issue #494)

Date 2026-12-09. Branch wi/ledger-upcoming-ui/T-LU18 at 7d782350. Skill: frontend-visual-audit, run under the heavy lock
(Playwright Chromium against uvicorn on a fresh scratch DB, never data/budget.sqlite). Seed: Salary rule 16,213.97 (monthly), formula rule
"Income tax 19%" (+19 % Salary, -19 % Bank fees, no override), formula rule "Health levy" (+9 % Salary, overrides in Dec and Jan = 2 on the rule).
Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu18a/shots/<light|dark>-<1440|1024|375>-<next-collapsed|next-expanded|this-expanded>.png` plus `forced404.png`, `forced500.png`.
All screenshots of the expanded states were viewed (1440 dark, 375 light, forced500 checked closely).

## Routes and states (each x 1440 / 1024 / 375 x light and dark = 18 captures)

| State | URL |
|---|---|
| next period, collapsed | /ledger?view=upcoming&step=1 |
| next period, both formula rows expanded | same, every .rd-expand clicked (tr.rd-detail.rd-up-detail in rd-ledger--upcoming) |
| this period, both formula rows expanded | /ledger?view=upcoming |
| fragment | GET /ledger/upcoming/formula/{rule_id}?occurrence_date= (200, 404 unknown rule, 422 missing date) |

## Diagnostics (all 18 captures identical)

horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0 for every route x viewport x theme row (also after the swap: ids re-checked post-expand).

## Step 3b

- Swap targets: #modal-root (1) and one `#formula-upcoming-r-<rule>-<date>-slot` per formula row (1 each).
- Templates (fragments/ledger/upcoming-formula.html, upcoming-row.html): no float, /100, *100, set blocks or arithmetic; all text from view.
- Rendered = service: Income tax row for jan reads "19 % x 16,213.97 Salary - 19 % x 0.00 Bank fees = 3,080.65 PLN", equal to the row amount -3,080.65 and the canvas example; Health levy "9 % x 16,213.97 Salary = 1,459.26 PLN" (formula value; the overridden row amount is 1,400.00 and the note says so).
- Override copy: no override -> "no override for jan . open in rules"; override -> "overridden for jan . 2 overrides on this rule . open in rules" (same for dec on this period).
- Fragment errors: unknown rule 404 page "Not found"; missing occurrence_date 422 "Can't save that" page.
- Forced failure of the load (route fulfilled 404 and 500): a visible flash appears ("That item was not found..." / "Something went wrong on our side. Try again."), nothing is shown as loaded.
- 375: derivation line wraps ("PLN" on its own line), card inside the viewport, no overflow.

## Findings (none blocking)

1. Behavior, minor (forced500.png): when the formula load fails the flash shows, but the row's detail panel stays empty (open row with a blank gap, toggle looks expanded) and hx-trigger "click once" gives no retry; user must reload. Suggest closing the detail row or dropping "once" on error (upcoming-row.html:47-57).
2. Observation (light-375-next-expanded.png): full-page capture shows the fixed bottom nav over the expanded card; viewport artifact only.

Verdict: CLEAN on the blocking signals; finding 1 is a polish note.
