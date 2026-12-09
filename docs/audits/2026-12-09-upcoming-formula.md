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
Reviewed at 89071985 (includes the retry fix 89071985). Second render under the heavy lock on a scratch DB (formula rules with and without override), 18 captures (3 states x 1440/1024/375 x light/dark): horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0 in all; ids and swap targets (#modal-root, one `#formula-upcoming-r-*-slot` per row) checked again after the swap. Shots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu18r/shots/`.
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS (HINTs new-component .rd-up-detail and new-template upcoming-formula.html: the classes and the detail row are in the spec's component table, docs/design/specs/upcoming-and-rules.md lines 70-71, so not a skipped design)
ROUTES: /ledger?view=upcoming&step=1 [collapsed, expanded no override, expanded with override, failed load 500 + retry + close + reopen, keyboard Enter], /ledger?view=upcoming [expanded] x 1440/1024/375 x light/dark (failed-load flow at 1440 and 375 x light/dark)
FINDINGS:
  - RETURN behaviour/handoff states, ledger?view=upcoming&step=1 [failed load] @ 1440 and 375, light and dark: the failed-load fix does not work for an HTTP error. After a forced 500 the flash shows but the row stays aria-expanded="true" with an empty open detail panel (fail-light-1440.png, fail-dark-375.png: Health levy toggle still down-pointing, blank gap). The next click then only closes it (aria-expanded false, 0 requests), the one after reopens and fetches: two extra clicks to retry; the brief requires "row collapses, aria-expanded=false, next click retries and loads". Measured in all 4 width x theme runs (after500.exp=true, retryReqs=0, closeReqs=1). Cause: app-toast.js:237 and :242 set detail.isError=false in htmx:beforeSwap, so htmx:responseError never fires for 4xx/5xx (skeleton.js:27-29 says so); the new handler at src/budget_planner/web/static/rd/js/expand.js:26-29 is therefore dead for HTTP errors (htmx:sendError at :30 only covers a network failure). Fix: collapse on htmx:afterRequest when !detail.successful or xhr.status >= 400 (as skeleton.js:30-38 does). The e2e journey (tests/e2e/journeys/test_formula_preview.py:324-330) fulfils 500 the same way, so check it really exercises this on the branch tip.
  - RETURN handoff UpcomingNext, expanded formula row @ all widths, both themes: undocumented differences from the board and spec (docs/design/specs/upcoming-and-rules.md:176): source lines read "Salary · this month 16,213.97" instead of "Salary · sat 07 nov" / "Side Income · no occurrences" (src/budget_planner/web/ledger_upcoming_view.py:558; the breakdown service carries no occurrence dates, so this one may be a data limit), and the result line reads "19 % x 16,213.97 Salary - 19 % x 0.00 Bank fees = 3,080.65 PLN" instead of "19 % x 16,213.97 - 19 % x 0.00 = 3,080.65 PLN" (ledger_upcoming_view.py:563-575). No "Design deviations" list names them (no PR yet; the audit record says the text equals the canvas example, which is not exact). List each as a numbered deviation with its reason in the PR, or match the canvas; the operator can then accept or send it back to the designer.
SUGGESTIONS:
  - Visuals match the board otherwise: raised card with radius-menu, caption "FORMULA . JAN", operator line with chips, kv lines, rule above the result, override note with "open in rules" link, toggle next to the row menu, both themes legible, 375 wraps ("PLN" drops to its own line) with no overflow.
  - Body: the 500 flash appears twice in the DOM (flash list shows two identical alerts, one visible); check whether app-toast renders a duplicate live region for this request.
  - The toggle glyph is small (about 8 px) beside the row menu at 1440; the board draws it as an icon button of the same size as the menu button.
  - 375: the fixed bottom nav covers part of the expanded card in full-page captures (viewport artifact).
VERDICT: RETURN
