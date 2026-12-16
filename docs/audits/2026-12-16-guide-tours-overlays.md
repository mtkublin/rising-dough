# Visual audit: overlay tours (#599)

Skill run at 9f4f1539 on a scratch DB (demo copy): starter drawer, paid-by picker (rest and empty state), new entry, send feedback, each x 1440/1200/1199/1024/375 x light/dark; page tour on `/today` and `/ledger?view=upcoming` after the feedback dialog was opened and closed. Five signals 0 on all 290 captures: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0.

Holds: tour entry visible, clear of the close button, inside the viewport; card in the open dialog; spotlight inside the dialog; seen row and `guide_tour_seen` audit row written on `got it`; dialog usable; reopening works; page tour has no dialog badges or holes.

Findings (blocking, sent back):
- After `got it` the spotlight dim stays over the dialog until it closes (all four overlays, all widths).
- The card covers part of the focused slot: below 1200 px on lines starter 3-4, new-entry 2, paid-by 2, feedback 3; at 375 also starter 1, paid-by empty line 3.
- new-entry: opening the tour moves the dialog 1 px and the amount slot 2 px (all widths).
- Starter drawer: badge 1 is clipped at the top edge once line 1 scrolls its slot to the top (1199, 1024, 375).

Step 3b: no `float`, `/ 100`, `* 100` or `set` in the diff's templates. Forced 404, 409 and 500 on send feedback and new-entry save at 1440 and 375 show a visible error and keep the dialog open. The paid-by link save was not forced (unchanged).

Screenshots: scratchpad `a599/` (`<overlay>-rest|line<n>|gotit__<theme>-<w>.png`, `err-*`).
