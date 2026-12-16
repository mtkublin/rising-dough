# Visual audit: guide card (#338)

Skill sweep at 80e239a4, scratch DB, guide started via `POST /guide/start`. `/today`, `/accounts`, `/ledger` at 1440, 1024, 375, dark and light: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Dialog open: card slides left at 1440, pill at 1024 (top right, as the package); cancel shows the line.

Step 3b: no arithmetic or `float`; bad CSRF 403 and forced 404/409/500 on pause show a toast.

Screenshots: scratchpad `a338/`.

## UI review
