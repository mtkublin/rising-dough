# Visual audit: guide card (#338)

Skill sweep at 80e239a4, scratch DB, guide started via `POST /guide/start`. `/today`, `/accounts`, `/ledger` at 1440, 1024, 375, dark and light: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Dialog open: card slides left at 1440, pill at 1024 (top right, as the package); cancel shows the line.

Step 3b: no arithmetic or `float`; bad CSRF 403 and forced 404/409/500 on pause show a toast.

Screenshots: scratchpad `a338/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: /today, /accounts, /ledger[card, page bottom, dialog, cancelled, paused] x 1440/1024/375 x light/dark
FINDINGS:
  - Re-review at 31ce87d6: step 1 card (258 px) covers nothing at full scroll; five signals 0; Tab goes skip link, card, header.
  - RETURN base-ui all routes[page bottom, step 4 categories] @ 1440/1024/375: the 510 px card outgrows the 404 px reserve (`--guide-card-w`, a width) and still covers promote, reconcile, row menus, `older →` (scratchpad `r338b/categories-*-bottom.png`; guide.css:27). Reserve the measured card height.
  - Pill at 1024 sits behind the modal, as the package. Deviations accepted.
VERDICT: RETURN
