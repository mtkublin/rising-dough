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
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs: guide card/spotlight from #346, decided)
ROUTES: /plan?tab=budget[ripple], /plan?tab=forecast[ripple], /plan?tab=goals[do, dialog, 500, 422, done], /today[tour, finish, done] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff+UX /plan?tab=budget[ripple] @ 1440, 1024 light, dark: badges 1 and 2 cover the end of "spent" and "committed" ("0.00 spen", "committe"); the board pins the groceries and rent bars and the status header (`ripple-budget-focus1__light-1440.png`, `ripple-budget-focus2__dark-1024.png`; `fragments/plan/budget-hero.html:16`, `guide.css:442`).
  - RETURN handoff /plan?tab=goals[do] @ all widths and themes: no ring on `[ new goal ]`. `pages/goals.css:91` `box-shadow: none` (pages layer) beats `.rd-guide-ring--filled` (`guide.css:134`) (`goal-rest__dark-375.png`, `goal-rest__light-1440.png`).
  - RETURN handoff step 10: PR #734 `## Design deviations` has no #348 entry. Missing: pins on the hero, generalised Spent, Committed and tooth lines, the forecast line above the pins (the board puts it last), and the brief's decided items (`web/guide_copy.py:148`, `:392`).
SUGGESTIONS:
  - Step 11 header reads "see the ripple" as on the board; a chapter name of its own would read better.
VERDICT: RETURN

## Re-check (a65da895)
Same scratch DB; step 10 and 11 x 1440/1024/375 x light/dark (96 captures), `/today` 1440 and 375 light, forecast ripple; screenshots `a348b/`. Diagnostics all 0 (12 console entries are the forced 500 and 422).
- Step 10: badges 1 and 2 clear of "spent" and "committed" at rest and on each focused line, all widths and themes (`a348b/ripple-budget-focus1__light-1440.png`, `ripple-budget-focus2__dark-1024.png`, `ripple-budget-focus2__light-375.png`). Slot 1 has no box at 375, as decided.
- Hero without a tour: hero, note and every other box are unchanged; each stat span is 12 px wider. Visible: the gap before the " · " after "spent" and "committed" is 12 px larger (`a348b/hero-compare.png`, top new, bottom old). Tour vs none: only the two span boxes differ (inline-block 20 px vs 17 px, from #346's slot rule); no sibling moves.
- Step 11: `[ new goal ]` ring visible at all widths and themes (`goal-rest__light-1440.png`, `goal-rest__dark-375.png`); no-tour primary buttons keep their shadow.
- Today and forecast ripple: 0 on all five diagnostics.
