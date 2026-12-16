# Visual audit: guide chapter 4, steps 7 to 9 (#347)

Skill run at edb9925e under the heavy lock, scratch DB, guide driven to `entry`, `planned`, `recurring`. Routes: `/ledger`, `/ledger?view=upcoming`, `/plan/rules`, the Ledger page tour from the help menu, x 1440/1024/375 x light/dark. States: ring, dialog line, cancelled, forced 500 on the save, real save then done card with pins (each line focused), planned-tab ring in the dialog, tour line 2 focus and click outside. 162 captures (scratchpad `a347/`).

Diagnostics on all 162 captures: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0 (the 18 forced-500 "Failed to load resource" lines excluded), requestFailures 0.

Step 3b: swap targets unique after each swap; no `float`, `/ 100`, `* 100` in the touched templates; stored and rendered amounts agree (8640 shown 86.40, 18000 shown 180.00, 240000 shown 2,400.00); every forced 500 shows the app alert "Something went wrong on our side. Try again." with the dialog open and the step still `todo`. Planned-tab ring sits inside the dialog, not clipped, readable in both themes.

## Findings (blocking, for the implementer)
- Step 7 done, `/ledger`, all widths: the row's pin 2 badge covers the menu's pin 3 badge; at 1440 and 1024 pin 3 is not readable, at 375 half covered (`a347/s7-focus3__light-1440.png`, `s7-focus3__light-375.png`, `s7-focus3__dark-1024.png`).
- Step 7 done, `actual` tab: pin 1 badge is cut at the top by the tab row (`a347/s7-done__light-1440.png`).
- Step 8 done, `/ledger?view=upcoming`: badges 1 (export) and 6 (type filter) show although the card lists only lines 3 and 4 (`a347/s8-focus3__light-1440.png`); the rule `body:has(.rd-guide-pins) [data-guide-pin]` pins every slot on the page.
- Step 8 done at 375: `promote` is `display: none` (`.rd-ledger--upcoming .rd-up-promote`, app.bundle.css), so line 3 rings nothing (`a347/s8-focus3__light-375.png`).
- Step 9 done: the h1 hugs its text (176 px instead of full width) while pinned; nothing moves (`a347/s9-focus1__light-375.png`). Same accepted rule as #345.

## Notes
- Below 1200 px the dialog line and the "Not saved yet" line sit in the collapsed card; only the pill `guide · n/12` shows over the dialog (by design, MOTION/CONTRACT). The app alert is the visible error there.
- The 500 alert is the app's, not the copy deck's `err.save.alert`, and has no `[ try again ]` button.
- Layout shift vs no guide: none on `/ledger` and `/ledger?view=upcoming`; `/plan/rules` only the h1 width above.
