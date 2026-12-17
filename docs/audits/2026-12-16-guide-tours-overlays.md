# Visual audit: overlay tours (#599), re-sweep

Skill re-run at 6ff417b5 on a scratch DB (demo copy) after the breakpoint split, the new-entry pin wrapper and the per-tour badge scope. Routes: starter drawer, paid-by (rest, empty), new entry, send feedback (open, rest, line n, `got it`), page tours `/today` and `/ledger?view=upcoming`, page-guide dialog steps (chapter 2 account, chapter 4 entry) x 1440/1200/1024/375 x light/dark. 232 captures, 1582 checks plus 24 step-dialog checks. Five signals 0 on every capture: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0.

Result:
- (a) Step card: at 1440 and 1200 the page-guide step card sits left of the dialog with the dialog line visible and the pill hidden; at 1024 and 375 the card is hidden and the pill shows. Overlay-tour card beside the dialog at 1440 only; below that it sits over the dialog's bottom and every focused slot stays clear of it (0 px). The pill is hidden whenever a popover card exists.
- (b) New entry pin 1: badge 1 whole at 1440, 1200, 1024, 375, light and dark.
- (c) Badge scope: during an overlay tour no page badge shows (0 on paid-by, feedback, new entry, starter drawer at every width); page tours still show theirs, no duplicates.
- Tour vs no-tour: at 1440 the dialog and slots do not move; below 1440 the dialog grows once (accepted padding reserve).

Finding (low, pre-#599 behaviour): from 1200 to about 1327 px the page-guide step card (24-404 px) reaches under the dialog (left edge 340 px at 1200), which covers the card's right 64 px: "so it's easy" and the pause link are cut (`a599d/ch2b-account-dialog__light-1200.png`; chapter 4 likewise). The dialog and its ringed slot are not covered; the card clears the dialog from 1328 px.

Expected, not findings: starter line 4 and feedback line 3 (375) rest badges sit below the fold or in a scroll area and are whole when focused; "paid-by line 3 slot" exists only in the empty state; chapter 2 shows no dialog line when an account already exists.

Step 3b: no template change in this round (CSS and JS, one wrapper div); save paths unchanged, forced 404, 409 and 500 were checked in the first audit.

Screenshots: scratchpad `a599d/` (`<overlay>-rest|line<n>|gotit__<theme>-<w>.png`, `ch2b-account-dialog__`, `ch4-entry-dialog__`).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs are guide pieces from earlier items)
ROUTES: starter drawer, paid-by[rest, empty], new entry, send feedback, account dialog [open, line n, got it] x 1440/1200/1024/375 x light/dark (re-review at 40da75b9, shots `a599d/`)
FINDINGS:
  - Resolved: badge 1 whole (`new-entry-line1__*`); no page badges in overlay tours, page tours keep theirs (`paid-by-line1__light-1200.png`, `page-tour-after-dialog-ledger__light-1440.png`); Direction copy listed in PR #734.
  - Decided: page-guide card under the dialog at 1200-1327 px, follow-up #357.
SUGGESTIONS:
  - 1200-1439 px: the overlay card covers the right of save/link (listed deviation); fold into #357.
  - PR #734: drop the stale "page-tour card shows as the pill" clause.
VERDICT: PASS

## Merged-branch sweep (97661ea7)
Overlay tours (paid-by, new entry, feedback, starter drawer) at 1440/1200/1199/1024/375, page tours (/today, /ledger?view=upcoming), #348 steps 10-12 and #347 step 7, light+dark (shots `a599e/`). Diagnostics: horizontalScroll=0 overflowingElements=0 duplicateIds=0 requestFailures=0; consoleErrors only the forced 500/422 saves. Badge rule holds: dialog badges whole, 0 page badges in overlay tours, none in dialogs for page tours; step 7 badges 1-3 on listed pins. `data-guide-pin-on` also marks closed-dialog slots, CSS scopes the badge. Same deviations as before: dialog padding reserve below 1440, hero pinned span 17 to 20 px, page height +card reserve, 375 budget slot 1 hidden by the hero, page-guide card behind the dialog at 1200 (#357).
