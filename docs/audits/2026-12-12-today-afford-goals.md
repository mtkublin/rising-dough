# Frontend audit 2026-12-12: T-GS08b Today afford warns when it dips into goals

Item T-GS08b (#285), branch `wi/feat/goals/T-GS08b`. Change: `fragments/today/afford-result.html` (goals line), `today_data.py` (`AffordView.goals_warning`), `rd/css/pages/today.css` (`.rd-afford__warn`), `docs/design/README.md` deviation 2. The figure comes from `services.today.afford` (`from_goals_minor`, T-GS04d).
Design-Ref: `docs/design/goals-starter/pages/today/today--afford-goals.html`.

## Routes and diagnostics
Route `/today?amount=...` on the handoff visual seed (scratch DB), Chromium, light and dark: state `below` (100.00, within free) and state `above` (100,000.00).

| State | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|-------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| below, above | 1440, 1024, 375 | light, dark | false | 0 | 0 | 0 | 0 |

Screenshots viewed (above dark 1440, above light 375): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/T-GS08b/out/. Below: only the per-day line. Above: the red over line, then `▲ Over the budget by 99,012.07, and it would dip into 81,383.56 set aside for goals.` on its own line in ink.

## Step 3b
- Rendered numbers equal the service values: `tests/unit/web/test_today_afford_goals.py` asserts `383.47` (= 12,583.66 minus the free 12,200.19) and the over amount against `services.today.afford`; no line at or below the free balance; 422 for invalid input keeps `#afford-error` and no goals line; a second user's allocations do not move X.
- No arithmetic, `float` or `set` in the template; the sentence is built in `today_data._goals_warning` with `format_figure`. No inline `style` or `<script>` in the output (0 found).
- Swap target unchanged (`#afford-result`); the line sits inside the output, `id="afford-warn"` once (duplicateIds 0). Every failing input still shows `#afford-error` (T-UR103); no new save.

## Design deviations
- The board draws the warning as a `p` under the row; here it is a block `span` inside the `output` (the swap target, so the line refreshes with the result and is announced by its live region). One new rule `.rd-afford__warn { display: block }` in `pages/today.css`.
- When the amount is above the free balance but still within the budget, the line reads `This is more than your free balance: it would dip into X set aside for goals.` (the board draws only the over-budget case); listed in `docs/design/README.md` deviation 2.
- The per-day line keeps the app wording (`per day becomes … · N over`), not the board's `→ per day becomes … (↓ …)`.
- The input has no `aria-describedby` for the line: the field is not part of the swap and the line is inside the live output.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/today/today--afford-goals.html
CHECK-UI: PASS
ROUTES: /today[afford below free, above free within budget, above budget, invalid] x 1440/1024/375 x light/dark
Scratch: handoff seed (frozen server); below with free 18,616.44, the other states after allocating all but 85.94 to a goal. 0 on all five signals in every capture. Below: no line. Within (800.00): `This is more than your free balance: it would dip into 714.06 ...`. Above (5,000.00): red per-day line, then `Over the budget by 4,012.07, and it would dip into 4,914.06 ...`. Line is `rd-gwarn` 13/20 px in ink, legible in both themes, wraps cleanly at 375; `1.2.3` keeps `#afford-error` with no goals line. Shots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uir/out/, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uir/out-below/ (`*_panel.png`).
Deviations: all four keep the board's intent (same sentence, figure and place under the result; announced by the live output).
FINDINGS:
  - none
SUGGESTIONS:
  - Above budget the over amount is said twice (`· 4,012.07 over` and `Over the budget by 4,012.07`), a side effect of keeping the app per-day wording; ask the designer whether to drop one (above_1440_light_panel.png).
  - The `today/today` board shows `Fits the budget. Goals stay untouched.` below the free balance; the app shows nothing (the issue's AC); candidate follow-up.
VERDICT: PASS
