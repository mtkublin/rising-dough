# Frontend audit: Plan › Rules category colours (T-MT43, issue #539)

Date 2026-12-09. Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a migrated copy of data/demo.sqlite, never data/budget.sqlite).
Screenshots (viewed): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/aud/shots/<light|dark>-<1440|1024|375>-<all|filtered|swap>.png`.

## Change

The Rules page now emits the `data-color-rules` span (inside `#rules-results`, so an HTMX filter swap keeps it) from `PlanRulesView.color_rules`, built with `domain.category_colors.color_rules` over the categories of all the user's rules. Custom hex hues (`data-color="c-<hex>"`) get their CSS.

## Routes and states (each x 1440 / 1024 / 375, light and dark)

/plan/rules (27 live rules; presets such as SALARY, custom hues Fixed Costs #b611e4, Subscriptions #dbb700, Bank Fees #18 #00b7db), /plan/rules?cadence=monthly, and the HTMX cadence select swap (1440 and 1024; the select is behind the filters toggle at 375).

## Diagnostics

All 17 captures: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0.
Step 3b: `#rules-results` matches exactly 1 element on load and after the swap; exactly 1 `data-color-rules` span before and after the swap; the computed `--cat` of every `c-<hex>` chip equals the hex (c-b611e4 -> #b611e4, c-dbb700 -> #dbb700) in both themes and after the swap. Templates touched: fragments/plan/rules-results.html only includes the shared fragment; no arithmetic. No form changed, so no failing-save check.

## Findings

None. Screenshots checked: light-1440-all (purple, yellow and cyan chips beside preset chips), dark-375-all (custom chips coloured in dark, no overflow).

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /plan/rules[default], /plan/rules[?cadence=monthly], /plan/rules[HTMX cadence swap, 375 via the filters toggle], /plan[sibling, chip reference] x 1440/1024/375 x light/dark
Evidence: 24 captures, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uirev/shots/<light|dark>-<1440|1024|375>-<default|monthly|swap|budget>.png`; every capture horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0; `#rules-results` and the `data-color-rules` span each match exactly 1 element before and after the swap. The custom chips c-b611e4, c-dbb700, c-00b7db and c-3f16d4 have the same computed `--cat`, background and text colour on Rules as on Plan › Budget, in each theme (light bg alpha 0.3, dark 0.2).
FINDINGS:
  - none
SUGGESTIONS:
  - `color_rules` covers the categories of the rules only. A formula source category (rules-detail.html:27) that is not itself any rule's category and has a custom hex would still show grey in the expanded detail. Demo data has no such case (all formula sources are rule categories), so this is untested. Consider adding the formula source ids (plan_rules_data.py:210).
  - Dark theme: deep custom hues such as Taxes #3f16d4 give a low-tint chip that reads close to neutral. This is the shared chip owner's behaviour (same on Budget), not this change.
VERDICT: PASS
