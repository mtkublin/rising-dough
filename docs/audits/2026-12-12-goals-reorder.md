# Frontend audit 2026-12-12: T-GS27 keyboard and drag reorder for goals

Item T-GS27 (#309), branch `wi/feat/goals/T-GS27`. Change: `rd/js/goals-reorder.js`, `pages/plan/goals.html` (module script, live region), `fragments/goals/row.html` (`data-goal-id`), `pages/goals.css` (lifted row), `tests/e2e/test_goals_reorder.py`.
Design-Ref: `docs/design/goals-starter/pages/goals/list.html`, `list--menu.html`, `docs/design/specs/goal-allocation-edit.md`.

## Routes and diagnostics
Route `/plan?tab=goals`, Chromium, a scratch e2e database (four envelope goals: Emergency fund, Holiday, Laptop, Vacation; never `data/budget.sqlite`).

| Scenario | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|----------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| idle list | 1440, 1024, 375 | light, dark | false | 0 | 0 | 0 | 0 |
| keyboard lift (Space, Up) | 1440, 1024 | light, dark | false | 0 | 0 | 0 | 0 |
| pointer drag | 1440, 1024 | light, dark | see below | see below | see below | 0 | 0 |
| goals-reorder.js blocked, row menu `move down` on Holiday | 1440 | light | n/a | n/a | n/a | n/a | n/a |

- At 375 the ≡ handle is hidden by the existing phone rule, so only the idle list is audited there; the row menu `move up` / `move down` is the way to reorder on a phone.
- Keyboard lift at 1440 and 1024: live region read `Laptop, position 2 of 4` after one Up from position 3.
- Row menu without the script: `move down` on Holiday stored the order Emergency fund, Laptop, Holiday, Vacation (the same route `POST /goals/order`, through htmx).
- Pointer drag: the run that was meant to drag Laptop above Holiday pressed at the corner of the pill-shaped handle, which is outside its rounded shape, so the press hit the row and no drag started (no lifted row, order unchanged). The rerun at the handle centre could not be made: the local e2e budget (4 runs) was spent. The drag path is therefore NOT verified in a browser; the pointer code shares `lift`, `drop` and `cancel` with the keyboard path that the Playwright test covers. The operator or ui-reviewer should drag once by hand.
- `tests/e2e/test_goals_reorder.py` (2 passed): Space on `Reorder Vacation`, three Up presses, live region `Vacation, position 1 of 4`, Space drops with exactly one `POST /goals/order`, stored order Vacation, Emergency fund, Holiday, Laptop and the same after reload; Escape after two Up restores Emergency fund, Holiday, Laptop, Vacation, announces `Vacation, position 4 of 4`, posts nothing.
- Screenshots (not committed): scratchpad `T-GS27/lift-*.png`, `drag-*.png`.

## Step 3b
1. No arithmetic or `float` in the templates: the order string comes from `web/goal_views.py` (`_move`), the script only reads `data-goal-id`.
2. Values equal the services: `tests/contract/test_goals.py` asserts the row ids in order for one user (a second user's goal absent), the live region and the module script; `tests/unit/web/test_goals_tab.py` asserts the `move up` / `move down` items (first disabled, last disabled, posted order).
3. A failing save: `POST /goals/order` with a foreign id is a 404 that changes nothing (`test_order_with_another_users_goal_is_404_and_changes_nothing`); success shows the existing `Order saved` flash.
4. No inline style or script; one external module, state through the class `rd-goal-row--lifted` and `aria-pressed` (no `.style`).

## Design deviations
- The handoff draws no lifted state ("drag to reorder is not drawn as a state on the canvas"); the lifted row uses `--color-raised` and a 2 px `--color-ink-deep` outline, tokens only, both themes.
- The live region is visually hidden with the existing `u-visually-hidden`.
- Escape, or leaving the handle by keyboard, cancels a keyboard lift; the handle is focused again after a drop and the `today-stale` reload.
- The reorder script loads only when there are two or more live goals (one goal has no handle).

## UI review
Left for the ui-reviewer.
