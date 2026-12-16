# Visual re-sweep: guide steps 10 to 12 (#348)

At f433b270 (includes #347 812ad286) on a scratch copy of `data/demo.sqlite`. Routes x 1440/1024/375 x light/dark (186 captures, 386 checks): `/plan?tab=budget` (step 10, pins 1-3), `/plan?tab=forecast` (ring, step recorded on open, 2 pins), `/plan?tab=year` (one slot 1), `/plan?tab=goals` (step 11, create, allocate), `/today` (step 12, 6 slots with Levi, 5 without), finish summary, `done` to `/today`. Screenshots: scratchpad `a348/`.

| Diagnostic | Count |
|------------|-------|
| horizontalScroll | 0 |
| overflowingElements | 0 |
| duplicateIds | 0 |
| consoleErrors | 0 (12 are the forced 500 on goal create and the 422 over-free allocate, as intended) |
| requestFailures | 0 |

## Step 3b
- No `float`, `/ 100`, `* 100` or `set` in the added template lines; hx-targets match one element before and after swaps.
- Amounts equal the DB: goal done body 1,234.56 = allocation 123456; budget hero equals its parts.
- Forced 500 on goal create: card line and flash say it was not saved, no row. Over-free allocate: visible warning, no row.
- No layout shift vs no-tour on budget, forecast and Today. Year page has one slot 1. Forecast open writes the step. `done` returns to `/today` with no card.

## Re-sweep result
- Today heading slots (Levi 4, Goals, Upcoming 6 or 5) sit above the card at 375 and 1024; badges whole (`a348/today-focus6__light-375-levi.png`, `today-focus4__dark-375-levi.png`).
- No stray badges: goal step at rest and finish summary show none.
- Budget line 1 "Spent" has no slot at 375 (span hidden below md): decided, the only "bad" check (2 of 386, light and dark).
- No open findings.

## UI review
Separate ui-reviewer pass.
