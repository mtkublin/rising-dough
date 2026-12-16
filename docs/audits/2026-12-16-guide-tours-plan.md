# Visual audit: Plan and goals tours (#351)

Re-sweep at 9aae3e33 (#350 merged in), scratch DB copy of demo, `/plan?tab=year`, `/plan?tab=analytics&year=2026&month=11`, `/plan?tab=goals`, `/goals/2`, `/goals/3` at 1440, 1024, 375, light and dark (30 runs, 228 captures, 978 checks, 0 failing). Diagnostics over all rows: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Step 3b: hx-target selectors unique before and after the tour; rendered main text equals the parent commit without a tour (numbers unchanged); no arithmetic added; tour does not write guide_state, guide_steps or audit rows.

Fixed and verified since the first sweep: `done` on goal detail returns to the exact page (path and query; analytics keeps year and month), no 404; each focused line (126 with a visible slot, focused from the top of the page without manual scrolling) is fully visible, clear of the card or sheet, header and tab bar, and the spotlight hugs the slot (+12 px). No slot is unable to clear. 12 focus cases have no slot by design (`/goals/3`, a net-worth goal, lines 2 and 4). Badges are whole (not clipped by any scroll or overflow ancestor) in all 138 checks. No layout shift against the no-tour baseline.

Findings: none blocking. Minor: on `/plan?tab=goals` at 375 the badge 3 (menu) overlaps badge 2 (card) in the card's top-right corner (`a351/goals-focus3__dark-375.png`); both stay readable. Screenshots in scratchpad `a351/` (rest, help menu and every focused line per route, viewport and theme), viewed: goals, analytics, goal detail at 375 and 1440.

## UI review
