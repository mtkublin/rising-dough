# Visual audit: Ledger page tours (#350)

Skill run at 75c6bb69 (scratch DB, demo copy, 3 deleted, 43 overdue): `/ledger?view=upcoming`, `/ledger/recently-deleted` x 1440/1024/375 x light/dark, five signals 0. No layout shift. Step 3b: no hx, form or arithmetic added.

Re-sweep at 94da7b9c: upcoming rest plus lines 1-6 x 1440/1024/375 x light/dark, deleted at 1440 light; five signals 0; focused slots clear of the card, holes hug (35/35). Decided: slots 3 and 6 are 0x0 at 375.

Screenshots: scratchpad `a350/`, `a350r/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: upcoming[rest, lines 1-6, menu], recently-deleted[rest, lines 1-3] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff upcoming[rest] @ 1440, 1024 both themes: pins 2 and 4 cut in half by `.rd-table-scroll` overflow (upcoming-focus5__light-1440.png, ledger.css:8)
  - RETURN handoff recently-deleted[rest] @ 1440 light: pin 3 cut in half, same cause (deleted-rest__light-1440.png)
SUGGESTIONS:
  - 375: pin 5 covers the tag's last letter.
VERDICT: RETURN
