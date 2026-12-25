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
ROUTES: /plan?tab=budget[step 11 ring, set budget dialog, done after 200.00, step 12 in place and reloaded, row ⋮ menu, edit budget dialog, this month only 150.00, every december 300.00, no guide], /plan?tab=year[override marks] x 1440/1024/375 x light/dark
Round 3, reviewed at 8f7507a3 (base feat/guide-rework with #778 merged) on a migrated scratch copy of data/demo.sqlite, fresh accounts seeded through the app (Checking, Salary, Groceries with 80.00 spent, Zoo), guide started and skipped to step 11. 96 captures, every diagnostic 0 (horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ui782r3/shots/` (`<width>-<theme>-<state>[--vp].png`).
- Ring: on Groceries' `set budget` (the only `budget:` target, a button), list open, at every width and theme (1440 ring 1136,462-1256,506, card top 551; 1024 ring bottom 374, card top 419; 375 ring 439-483 above the peek bar). Tab reaches it (26 tabs at 1440 and 1024, 20 at 375). No guide: list closed, summary keyed, all widths and themes.
- Dialog: `every month (default)` checked; 200.00 saves (POST 200): row `80.00 / 200.00`, `left 120.00`, hero `200.00 budgeted · 80.00 spent · 0.00 committed` (375 `0.00 committed`, as base); done points period, bar, ⋮.
- Step 12 reloaded: list closed, summary keyed, Zoo's button carries no target (`plan_data.py:141` limits `guided` to the budget step). #778's card text and the optional `change one month` task show.
- Scopes: ⋮ `edit budget` shows the three scopes, default checked; this month only 150.00 gives row `80.00 / 150.00` and Year December `• 150.00`; every december 300.00 gives `80.00 / 300.00` and `↻ 300.00`.
FINDINGS:
  - Closed (round 2 RETURN 1, handoff step 11): `set budget` under the dim is listed as Design deviation 1, owner #799 (scope add "from the #782 UI review", step 11 period point, guide_copy.py:320). The fix is in guide_copy.py or guide-spotlight.js, outside this item; this item's ring is in place. Accepted.
  - Closed (round 2 RETURN 2, handoff step 12): the ⋮ and `edit budget` points with the menu open (D10) and the card clear of the open menu at 1024 are Design deviation 2, owner #799 (scope add "#782 round 2"). #778 shipped the text and task only. Accepted; still visible in `1024-dark-e2-rowmenu--vp.png`.
SUGGESTIONS:
  - Pressing next from step 11 to step 12 swaps the card only, so the list stays open and Groceries' old button keeps its `data-guide-target` until the next reload or save (`1440-light-d-step12--vp.png`, `375-light-d2-step12-inplace--vp.png`). It has no effect because step 12 has no ring. A reload closes it (`*-d3-step12-reload`).
  - At 1440 and 1024 the step 11 card covers Zoo's `set budget` button (card top 551 over the Zoo row at 1440). This is existing card placement (#783) and not the ringed row.
  - Done state badge 3 still sits on the ⋮ glyph (#783).
  - Deviations 1 and 2 leave step 11's lit target and step 12's points to #799; the release should not ship before #799 merges.
VERDICT: PASS
