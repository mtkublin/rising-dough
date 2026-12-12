# Frontend audit 2026-12-12: T-GS07 accounts set aside for goals

Item T-GS07 (#171), branch `wi/feat/goals/T-GS07`. Change: `/accounts` gains a `SET ASIDE FOR GOALS` column (allocated, free, over by, goal link), an over-allocated panel notice with `release from goals`, the row's `▲ over by` line and `set aside for goals` in the hero note, all only once something is allocated.
Design-Ref: `docs/design/goals-starter/pages/accounts/accounts.html`, `docs/design/goals-starter/pages/accounts/accounts--over-allocated.html`.

## Routes and diagnostics
Route `/accounts` on three scratch seeds built by `tests/visual/handoff_seed.py` (no allocations = `goals-empty`; allocations = base seed; over-allocated = `over-allocated`), frozen day 2026-10-31, Chromium, light and dark:

| Seed | Viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|------|----------|------------------|---------------------|--------------|---------------|-----------------|
| none, allocations, over-allocated | 1440 | false | 0 | 0 | 0 | 0 |
| none, allocations, over-allocated | 1024 | false | 0 | 0 | 0 | 0 |
| none, allocations, over-allocated | 375 | false | 0 | 0 | 0 | 0 |

All 18 runs (3 seeds x 3 viewports x 2 themes) give the same zeros. The accounts table is its own scroll region: with no allocations it fits at every width (1232, 928, 311 px) as before; with allocations it is 1162 px wide inside 928 px at 1024 (sideways scroll inside the region, as the handoff set-aside table at 1120 px), page-level scroll stays false.
Screenshots viewed (over-allocated 1440 light and dark, allocations 1440 light, 1024 light, 375 light, over-allocated 375 light, none 1440): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/T-GS07/final/ and /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/T-GS07/flag/. Checked: column heading, aside cell lines, dash for unallocated assets, blank for the credit card, notice pill with its link, hero sentence, phone rows (aside line under the row meta).

## Findings fixed during the audit
- The service reports `over_allocated_by` for a negative-balance asset with nothing allocated (`over_allocation` is `allocated - balance`); the page showed a false notice for an overdrawn account. `over_allocation` now returns 0 when nothing is allocated (domain and service tests, plus `test_negative_asset_without_allocation_is_not_over_allocated`).
- `release from goals` was unstyled outside `.rd-app--goals`; a `.rd-gnotice .rd-btn--ink` rule in `pages/accounts.css` makes it the filled ink button; column widths are named custom properties.
- Aside track widened to 16rem after the first pass touched the reconcile link.

## Design deviations
- The handoff `rd-gacct` grid markup is not copied: the app keeps its `rd-ledger` table rows and adds one cell, reusing `rd-gacct__aside`, `rd-gover-text`, `rd-gnotice`, `rd-gpanel-top`. Without allocations the markup is unchanged.
- Known handoff flaw at 375 (row menu x varies, credit-card `available ... of` line cut) is not copied: the app's existing row layout is kept.
- Several over-allocated accounts stack one notice each; the handoff shows one.
- Phone hero note keeps `assets ... liabilities ...` only (as before); `set aside for goals` is in the desktop note.
- New CSS in `pages/accounts.css` only: the `rd-ledger--goals` extra track, its min width, and the phone grid area for the cell.

## Step 3b
Templates: no arithmetic, `float`, `/ 100` or `* 100`; every amount is a precomputed `format_figure` string from `accounts_view.goal_aside`, `over_notice` and `accounts_hero`. Rendered figures are asserted equal to the service values in `tests/unit/web/test_accounts_goals.py` (28,000.00 allocated, over by 3,000.00; 1,000.00 allocated, 1,400.00 free in EUR; 20,700.00 allocated, 9,300.00 free; hero 20,700.00; the other user's rows absent). No form, no new `hx-*`, no inline `style` or `<script>`; failing-save checks do not apply (read-only). The row fragment reused after an HTMX save carries the same cell (`row_context`); ids `account-N-aside` are unique (duplicateIds 0).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/accounts/accounts--over-allocated.html,docs/design/goals-starter/pages/accounts/accounts.html
CHECK-UI: PASS (HINT new-property `--ledger-cols` override in pages/accounts.css:113, a page-local track list, not a system token)
ROUTES: /accounts[none, allocations, over-allocated] x 1440/1024/375 x light/dark (18 captures, all signals 0; handoff pages rendered at the same widths and themes). Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev/head/, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev/base/, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev/handoff/
Base UI: /accounts with no allocations is pixel-identical to base 4d5bb79b at all six width/theme pairs.
FINDINGS:
  - RETURN handoff /accounts[over-allocated] @ 1440/1024/375 light+dark: `release from goals` renders as the default outline button; the handoff shows the filled ink primary button (the notice's one action). `.rd-btn--ink` exists only as `.rd-app--goals .rd-btn--ink` and /accounts is not `.rd-app--goals`; not listed as a deviation (over-allocated_1440_light.png vs handoff_accounts--over-allocated_1440_light.png; src/budget_planner/web/templates/pages/accounts/index.html:48, src/budget_planner/web/static/rd/css/pages/goals.css:1399)
SUGGESTIONS:
  - With allocations the account column narrows: the credit-card `available ... of ...` line wraps to 2 lines at 1440 and 3 at 1024 (handoff keeps one line at 1440).
  - At 1024 with allocations, reconcile and the row menu sit off-screen in the scroll region (listed deviation, as in the handoff); a visible scroll cue would help.
  - Track literals `16rem` and `+ 14rem` in pages/accounts.css:113-115 could be named tokens like the other tracks.
VERDICT: RETURN
