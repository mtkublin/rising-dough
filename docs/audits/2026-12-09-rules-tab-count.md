# Frontend audit: Plan tab strip without the rule count (T-MT44, issue #540)

Date 2026-12-09. Branch wi/fix/post-340/T-MT44. Skill: frontend-visual-audit (Playwright Chromium against uvicorn on a migrated copy of data/demo.sqlite in the scratchpad, never data/budget.sqlite).
Screenshots (viewed 1024 light and 375 dark): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/mt44/au/<light|dark>-<1440|1024|375>-<route>.png`.

## Routes and states

`/plan/rules`, `/plan?tab=budget`, `/plan?tab=year`, `/plan?tab=forecast`, `/plan?tab=analytics` x 1440 / 1024 / 375 x light and dark = 30 captures. The Rules tab label is now "rules" (was "rules N"); no form changed.

## Diagnostics (all 30 captures)

horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. The tab strip text on every capture is exactly `budget, year, rules, forecast, analytics`. The Rules hero still reads "27 rules" (demo data).

## Step 3b

- Template: `_tabs.html` and `rules.html` lost the `rules_count` reference; no arithmetic, float or set blocks.
- Rendered = service: hero "27 rules" unchanged; the tab no longer carries a count.
- HTMX: no swap target touched.

## Findings

None blocking. 375: the tab strip scrolls horizontally inside its own container as before (analytics tab off-screen, `data-scroll-current` keeps the current tab visible).

## Design deviations

None: removal of a number from a label; no new design.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /plan/rules[default], /plan?tab=budget, /plan?tab=year, /plan?tab=forecast, /plan?tab=analytics (tab strip, Tab-key focus) x 1440/1024/375 x light/dark
Evidence: 30 captures plus tab-strip crops in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir44/shots/` (migrated copy of data/demo.sqlite). All rows: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. Tab labels read exactly budget, year, rules, forecast, analytics; aria-current on the open tab; every tab 44px high; Rules hero still says "27 rules". Tab order runs budget to analytics with a 2px focus ring in both themes.
FINDINGS:
  - none
SUGGESTIONS:
  - none: the strip now matches its siblings (no other tab carries a count) and the count stays in the Rules hero.
VERDICT: PASS
