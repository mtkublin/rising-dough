# Frontend audit 2026-12-12: T-GS06d goal detail page

Item T-GS06d (#281), branch `wi/feat/goals/T-GS06d`. Change: `pages/goals/detail.html`, `fragments/goals/detail-*.html`, `fragments/charts/goal-networth.html`, `web/goal_views.py` (new `goal_detail_page` and helpers), `web/goal_charts.py` (net-worth bars), `services/goal_views.py` (history entries with the base equivalent, account names and rate, forecast months, net-worth pace), the `GET /goals/{id}` route.
Design-Ref: `docs/design/goals-starter/pages/goals/detail--envelope.html`, `detail--networth.html`, `detail--behind.html`, `detail--no-deadline.html`.

## Routes and diagnostics
Route `/goals/<id>`, Chromium, one logged-in context per theme, scratch copies of `data/demo.sqlite`: `seed` (goals 1 Emergency fund, 2 Vacation, 3 100k net worth, 4 New laptop) and `multi` (Vacation with a second EUR account `Revolut` at the cached rate 4.30, a release and six events).

| Scenario | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|----------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| seed 1-4, multi 2 | 1440 | light, dark | false | 0 | 0 | 0 | 0 |
| seed 1-4, multi 2 | 1024 | light, dark | false | 0 | 0 | 0 | 0 |
| seed 1-4, multi 2 | 375 | light, dark | false | 0 | 0 | 0 | 0 |

30 runs, all clean. Tables and the history scroll sideways inside their `.rd-scroll` region at 375 (as on the handoff), never the page.
Screenshots viewed: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/T-GS06d/shots/ (seed-3 light 1440, seed-3 dark 375, multi-2 dark 1440, seed-1 light 375). Checked: hero label, pill, figure and note; action row; held-in table with the converted `≈ 4,300.00 / at 4.30 today` row and total; progress bar and stats; history newest first with signed amounts; net-worth bars, dashed target line, projected note and the "at the deadline" block; both themes from tokens.

## Step 3b
1. Swap targets: one refetch span (`hx-target="#main"`, `hx-select="#main"`, event `today-stale`, emitted by every goal write); dialog links and row-menu edit target `#modal-root`; ids unique.
2. Failing saves: the page has no form; allocate, release, edit and delete are the dialogs and row-menu posts of T-GS05b/e/f, covered by their contract tests.
3. No arithmetic, `float`, `set` or currency literals in the templates (G9 green); every string and the SVG coordinates are built in `web/goal_views.py` and `web/goal_charts.py`.
4. Amounts through `domain.money.format_figure` (goal and account currency); hero through `money_num` and `hero_fit`.
5. Values equal the services, asserted in `tests/unit/web/test_goal_detail.py`: Vacation `HELD IN · 2 ACCOUNTS`, Revolut `1,000.00 EUR ≈ 4,300.00 at 4.30 today`, total `9,300.00`; history `+400.00 EUR ≈ 1,720.00`, release `−500.00`; Emergency fund `~4,166.67 a month` and the estimate sentence; laptop `Save about 1,475.76 a month to make it by 28 feb.`; net-worth chart aria label and target line (y 42.000); another user's goal is the 404 page.
6. `today-stale` has the emitter (goal writes) and this listener.
7. Scratch data only.

## Design deviations
- No past-month bars in the net-worth chart: the app keeps no net-worth history, so it draws "now" and the forecast months to the deadline (the board shows five past months).
- The history row menu offers `edit` and `delete` (the board's menu, T-GS05b routes).
- Rate line `at 4.30 today` appears only when the goal currency is the base currency.
- The `.rd-app--goals` class sits on the hero and panel sections (as on the goals tab).

## Round 2 (fixes after the UI review)
- Reached sentence: `Reached, 7 months early.` from the reached month against the deadline month (`domain.goal_projection.months_left`); `after the deadline` and `on time` variants; `Reached.` without a deadline or reached date. Asserted in `tests/unit/web/test_goal_detail.py`.
- Behind sentence: `At ~400.00 a month it lands around november.` from the same estimate as the `at your pace` stat (`about nov 2027`).
- Net-worth chart: 48 px pill bars on a 60 px pitch with the 12 px base cap (as the board); the 375 view shows all six bars including the deadline bar and its label (the svg scrolls inside the labelled region when wider than the screen). Geometry asserted exactly.
- Sweep re-run for /goals/2, /goals/3, /goals/4 at 1440/1024/375 in both themes: 18 runs, horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Screenshots in the same shots folder (seed-3 dark 375 viewed).

## UI review
LAYERS design-system=on base-ui=on handoff=docs/design/goals-starter/pages/goals/detail--behind.html,detail--envelope.html,detail--networth.html,detail--no-deadline.html
CHECK-UI: PASS (HINT new-template x6, covered by the handoff)
ROUTES: /goals/1[no deadline], /goals/2[reached, 2 accounts incl. EUR, row menu], /goals/3[net worth], /goals/4[behind], /goals/99[other user: 404] x 1440/1024/375 x light/dark
Diagnostics: 0 horizontal scroll, overflow, duplicate ids, console errors, request failures; Tab order back, actions, scroll regions, row menus. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev-GS06d/shots/ (boards rendered beside them).
FINDINGS:
  - RETURN handoff /goals/2[reached] @ all widths, both themes: sentence is `Reached.`; the board says `Reached, seven months early.` and first_reached_at plus deadline give the count (here six). (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev-GS06d/shots/multi-2-light-1440.png, src/budget_planner/web/goal_views.py:510)
  - RETURN handoff /goals/4[behind] @ all widths, both themes: `At ~400.00 a month it lands later.`; the board names the month (`lands around october.`) and pace_eta is already shown as `about dec 2027`. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev-GS06d/shots/seed-4-light-1440.png, src/budget_planner/web/goal_views.py:503)
  - RETURN handoff /goals/3[net worth] @ 1440/1024/375, both themes: bars stretch to the slot (about 110 px boxes, radius capped at 24) where the board draws narrow pill bars; not listed as a deviation. At 375 only three bars fit and the deadline bar and its label are off screen. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev-GS06d/shots/seed-3-light-1440.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev-GS06d/shots/seed-3-dark-375.png, src/budget_planner/web/goal_charts.py:70, :84)
Accepted deviations: no past-month bars (no net-worth history), rate line only for base-currency goals, edit/delete history menu, `.rd-app--goals` on the sections.
SUGGESTIONS:
  - Restore the bars' base cap once the width matches the board.
  - `PLN projected` sits beside the figure at 1440 (board: below it).
  - `open the full forecast` is 20 px tall at 375 (same as the board).
VERDICT: RETURN
