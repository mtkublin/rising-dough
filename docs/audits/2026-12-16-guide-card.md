# Visual audit: guide card (#338)

Skill sweep at 80e239a4, scratch DB, guide started via `POST /guide/start`. `/today`, `/accounts`, `/ledger` at 1440, 1024, 375, dark and light: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Dialog open: card slides left at 1440, pill at 1024 (top right, as the package); cancel shows the line.

Step 3b: no arithmetic or `float`; bad CSRF 403 and forced 404/409/500 on pause show a toast.

Screenshots: scratchpad `a338/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINT `--guide-card-reserve` is layout, not a design token)
ROUTES: /today, /accounts, /ledger[steps 1, 4, 6 at page bottom; dialog, cancelled, paused] x 1440/1024/375 x light/dark
FINDINGS:
  - Re-review 2 at e72dc70f: the reserve follows the measured card (258 to 510 px); 54 rows cover no control; five signals 0. Under a modal below 1200 px it drops to 0, back on close.
  - Tab order: skip link, card, header. Deviations accepted.
VERDICT: PASS
