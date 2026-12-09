# Frontend audit: Ledger › Upcoming filters, no-match state, export menu (T-LU16, issue #492)

Date 2026-12-09. Branch wi/ledger-upcoming-ui/T-LU16 (sweep taken at 695a8412). Skill: frontend-visual-audit, run under the heavy lock
(Playwright Chromium against uvicorn on a freshly migrated scratch DB, never data/budget.sqlite). Seed: the T-LU15 seed (planned overdue / promoted /
future items, monthly rules incl. a formula rule, an override, a skipped occurrence) plus a planned "Car insurance" on 15 Jan 2027 next to "Car service" on 10 Jan.
Screenshots (viewed): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu16aud/shots/<light|dark>-<1440|1024|375>-<state>.png` (112 captures), plus `<theme>-<w>-export-open2.png` and `forced-500.png`.

## Routes and states (each x 1440 / 1024 / 375, light and dark)

| State | URL (all /ledger?...) |
|---|---|
| this period | view=upcoming |
| type planned / recurring / overridden only | view=upcoming&type=planned, &type=recurring, &type=recurring_overridden |
| category / account | view=upcoming&category_id=1, &account_id=1 |
| direction | view=upcoming&direction=income, &direction=expense |
| search | view=upcoming&q=gym |
| no match, next date | view=upcoming&q=car+insurance (text, "search all →", "next: fri 15 jan 2027") |
| no match, no next date | view=upcoming&q=zzz |
| no match, range cleared | view=upcoming&all=1&q=zzz (no "search all") |
| empty state | view=upcoming&from=2027-06-03&to=2027-06-04 |
| export ▾ open | view=upcoming&type=planned, export button clicked (popover at 1440/1024, bottom sheet at 375) |
| HTMX swap | view=upcoming&step=1, type select to planned, then typed search "gym" |
| phone filters toggle | view=upcoming at 375 (collapsed, then expanded) |
| bad filter value | view=upcoming&type=bogus, &direction=sideways, &category_id=abc |

## Diagnostics

All 102 route x viewport x theme captures (plus the interaction states): horizontalScroll=false, overflowingElements=0, duplicateIds=0, requestFailures=0.
consoleErrors=0 on every capture except the 18 deliberate bad-value routes, whose only console entry is the browser's own "Failed to load resource ... 422" line
(expected, the page itself renders the visible error). Also clean after each HTMX swap and with the export menu open (horizontalScroll=false at 375).

## Step 3b

- Swap targets: the filter form's hx-target #ledger-table, plus #upcoming-table, #ledger-range, #ledger-export, #export-menu and #ledger-filters: exactly 1 match each, before and after the swap and after the typed search, at 1440, 1024 and 375, both themes. No duplicate ids after the swaps.
- HTMX contract: changing type on view=upcoming&step=1 fetched /ledger/table?view=upcoming&step=1&type=planned&...; the range label stayed "jan 01 jan - 31 jan" (before, after the select and after the search) and the export hrefs were refreshed out of band: /upcoming/export?step=1&format=csv became ...step=1&type=planned&format=csv and then ...&type=planned&q=gym&format=csv (parquet likewise).
- Templates (fragments/ledger/upcoming-filter-bar.html, upcoming-table.html, upcoming-range-bar.html, export-menu.html, pages/ledger/index.html): rg for float, /100, *100, set blocks: no hits.
- Rendered = service: hero net / in / out compared with build_upcoming + parse_upcoming_filters on the same scratch DB for 10 filter states, all equal: this period +6,198.45 (in 9,120.45, out 2,922.00); type planned +478.45 (1,120.45 / 642.00); recurring +5,720.00 (8,000.00 / 2,280.00); overridden only -680.00; income +9,120.45; expense -2,922.00; q=gym -50.00; account Main = unfiltered; step=1 planned -3,189.80 (Car service 2,239.80 + Car insurance 950.00, matches the day nets). Footer counts: "4 planned items · recurring hidden by the type filter" (the 4 rows listed), "4 recurring items · planned hidden ...", "1 overridden item · other hidden ...", "2 planned items ..." in Jan. The category filter was only exercised with an empty category (Transit, 0 items); value comparison covered type, direction, account, search and range.
- Failing requests: a hand-made bad value on the page (type, direction, category_id) answers 422 with the visible "Can't save that ... type must be one of all, planned, recurring, recurring_overridden" page; the same on GET /ledger/table (HX-Request) answers 422 with an error flash in the response; a forced 500 on /ledger/table after changing the type select shows the visible flash "Something went wrong on our side. Try again." (forced-500.png). Money formatting: the scratch data is PLN only; the touched templates print only view-model strings, no money filter calls of their own (non-PLN / JPY not applicable to this change).

## Design deviations (implementer, confirmed in the captures)

1. The filter bar reuses the Actual `rd-filters` bar with an `--upcoming` modifier (4 selects + search, from/to replaced by the range bar) instead of a new component. Matches the canvas row; at 1024 the search field sits above the four selects.
2. The type filter is a native `<select>` (all types, planned, recurring, recurring · overridden only), not the popover listbox of UpcomingPieces "type filter". Works without script; see finding 1.
3. The non-search no-match text is "No matches for these filters in <range>." (the canvas draws only the search case "No matches for “car insurance” in <range>."); "search all →" and "next: ..." shown as on the board, "search all" absent when the range is already cleared.

## Findings

1. Layout, 1440 and 1024, light and dark (dark-1440-type-overridden.png, light-1024-type-overridden.png): the selected type "recurring · overridden only" is clipped in the select to "recurring · overridder" (text 211 px, space 169 px; at 375 it fits). The option text is cut in the closed select; cosmetic but visible. Fix: shorten the label in the closed state (e.g. "recurring · overridden") or give the type column more width. Source: label in src/budget_planner/web/ledger_upcoming_view.py:517, grid in src/budget_planner/web/static/rd/css/pages/ledger.css:584-593.
2. Behaviour, minor (forced-500.png): when the table fetch fails the select keeps the new value ("planned") while the list below stays unfiltered; the error flash is visible, so the failure is not silent. Triaged, not blocking.
3. Export popover at 1440 overlaps the search field (export-open2.png), expected for a popover; menu inside the viewport, bottom sheet at 375.
4. Filter bar order at 1024 is search then selects, at 1440 selects then search, at 375 search then "filters" then selects: as the board/spec responsive intent; no overflow.

Verdict: CLEAN on the blocking signals; finding 1 is a visible polish defect for the implementer.

## UI review
Reviewer sweep at c94519ae (fresh agent, heavy lock, scratch DB copy, never data/budget.sqlite). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu16rev/shots/<theme>-<w>-<state>.png` (viewed: type overridden, no-match next/none, empty, phone filters open, export open, forced 500).
Re-verified the three open points: (a) every select (type, category, account, direction) measured with canvas text width vs inner width for every option at 1440 (type 252 px avail, longest option fits) and 1024 (243 px): nothing clips; (b) forced 500 and aborted /ledger/table after changing a select: the field reverts to the last applied value (also after a successful change, which becomes the new applied value), one flash "Something went wrong on our side. Try again." (one toast element); (c) 375: no overflow, selects hidden behind the "filters" toggle (44 px tall), visible after toggling.
Also: 84 captures (14 states x 3 widths x 2 themes) horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0; export popover sits under the export button (inside the viewport at 1440/1024, bottom sheet at 375, no overflow, both themes); HTMX swap keeps the range label and refreshes export hrefs (type=planned&q=gym); swap targets 1 match each; Tab order reaches skip link, nav, tabs, period controls.
Declared deviations judged: 1 (rd-filters reuse with --upcoming modifier) keeps the board's row and the shipped Actual bar, accepted; 2 (native select instead of popover listbox) same options and values, intent kept (pick one type, list reloads), accepted; 3 (non-search no-match text) extends the board's copy in the same tone, accepted.
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/upcoming-and-rules.md
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[all, type planned/recurring/overridden, category, account, income, expense, search, no match with next date, no match no next date, no match range cleared, empty range, range=all, export open, phone filters toggle, forced 500, HTMX swap] x 1440/1024/375 x light/dark
FINDINGS:
  - none (earlier finding 1, select clipping, and finding 2, field not reverting, are fixed in c94519ae)
SUGGESTIONS:
  - At 375 the export button wraps onto its own row under the period stepper; a row with the stepper would save one line of height.
  - The 375 filters toggle stays filled after the sheet is closed in the collapsed state of the search-only screens; fine, but check once against Actual for parity.
VERDICT: PASS
