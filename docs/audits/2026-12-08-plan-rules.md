# Frontend audit: Plan > Rules tab (T-LU20, issue #496)

Skill run: frontend-visual-audit (diagnostic from scripts/audit_frontend.py, driven under the heavy lock), on freshly migrated scratch DBs (full and empty), never data/budget.sqlite. Base sha cd11c0ba.

Seed: 2 accounts (Main, Card), 3 categories (Rent, Fun, Pay), monthly/quarterly/yearly rules, incoming and outgoing, a formula rule (10% of Pay), a rule with one override (Rent), a long-description rule, one ended rule. Empty DB for the empty state.

## Routes x viewports (1440 / 1024 / 375, light and dark)

| Route | Result at each of 6 combinations |
|---|---|
| /plan/rules | horizontalScroll=false overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0 |
| /plan/rules?category_id=3 | same, all zero |
| /plan/rules?account_id=2 | same, all zero |
| /plan/rules?cadence=quarterly | same, all zero |
| /plan/rules?q=zzznomatch (no match) | same, all zero |
| /plan/rules on the empty DB | same, all zero |
| /plan, /plan?tab=year, /plan?tab=forecast, /plan?tab=analytics (tab bar) | same, all zero |

Totals: 0 horizontalScroll, 0 overflowingElements, 0 duplicateIds, 0 consoleErrors, 0 requestFailures. (First sweep: forecast/analytics were requested at wrong URLs /plan/forecast, /plan/analytics and gave 404; re-run at /plan?tab=forecast and /plan?tab=analytics, the URLs the tab bar uses, all zero.)

Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu20/shots/ (60, named <scheme>_<viewport>_<db>_<route>.png) and /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu20/shots2/. Viewed: light 1440 full list (hero, tabs, filters, cadence groups, override chip, formula chip, ended section), dark 375 full list (rows stack, long description wraps, tab bar scrolls sideways inside its own row), dark 1024 empty state, light 375 no-match state ("Nothing matches these filters" with clear filters). HTMX filter swap shots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu20/shots/htmx_<viewport>.png.

## Step 3b

- Templates (pages/plan/rules.html, fragments/plan/rules-*.html, pages/plan/_tabs.html): rg for float, / 100, * 100, set blocks, PLN or currency literals: no hits.
- Rendered hero equals the service value (plan_rules_data.page_context on the same DB): "−1,525.50 PLN out | in +5,500.00 · net +3,974.50 · 7 rules · quarterly and yearly rules spread per month". Hand check: out 1200 + 100 + 25.50 + 100 (quarterly 300/3) + 100 (yearly 1200/12); in 5000 + 500 (formula).
- Hero follows the filter: category Rent gives "−225.50 PLN out | in 0.00 · net −225.50 · 3 rules" after the HTMX swap (hero updated through hx-select-oob).
- Swap targets: #rules-results, #rules-hero, #rules-filters each match exactly one element before and after the swap at all 3 viewports; every hx-target on the page (#modal-root, #rules-results) resolves to one element. No duplicate ids after the swap; no console errors or failed requests during it. On phone the extra filters are behind the "filters" toggle (works).
- Failing saves: the tab has no state-changing form (filters are GET, "+ new rule" opens the existing add dialog); nothing to force.
- Non-PLN and JPY formatting: the tab shows base-currency PLN only in this data; not exercised here.

## Findings

None blocking. Observations: rule-row expand and the kebab menu have no behaviour (T-LU21); "+ new rule" links to the existing add dialog (T-LU23); the empty state offers "[ new entry ]" rather than "+ new rule" (check against the design); on 375 the tab bar scrolls inside its row so "analytics" is off-screen (no page overflow).
