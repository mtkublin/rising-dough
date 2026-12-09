# Frontend audit: new entry opens on the right tab, save toast links to Upcoming (T-LU23, issue #499)

Date 2026-12-09. Branch wi/ledger-upcoming-ui/T-LU23 (sweep at a607ef2c). Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a freshly migrated and seeded scratch DB, never data/budget.sqlite). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu23aud/shots/<light|dark>_<1440|1024|375>_<state>.png` (114 captures, 19 per sweep).

## Routes and states (each x 1440 / 1024 / 375, light and dark = 6 sweeps)

/ledger?view=upcoming, /plan/rules, /today, /ledger, /ledger?view=actual: new entry via top bar (1440/1024) or tab-bar "+" (375), dialog opened. /plan/rules "+ new rule" (1440/1024). Planned save and repeating save with failing-save first, toast, "view →" landing.

## Diagnostics (all 114 rows)

horizontalScroll=false, overflowingElements=0, duplicateIds=0, requestFailures=0 on every row. consoleErrors=0 except the browser's own "Failed to load resource ... 422" line logged by the deliberate bad-amount save (1 after the planned failing save, 2 after the repeats one); no JS error. Swap targets #modal-root and #toast-root each match 1 element after the saves.

## Tab the dialog opens on (read from the DOM, identical in all 6 sweeps)

- /ledger?view=upcoming: tab "planned" is the current one, form posts /planned, no credit-limit line.
- /plan/rules (top bar, "+ new rule", 375 tab-bar "+"): tab "repeats", form posts /recurring (start, cadence, formula fields), no credit-limit line.
- /today, /ledger, /ledger?view=actual: tab "happened", form posts /transactions, credit-limit line (#credit-line) present.
- Empty states ([ new entry ] in the upcoming and rules empty states): not reachable on the seeded DB (filters give "Nothing matches these filters"); their hrefs are asserted by tests/integration/web/test_new_entry_origin.py, not by this sweep.

## Toasts and landing

- Planned (amount 12.34, due 15 Jan 2027): "planned · AuditPlanned <tag> saved for fri 15 jan" + "view →", href /ledger?view=upcoming&from=2027-01-01&to=2027-01-31. Following it lands on Upcoming 01 jan - 31 jan with the new row visible (hero 12 items).
- Repeating (start 20 Jan 2027): "repeats · AuditRule <tag> saved · first on wed 20 jan" + "view →", same href; the rule row is visible on landing.
- Toast layout at 375: 343 px wide (x 16..359), link 63x36 px, sits above the tab bar; no horizontal scroll. At 1440/1024 it is bottom left, link 79x36.
- Failing save (amount -5 forced past the client sanitiser): dialog stays open on the same tab, "Enter an amount above 0.00" under the hero, no toast, both planned and repeats, all sweeps.

## Step 3b

- Swap targets: #modal-root and #toast-root 1 each. Duplicate ids 0 after the swaps.
- Templates (layouts/base.html, new_entry_url): only a default() of a view-model URL; no float, /100, *100, set or arithmetic.
- Rendered = saved data: toast title, date text (fri 15 jan, wed 20 jan) and period link equal the posted values; the landing page shows the row with 12.34 / the rule.
- Failing saves visible (above); no toast on failure.

## Findings

None.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (check-ui base origin/ledger-upcoming-ui; the brief names the handoff: canvas UpcomingPieces, package page overlays/toasts--upcoming at origin/wi/ledger-upcoming-ui/T-LU04, spec docs/design/specs/upcoming-and-rules.md, reviewed as the handoff layer)
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[page, new entry dialog, planned save toast, view landing, empty state + its new entry], /plan/rules[page, new entry dialog, + new rule, repeats save toast, view landing, empty state + its new entry], /today[new entry dialog, planned save toast off the ledger], /ledger[new entry dialog] x 1440/1024/375 x light/dark (demo copy + empty scratch DB, 104 captures under /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/uirev/shots/, 0 horizontal scroll, overflow, duplicate ids, console errors, failed requests)
Checked and matching the spec and package: opening tab per origin (Upcoming top bar, 375 tab-bar "+" and empty-state [ new entry ] -> planned, /planned, no credit line; Rules top bar, tab-bar "+", "+ new rule" and empty-state [ new entry ] -> repeats, /recurring; Today and Ledger actual -> happened with the credit line), toast copy ("planned · Tax refund saved for fri 15 jan", "repeats · Gym saved · first on sun 07 feb"), link text "view →" placed last in the toast, bottom-left at 1440/1024, full width above the tab bar at 375 (toast bottom 724, tab bar top 740), href to the pay period holding the date, landing shows the saved row.
FINDINGS:
  - RETURN design-system/base-UI /ledger?view=upcoming[planned save toast], /plan/rules[repeats save toast], /today[planned save toast] @ 1440, 1024, 375 light and dark: the new "view →" toast action is an <a class="rd-toast__action">, which (unlike the sibling undo toast's <button>) does not center its label: the text sits at the top of the 36 px pill at every width, and at 375 it wraps onto two lines ("view" / "→") inside the 66 px pill. The handoff page overlays/toasts--upcoming renders the same quirk (its <a> actions use the same rule), so this is a component gap, not a listed deviation; the anchor form of .rd-toast__action needs the button's centering and no wrap (e.g. inline-flex, align-items center, white-space nowrap, tokens only) in the app component CSS, plus a designer change request so the package and system bundle match. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/uirev/crop_375.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/uirev/crop_dark_375.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/uirev/crop_1440.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/uirev/shots/light_375_planned-toast.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/uirev/shots/dark_1440_today-planned-toast.png; src/budget_planner/web/static/rd/css/components/feedback.css:130, src/budget_planner/web/static/rd/js/app-toast.js:51)
SUGGESTIONS:
  - Toast keyboard reach on desktop: after a save focus returns to [ new entry ], and the toast sits after 100+ tabbable rows on Upcoming (Tab did not reach it in 120 presses before the 8 s lifetime); at 375 it is 3 Tabs away. Same as the base undo toast; consider a shortcut or announcing the link.
  - The toast action is 36 px tall (--size-control-sm), under a 44 px touch target at 375; same as the base undo action.
  - The command palette "new entry" item still opens happened on Upcoming and Rules (layouts/_palette.html:79); the spec names only the top bar, "+", "+ new rule" and empty states, so this is consistent, but origin-aware would match.
VERDICT: RETURN
