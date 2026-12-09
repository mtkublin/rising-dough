# Frontend audit: Plan > Rules expanded rule, menu, delete (T-LU21, issue #497)

Skill run: frontend-visual-audit (diagnostic from scripts/audit_frontend.py, driven under the heavy lock), on a freshly migrated scratch DB, never data/budget.sqlite. Base sha 7c9995bc.

Seed: 2 accounts, 3 categories, rules Salary, Rent (fixed, 4 overrides: Oct 2026, Nov 2026 consumed/promoted to a real transaction, Dec 2026, Feb 2027), Bonus formula (10% of Pay), Domain (yearly), a long-description rule, a rule "Doomed" for the delete tests.

## Routes x states x viewports (1440 / 1024 / 375, light and dark)

| Route / state | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|
| /plan/rules collapsed | false | 0 | 0 | 0 | 0 |
| /plan/rules, rules 1 (fixed) and 3 (formula) expanded via the chevron | false | 0 | 0 | 0 | 0 |
| /plan/rules?rule=1&rule=3 (opens both, scrolls rule 1 to the middle) | false | 0 | 0 | 0 | 0 |
| row menu open (edit, view in upcoming, delete, cancel) | false | 0 | 0 | 0 | 0 |
| "+ override" dialog | false | 0 | 0 | 0 | 0 |
| remove-override dialog | false | 0 | 0 | 0 | 0 |
| delete-rule dialog | false | 0 | 0 | 0 | 0 |
| "view in upcoming" target (/ledger?view=upcoming&from=2027-03-01&to=2027-03-31) | false | 0 | 0 | 0 | 0 |
| override dialog after a forced 422 (amount -5) | false | 0 | 0 | 1 (the deliberate 422 resource log) | 0 |
| after add / remove override, delete unknown rule (404), delete rule (1440 light) | false | 0 | 0 | 0, 1 (deliberate 404), 3 (see finding 1) | 0 |

Every cell is the same at all six viewport x scheme combinations. The only non-zero consoleErrors are the browser's own "Failed to load resource 4xx" lines for the responses this audit forced (422, 404); no JS error.

