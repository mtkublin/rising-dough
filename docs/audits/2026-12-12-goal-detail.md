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
- The board's twelve-pixel base cap under each bar is left out; bars are plain rounded rectangles.
- Reached envelope reads `Reached.` under the stats (the board says "seven months early", which needs wording per case).
- Behind envelope with a pace reads `At ~X a month it lands later.` and the `at your pace` stat shows the estimated month; same facts as the board, simpler sentence.
- The history row menu offers `edit` and `delete` (the board's menu, T-GS05b routes).
- Rate line `at 4.30 today` appears only when the goal currency is the base currency.
- The `.rd-app--goals` class sits on the hero and panel sections (as on the goals tab).

## UI review
Left for the `ui-reviewer`.
