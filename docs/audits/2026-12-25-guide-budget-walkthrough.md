# Visual audit: budget walkthrough, ring on the set budget row (#782)

Measured with Playwright (Chromium) against the live test server (fresh user with Checking, Salary and Groceries, the guide skipped to step 11), under the orch-feat-guide-rework heavy lock. Design-Ref: `docs/design/specs/guide-rework.md` D5 and D10, boards `pages/steps/11-budget.html`, `11-budget--dialog.html`, `11-budget-done.html`. Screenshots in the session scratchpad `a782/` (ring, dialog and done at each width and theme).

## Routes and diagnostics
| Route / state | Widths x themes | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /plan?tab=budget, guide on step 11: list open, ring on `set budget` | 1440, 1024, 375 x light, dark | 0 | 0 | 0 | 0 | 0 |
| Same route, set budget dialog open (default scope preselected) | 1440, 1024, 375 x light, dark | 0 | 0 | 0 | 0 | 0 |
| Same route after saving 200.00: hero `200.00 budgeted`, row `left 200.00`, three slots | 1440, 1024, 375 x light, dark | 0 | 0 | 0 | 0 | 0 |

## Behaviour
- The disclosure opens while the guide is on the budget step and the ring sits on the focus row's `set budget` button, not on the summary line (#779 review finding 1). Measured ring box against the card: 1440 ring bottom 506 over card top 530, 1024 506 over 530, 375 614 over 666. The row is clear of the card at every width (finding 2).
- Without the guide the list stays closed and the summary carries the key as before.
- With the dialog open the ring stays on the button behind it; the dialog ring is the card's (#778).
- Saving 200.00 as the default shows the row bar, `0.00 / 200.00`, `left 200.00`; the period, bar and menu slots appear.

## Step 3b
- Templates: no arithmetic, `float` or `/ 100` added; the new `guided` flag is a plain bool from `plan_data.budget_view_for`.
- Rendered numbers equal the service: row and hero figures come from `MonthSummary`; contract test `tests/contract/test_guide_budget_walkthrough.py` asserts 200.00 saved as 20000 minor units, `80.00 / 200.00`, `left 120.00`, `200.00 budgeted · 80.00 spent`.
- A failing save keeps the dialog's own 422 error path (unchanged).

## Findings
- None blocking. The first captures were taken during the card's fade-in.

## Design deviations
1. Step 11 `set budget` sits under the spotlight dim (period point on the card, `guide_copy.py:320`): owned by #799 (card copy and points after #778), which drops the period point or cuts a hole.
2. Step 12 ⋮ and `edit budget` points with the menu open (D10): owned by #778 if it shows them there, else #799. On #778 the step 12 card (`guide_copy.py:356-362`) names the ⋮ menu and `edit budget` in its text and has the optional task `change one month` (`guide_copy_steps.py:77`, `guide_view.py:171-173`), but no ⋮ and `edit budget` points with the menu open, so #799 owns them.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS
ROUTES: /plan?tab=budget[step 11 ring, set budget dialog, done after 200.00, step 12, row ⋮ menu, edit budget dialog, this month only 150.00, every december 300.00, no guide], /plan?tab=year[override marks] x 1440/1024/375 x light/dark
Reviewed at cb893e9b on a migrated scratch copy of data/demo.sqlite, fresh accounts seeded through the app (Checking, Salary, Groceries with 80.00 spent, Zoo), guide started and skipped to step 11. 96 captures, every diagnostic 0 (horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui782/shots/` (`<width>-<theme>-<state>[--vp].png`; boards `board-11-budget.png`, `board-12-one-month.png`).
- Ring: on Groceries' `set budget` (the only `data-guide-target`, a button), list open; clear of the card at 1440 (ring bottom 506, card top ~530), 1024 (374 / ~398) and 375 (483, peek bar from ~667). Keyboard: Tab reaches it (26 tabs at 1440, 20 at 375). Without the guide the list is closed and the summary carries the key, all widths and themes.
- Dialog: default scope `every month (default)` checked; saving 200.00 shows `80.00 / 200.00`, `left 120.00`, hero `200.00 budgeted · 80.00 spent · 0.00 committed` (375: `0.00 committed`, as base), toast `Groceries budget saved`; done points 1 period, 2 bar, 3 ⋮ on the user's line.
- Scopes: ⋮ `edit budget` opens the dialog with the three scopes; this month only 150.00 marks Plan › Year December `• 150.00` (one-off override); every december 300.00 marks `↻ 300.00` (recurring override).
FINDINGS:
  - RETURN handoff /plan?tab=budget[step 11 ring] @ 1440, 1024, 375 light and dark: `set budget` is not lit (D5; spec acceptance 9 "set budget and the default scope are lit"; board `11-budget.html` draws it lit with no dim). The do card keeps the period point, so the spotlight dims the page at 0.7 with one hole (the period picker, e.g. 1125,176 175x68 at 1440) and the ringed button sits under the dim at every width (button 1136,462-1256,506 at 1440). Not listed as a deviation. (`1440-light-a-ring--vp.png`, `1024-light-a-ring--vp.png`, `375-dark-a-ring--vp.png`; `src/budget_planner/web/guide_copy.py:320` do-state pin, `src/budget_planner/web/static/rd/js/guide-spotlight.js:146` holes only for pin slots). Fix: drop the do-state period point as the board does, or cut a hole for the asked-for control; or list it under Design deviations naming the owning issue.
  - RETURN handoff /plan?tab=budget[step 12] @ 1440, 1024, 375 light and dark: board `12-one-month.html` (D10) opens the row ⋮ menu with point 1 on ⋮ and point 2 on `edit budget`, plus the optional task `change one month`; the app shows the card text only: no points, no ring, menu not opened, no task, and at 1024 the card sits under the open menu (card not placed clear of it). Not listed as a deviation. (`1440-light-d-step12--vp.png`, `1024-dark-e2-rowmenu--vp.png`, `375-dark-e2-rowmenu--vp.png`). Fix: build it, or list it under Design deviations with the follow-up issue that owns it (#778 / #799 if they do).
SUGGESTIONS:
  - Done state, all widths: badge 3 sits on the ⋮ button and hides most of the glyph (`1440-light-c-done--vp.png`, `375-dark-c-done.png`); badge geometry is #783.
  - Card copy is the pre-v5 interim text (step 11 body and done, step 12 body); the approved wording (04-wording-proposal v5) lands with #785 / #799.
  - `guided` is also true on step 12 (`plan_data.py:141`, facts for budget and one_month), so Zoo's `set budget` carries `data-guide-target` there; inert today (step 12 has no ring), but limiting it to the budget step avoids a stray ring later.
  - Below 1200 px the set budget dialog shows no guide strip (D4); the pill moves to the hero. D4 belongs to #780.
VERDICT: RETURN
