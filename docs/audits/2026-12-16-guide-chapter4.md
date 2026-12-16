# Visual audit: guide chapter 4, steps 7 to 9 (#347), re-sweep at 9e2e3880

Skill run under the heavy lock, scratch DB, guide driven to `entry`, `planned`, `recurring`. Routes: `/ledger`, `/ledger?view=upcoming`, `/plan/rules`, the Ledger page tour and the Upcoming page tour (seeded overdue, today, rule and later rows), x 1440/1024/375 x light/dark. States: ring, dialog line, cancelled, forced 500 on the save, real save then done card with pins (each line focused), planned-tab ring, tour line 2 focus and click outside. 210 captures (scratchpad `a347b/`, e.g. `s7-focus3__light-1440.png`, `tour-upcoming__light-1440.png`).

Diagnostics on all 210 captures: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0 (forced-500 "Failed to load resource" lines excluded), requestFailures 0.

Step 3b: swap targets unique after each swap; no `float`, `/ 100`, `* 100` in the touched templates; stored and rendered amounts agree (8640 shown 86.40, 18000 shown 180.00, 240000 shown 2,400.00); each forced 500 shows the app alert with the dialog open and the step still `todo`.

## Previous findings, re-checked
- Ledger step 7: pin 2 on the description cell no longer touches pin 3 at 1440 and 1024 (fixed). Pin 1 on the `actual` tab is whole, no shift (fixed). Step 8 on Upcoming badges only 3 and 4 (fixed); Upcoming tour badges every slot present in the DOM (5 needs a formula/override row, none in the scratch data).
- Accepted: promote hidden at 375; `/plan/rules` h1 hugs its text while pinned; below 1200 px the dialog and "Not saved yet" lines sit in the collapsed card (app alert is the visible error).

## Findings (new)
- `/ledger` step 7 done and Ledger page tour line 2 (re-checked at a77c6304, 1440/1024/375 light/dark, 78 captures, scratchpad `a347b/`, e.g. `s7-focus2__light-1024.png`, `s7-focus2__dark-375.png`, `tour-ledger-focus2__light-1440.png`): FIXED. Slot 2 is `span.rd-row__title` with a non-zero box at every width (606x20, 416x20, 172x20); the ring hugs the title; badge 2 is whole and clear of badge 3 (menu) at 1440 and 1024 (at 375 they are separate; badge 2 sits close to the amount); click outside clears the ring. Long title (a 100-char description) wraps the same with and without the tour (title box 606x40 / 416x40 / 172x120, main height equal; only the page's scroll height differs by the in-flow card). Diagnostics on the 78 captures: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0 (forced-500 lines excluded), requestFailures 0. The dialog and failed lines below 1200 px stay in the collapsed card (accepted above).
- `/ledger?view=upcoming` step 8, 1440: badge 3 sits on the end of the "promote" label and the ring of 3 touches the ring of 4 (`a347b/s8-focus3__light-1440.png`). Minor.
- Upcoming page tour, 1440 (also 1024): the tour card covers the right part of the period bar, so badge 1 is not visible (`a347b/tour-upcoming__light-1440.png`). At 375 slots 3 (promote) and 6 (type, inside collapsed filters) are absent, like the accepted promote case.
