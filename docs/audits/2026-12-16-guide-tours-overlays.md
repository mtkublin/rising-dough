# Visual audit: overlay tours (#599), narrow re-sweep

Skill run at 791ea1c0 on a scratch DB (demo copy), after the drawer pins moved to heading rows and the card-beside-dialog layout moved to 90rem. Scope: starter drawer, feedback and paid-by (rest and empty state) x 1440/1439/1200/1199/1024/375 x light/dark, each line focused (spotlight drawn before the check), `got it`, reopen. 252 captures, 1842 checks. Five signals 0 on all captures: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0.

Result: no blocking findings.
- Slot clear of the card on every focused line at every width and theme (0 px overlap), including starter lines 1, 3, 4 at 1199/1024/375, feedback line 3 and paid-by line 2 at 1200 and 1439, paid-by empty line 3 at 1200 and 1439. At 1200-1439 the card sits over the dialog bottom and the hole stays fully visible.
- 1440: card beside the dialog, dialog and slots do not move when the tour opens.
- Drawer pins on headings: badge 1 whole on the name, badges 3 and 4 whole on the section captions, ring hugs the heading, light and dark.
- `got it` closes card and spotlight, seen and audit rows written, reopen works, closing the dialog leaves nothing behind.

Expected, not findings: below 1440 the dialog grows and re-centres once when the tour opens (accepted padding reserve); script rows "rest badge n whole" (starter 4, paid-by 5, feedback 3 at 375) are slots below the fold or in a scroll area at rest, and the same badges are whole when their line is focused; "paid-by line 3 slot" does not exist outside the empty state.

Step 3b: no template change since the last sweep (CSS and JS only); save paths unchanged, forced 404, 409 and 500 on send feedback and new-entry were checked in the first audit.

Screenshots: scratchpad `a599c/` (`<overlay>-rest|line<n>|gotit__<theme>-<w>.png`).
