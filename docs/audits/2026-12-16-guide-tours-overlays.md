# Visual audit: overlay tours (#599), re-sweep

Skill run at 815af634 on a scratch DB (demo copy): starter drawer, paid-by picker (rest and empty state), new entry, send feedback, each x 1440/1200/1199/1024/375 x light/dark, each line focused by keyboard, `got it`, reopen; page tour on `/today` and `/ledger?view=upcoming`. Five signals 0 on all 270 captures: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0.

Fixes verified:
- `got it` tears the spotlight down, all overlays and widths; seen row and `guide_tour_seen` audit row written; reopen works; closing the dialog leaves no card or spotlight.
- Dialog padding at <1200 (accepted): the dialog grows and re-centres once when the tour opens (new-entry, paid-by, feedback at 375, new-entry at 1199/1024); 1440 and 1200 unchanged, nothing else moves.
- New-entry amount focus underline: same look as before in light and dark (screenshots compared with the earlier run, underline 1 px lower only because the dialog is 2 px shorter); feedback, paid-by and starter dialogs unchanged.
- Starter drawer badge 1 whole (not clipped) at 1199, 1024, 375.

Findings (minor, not blocking by diagnostics):
- Starter drawer <1200, lines 1 and 3: the card still covers the lower 30-60 px of the tall slot (the drawer does not get the padding reserve; line 3's slot is 468 px and cannot clear a 388 px card at 768 px height). Ring and slot top stay visible.
- 1200 px: feedback line 3 and paid-by line 2 (and paid-by empty line 3): the card, placed over the dialog's left edge, covers the first ~60 px of the slot (feedback line 3 text start). The reserve rule starts below 1200.

Step 3b: no `float`, `/ 100`, `* 100` or `set` in the template diff (CSS and JS only changed since the first audit). Forced 404, 409 and 500 on send feedback and new-entry save were checked in the first audit (save paths unchanged): visible error, dialog stays open.

Screenshots: scratchpad `a599/` (`<overlay>-open|rest|line<n>|gotit__<theme>-<w>.png`).
