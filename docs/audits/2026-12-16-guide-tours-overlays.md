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

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs are guide package pieces from earlier items)
ROUTES: starter drawer, paid-by[rest, empty], new entry, send feedback [open, rest, line n, got it] x 1440/1024/375 x light/dark (auditor shots `a599/`, `a599c/`; new entry re-rendered at db6ee700, `r599/`)
FINDINGS:
  - Decided, not findings: PR #734 "#599 overlay tours" and "All page tours" deviations. Amount focus underline looks as before.
  - RETURN handoff new-entry[tour] @ 1440/1024/375 light+dark: badge 1 is cut to a sliver by the tab row's own `overflow-x: auto` (`r599/ne-tour__light-1440.png`, `templates/pages/entries/new-entry.html:14`, `components/segmented.css:57`).
  - RETURN UX paid-by[tour] @ 1440 light: the Ledger's own badges 1-6 show beside the dialog's 1-3, so two badges read "1". The spotlight is scoped to `dialog[open]` but the badges are not (`a599c/paid-by-line1__light-1440.png`, `components/guide.css:455`).
  - RETURN handoff new-entry[tour]: the Direction line reads "The category sets it: expense, income, …" where the board has "Expense, income, …". This is not a listed deviation. Revert it, or list it with a reason (`web/guide_copy.py:563`).
SUGGESTIONS:
  - From 1200 to 1439 px, paid-by[empty] line 3 scrolls the dialog header (title, tour, close) out of view.
VERDICT: RETURN
