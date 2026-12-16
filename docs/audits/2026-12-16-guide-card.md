# Visual audit: guide card (#338)

Skill sweep at 80e239a4, scratch DB, guide started via `POST /guide/start`. `/today`, `/accounts`, `/ledger` at 1440, 1024, 375, dark and light: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Dialog open: card slides left at 1440, pill at 1024 (top right, as the package); cancel shows the line.

Step 3b: no arithmetic or `float`; bad CSRF 403 and forced 404/409/500 on pause show a toast.

Screenshots: scratchpad `a338/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: /today, /accounts, /ledger[card, page bottom, dialog, cancelled, paused] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN base-ui all three routes[page bottom] @ 1440/1024/375 both themes: the card covers the last rows' controls (promote, row menu, reconcile, `older →`); only pause frees them. Reserve its height at the page end (scratchpad `r338/*-bottom.png`; guide.css:11, :278).
  - RETURN `test_word_budgets` over: no `"#338"` growth line for this record.
  - Pill over `[ new entry ]` at 1024 sits behind the modal, as the package. Deviations accepted.
SUGGESTIONS:
  - Pill label from the view model, not `split` (card.html:75).
VERDICT: RETURN
