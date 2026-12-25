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
- None.
