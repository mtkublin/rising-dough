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
Round 2 on b3cb3530.
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/goals/list.html
CHECK-UI: PASS
ROUTES: /plan?tab=goals[idle, keyboard lift/drop/Escape/Tab away, pointer drag, touch drag, row menu move] x 1440/1024/375 x light/dark (scratch copy of data/demo.sqlite)
Round 1 verified pointer drag (mouse at 1440, touch at 1024): one `POST /goals/order` per drop, the order holds after reload. It also verified keyboard lift, the live region (`Vacation, position 1 of 4`), Escape (restores the order, posts nothing, refocuses the handle), and the row menu `move up` / `move down` (first and last disabled). No row had scroll, overflow, duplicate ids, console errors or failed requests. 375 has no handle (phone rule); the menu reorders there.
FINDINGS:
  - Closed (round 1 RETURN, UX focus after a drop): keyboard and pointer drops at 1440, light and dark, leave focus on the dropped goal's handle at 400, 1000 and 2500 ms, with one POST each (goals-reorder.js `htmx:afterSettle` on #main).
  - Closed (round 1 RETURN, design system, lifted row in dark): `--color-ground` fill and a `--color-ink` outline at `--border-width-strong` are clearly visible and differ from the `--color-raised` hover in both themes at 1440 and 1024 (shots2/lifted-vs-hover-{1440,1024}-{light,dark}.png, drag-lifted-1440-dark.png).
SUGGESTIONS:
  - The handle's round focus ring overlaps the lifted row's inset outline at the left edge.
  - During a pointer drag, the focus ring stays on the previously focused handle (pointerdown prevents focus), which shows two highlighted rows at once (drag-lifted-1440-dark.png).
VERDICT: PASS