## Checks
- 375: override rows stack as month label, amount over delta, remove x; no element overlaps another in any row (bounding-box overlap check over all .rd-ovr__item children = 0 at 1440, 1024 and 375); the month label is not overlapped (#426 does not recur). Row width 271 = scrollWidth.
- Menu: opens next to the dots button (1440: menu 1136-1336 x 477-623, button 1292-1336; 1024 right-aligned to the button; 375 bottom sheet with a title "Rent . -1,200.00 PLN", cancel). Items edit, view in upcoming ->, delete (danger colour), cancel.
- Deep link: ?rule=1&rule=3 renders both expanded; the first rule row is scrolled into view at all widths. ?rule=999 returns 404.
- View in upcoming: Domain (next 10 mar 2027) links to /ledger?view=upcoming&from=2027-03-01&to=2027-03-31; the Upcoming list for that period holds Domain (checked in page text, all 6 combinations).
- Consumed override (Nov 2026) shows "promoted" and no remove x.
- After add (Jan 2027, 1500): dialog closed, list shows 5 overrides incl. the new row, badge "5 overrides", hero -1,335.49 -> -1,635.49, rules 1 and 3 still expanded, flash "Override saved". After remove: 4 overrides, still expanded.
- 422: a bad amount shows "Enter an amount above 0.00" inside the dialog (role=alert), shot shots2/light_1440_override-dialog-422.png. (Typing letters is stripped by amount-input.js and the prefilled amount saves, as before this item; the 422 was forced by setting the raw value.)
- Delete of an unknown rule (deleted behind the page, dialog submitted): dialog stays, flash "Rule not found" visible.

## Step 3b
- rg over rules-detail.html, rules-row.html, rule-delete.html, pages/plan/rules.html for float, / 100, * 100, set blocks, currency literals: no hits.
- Rendered numbers equal the service: hero -1,335.49 = 1200 + 9.99 + 25.50 + 100 (yearly 1200/12); in +5,500.00 = 5000 + 500 (formula). Override history in the page equals the DB (Oct 1,150.00 -50.00; Nov 1,250.00 promoted; Dec 1,300.00 +100.00; Feb 900.00 -300.00; deltas against the 1,200.00 rule amount). Row amount shows the next occurrence amount (Rent -1,200.00, then -1,500.00 once Jan 2027 is overridden), settings panel shows the rule amount 1,200.00.
- DB after delete: recurring_rules.deleted_at set (id 6), audit_log row operation=delete entity_type=recurring_rule.
- Swap targets: #rules-results, #rules-hero, #modal-root each match exactly one element before and after swaps (no bad hx-target in any capture); no duplicate ids after the swaps.
- Events: ledger-stale emitter (override save/remove, delete) has the listener in app-plan-rules.js.
- Not exercised: non-PLN / JPY (tab is base-currency PLN in this seed).

## Findings
1. BLOCKING (Behavior). Deleting a rule that is expanded does not refresh the list: app-plan-rules.js:8-16 rebuilds the refetch URL from every open row, including the deleted rule, and plan.py:116-121 answers 404 for a non-live id, so both refetches (results and hero) fail. Result: the deleted rule's row stays visible, hero stays at the old total with the old rule count, and a second flash "Rule not found" appears next to "Rule Doomed deleted" (shot: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu21aud/shots/light_1440_after-delete.png). Reproduce: open /plan/rules?rule=6 (or expand the rule with the chevron), menu, delete rule. Fix: drop the id of the rule that was just deleted from the refetch (or make the refetch ignore unknown rule ids instead of 404 when it is the HX refetch).
2. Minor (observation). The delete dialog confirm in the 422 / 404 path is fine; typing letters in the override amount is stripped client-side and saves the prefilled default (pre-existing, not part of this item).

Screenshots (viewed): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu21aud/shots/ (58, <scheme>_<viewport>_<state>.png: expanded rows 1440 light and 375 dark, deeplink 375 light, view-in-upcoming 1440 light and 375 dark, after-delete) and /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu21aud/shots2/ (36 viewport shots with the menu, dialogs and 422 settled: light 1440 menu, 422 and delete dialog, light 375 bottom-sheet menu and remove dialog, dark 1024 menu).

## Design deviations

1. Formula rules also show the RULE settings panel (handoff `rules--expanded` draws only FORMULA and OVERRIDES for them). The issue requires the expanded rule to show settings for every rule; the three panels fit at 1024 and 375.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (check-ui); the brief names the PlanRules canvas board, the package pages plan/rules--expanded, overlays/row-menu--rule and delete-rule, and docs/design/specs/upcoming-and-rules.md as the reference
CHECK-UI: PASS (colours, lengths, tokens). HINTs new-component .rd-rule-kv and .rd-expand-spacer-inline (plan.css:550, :573), new-template rules-detail.html and rule-delete.html: covered by the handoff named in the brief, not a skipped designer.
ROUTES: /plan/rules, /plan/rules?rule=1&rule=3 (fixed with overrides incl. promoted, formula expanded), row menu, + override dialog (and 422), remove-override dialog, delete dialog, delete of an expanded rule, view in upcoming target x 1440/1024/375 x light/dark
VERIFIED (review run on 878e368b, scratch DB, heavy lock, shots in /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu21rev/rshots, rshots2, dshots):
  - Delete of an expanded rule (blocking finding 1 of the audit): deep link at 1440 light, chevron-expanded at 375 dark, deep link at 1024 light. The deleted row is gone, the other open rows stay open, the hero drops (6 rules -1,335.49 to 5 rules -1,325.50; then 4 rules -1,300.00; then 3 rules -1,200.00), one visible flash ("Rule Doomed deleted", dshots/light_1440_deeplink_6_after.png), no dialog left open, consoleErrors 0, requestFailures 0, horizontalScroll false. Fixed.
  - Diagnostics, 36 viewport x scheme x state captures (drive2): horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0 everywhere; consoleErrors only the deliberate 422 resource line.
  - Menu: popover next to the dots at 1440 and 1024 (right edge aligned to the button, items edit, view in upcoming, delete in danger colour), bottom sheet at 375 with the rule name and amount as title and a cancel button; legible in dark.
  - 375: sections stack (rule, formula, overrides), override rows month / amount / delta / remove with no overlap (#426), no horizontal scroll; consumed Nov 2026 shows "promoted" without remove; deep link scrolls the rule into view.
  - 422 on override: "Enter an amount above 0.00" visible in the dialog at all widths and themes.
FINDINGS:
  (none blocking)
SUGGESTIONS:
  - Handoff rules--expanded shows the formula rule with only FORMULA and OVERRIDES panels; the build adds a RULE settings panel for formula rules too (three panels, tight at 1024). Keep if intended, else list it under Design deviations.
  - The handoff formula panel states the next amount as "next: thu 12 nov -> 3,080.65" inside the description line; the build prints "next amount 500.00 PLN" as its own line. Copy only.
VERDICT: PASS
