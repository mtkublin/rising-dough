# Visual audit: guide steps 10 to 12 (#348)

At b52680cc on a scratch copy of `data/demo.sqlite`. Routes x 1440/1024/375 x light/dark (186 captures, 366 checks): `/plan?tab=budget` (step 10 ripple pins 1-3), `/plan?tab=forecast` (ring, step recorded on open, 2 pins), `/plan?tab=year` (one slot 1), `/plan?tab=goals` (step 11, goal create, allocate), `/today` (step 12, 6 slots with Levi, 5 without), finish summary via POST `/guide/finish`, `done` back to `/today`. Screenshots: scratchpad `a348/`.

| Diagnostic | Count |
|------------|-------|
| horizontalScroll | 0 |
| overflowingElements | 0 |
| duplicateIds | 0 |
| consoleErrors | 0 (12 are the forced 500 on goal create and the 422 over-free allocate, as intended) |
| requestFailures | 0 |

## Step 3b
- No `float`, `/ 100`, `* 100` or `set` in the added template lines.
- hx-targets match one element on every page, before and after the swaps.
- Budget hero: 3,046.73 left = 5,721.57 budgeted - 0.00 spent - 2,674.84 committed. Goal done body "1,234.56 of Savings now belongs to the Emergency fund" = DB allocation 123456 on Savings. Summary rows equal the data.
- Forced 500 on goal create: card line and flash say it was not saved, no goal row. Allocating more than the account has free: visible warning, no row.
- No layout shift: budget, forecast and Today geometry equal the no-tour page (visible boxes). Year page has exactly one slot 1. Forecast open writes the step done. `done` returns to `/today` with no card.

## Findings
- `/plan?tab=budget` @ 375, light/dark: line 1 "Spent" has no slot, the spent span is hidden below md (`a348/ripple-budget-focus1__light-375.png`, `fragments/plan/budget-hero.html`).
- `/today` @ 1440/1024/375: Upcoming (6, or 5 without Levi) and Levi (4 at 1024/375) are taller than the viewport; scrolled in, their badge sits at y=-12 and is half cut (`a348/today-focus6__light-375-levi.png`, `today-focus4__light-375-levi.png`); the card also covers part of the slot at 375.
- Stray badges (goal step 4, 5 or 1-3 at rest; finish summary 1-6) with no matching card line: fixed upstream in #347 9e2e3880, not a #348 finding.

## UI review
Not run here (separate ui-reviewer pass).
