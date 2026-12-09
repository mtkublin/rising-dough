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

## Design deviations

1. Result line keeps the category names: "19 % x 16,213.97 Salary - 19 % x 0.00 Bank fees = 3,080.65 PLN" where the board reads "19 % x 16,213.97 - 19 % x 0.00 = 3,080.65 PLN". Reason: feature #474 states the derivation with the names ("19 % x 16,213.97 Salary - 19 % x 0.00 Bank fees = 3,080.65"); orchestrator decision, the figures are the same.
2. Source lines read "<categories> . this month <sum>" (one line per formula term) where the board reads "Salary . sat 07 nov 16,213.97" / "Side Income . no occurrences 0.00" (one line per category with the occurrence date). Reason: data limit, `formula_breakdown` returns one source sum per term, not the source occurrences or their dates; showing them needs a new per-category occurrence read, left out of this item. The sums equal the service values.

## UI review
Reviewed at ca7484ac (retry fix on htmx:afterRequest, deviations listed). Render under the heavy lock on a scratch DB (rules with and without override): 18 captures (3 states x 1440/1024/375 x light/dark) all horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0; swap targets (#modal-root, one `#formula-upcoming-r-*-slot` per row) unique after the swap. Failed-load flow re-run at 1440 and 375 x light/dark (forced 500): flash shown, aria-expanded=false and panel hidden at once; next click sends 1 request and opens the loaded card; closing click sends 0 requests; the click after reopens with 1 request; Enter on the focused toggle works; no page errors. Shots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu18r/shots/`.
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/upcoming-and-rules.md + canvas UpcomingNext
CHECK-UI: PASS (HINTs new-component .rd-up-detail and new-template upcoming-formula.html: the classes and detail row are in the spec's component table, lines 70-71, so not a skipped design)
ROUTES: /ledger?view=upcoming&step=1 [collapsed, expanded no override, expanded with override, failed load 500 + retry + close + reopen, keyboard], /ledger?view=upcoming [expanded] x 1440/1024/375 x light/dark
FINDINGS:
  - Closed (earlier RETURN, failed load did not collapse): fixed at ca7484ac, verified above.
  - Closed (earlier RETURN, undocumented handoff differences): both are now Design deviations 1 and 2 with reasons; neither changes the design's intent (what the user sees first, what they can do, the flow), so accepted: figures are the service's, the card layout, chips, rule and override link match the board.
SUGGESTIONS:
  - The "two flashes" seen earlier is a probe artifact (my selector matched a region and its .rd-flash child); one banner is visible in fail-*.png.
  - The toggle glyph is small (about 8 px) beside the row menu at 1440; the board draws it as an icon button of the same size as the menu button.
  - 375: the fixed bottom nav covers part of the expanded card in full-page captures (viewport artifact).
VERDICT: PASS
