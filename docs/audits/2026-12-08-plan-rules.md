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

## UI review
LAYERS design-system=on: base-ui=on handoff=none (brief names the canvas export PlanRules(.light).dc.html, UpcomingEmpty, spec docs/design/specs/upcoming-and-rules.md; judged against them)
CHECK-UI: PASS (colours, lengths, tokens PASS; HINTs new-component .rd-rule-tags/.rd-rule-overdue/.rd-rule-menu, new-property --ledger-cols, new-template x6: all covered by the handoff spec plan/rules, not a skipped designer)
ROUTES: /plan/rules, ?category_id=, ?account_id=, ?cadence=quarterly, ?q=no-match, empty DB, /plan, /plan?tab=year|forecast|analytics x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /plan/rules (full list, every row) @ 1024 light and dark: the row actions cell (expand ▸ and ⋮) wraps onto a second grid line, so every row is about 100px tall with a blank band and the ⋮ sits under the day/description columns, not at the right edge; 1440 is correct and the handoff shows one-line rows at 1024. The rules table declares 7 tracks (plan.css:497-499) but the 48-64rem / sched overrides (ledger.css:474-481, and the .rd-ledger--sched base list at ledger.css:3) declare 6, and the rules table reuses rd-ledger--sched (rules-table.html:6); the 7th cell auto-places on a new line. Give the rules table its own track list in the 1024 band (and verify 768) so the row stays one line. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu20/shots/light_1024_full_plan_rules.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu20/shots/dark_1024_full_plan_rules.png)
SUGGESTIONS:
  - 375 tab bar (judgement asked): acceptable. The 5 tabs scroll inside .rd-tabs (page does not scroll, diagnostics 0), the same pattern the 4-tab bar already used (analytics was already cut at 375 in base), and the cut-off "forecast" hints scrollability. One weakness: on ?tab=analytics at 375 the active tab is off-screen (shots2/light_375_full_plan_tab_analytics.png); scroll aria-current into view (small JS or reorder) as a follow-up, not blocking.
  - Empty state tab label reads "rules" where the spec says "rules 0" (the count is dropped when 0); trivial.
  - Rules in the empty state offer "[ new entry ]" exactly as the spec (plan/rules--empty); consider that "+ new rule" in the head is the same action twice until T-LU23.
  - Checked OK: hero text and figures equal the service value, light and dark balanced, no-match state with "clear filters", tab bar on /plan, year, forecast, analytics at all widths, 375 stacked rows (title, amount, ⋮, chip, next date) and 44px targets.
VERDICT: RETURN
