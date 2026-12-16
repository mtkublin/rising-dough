# Visual audit: guide steps 2 and 3 (#344)

Skill run at 56a800d5 on `/accounts` (step 2 ring, dialog, cancelled, empty and forced-500 save, done + fed line, tour lines 2 and 3), light and dark at 1440, 1024, 375, demo copy with allocations (one over). Five signals 0 on 54 rows (expected 422 and forced 500 console lines excluded). Step 3b ok: copy exact, error shown, no toast, no template logic.

Re-audit at e6af6cc2 (`/accounts`, 1440, 1024, 375, light and dark; five signals 0 on 32 rows): fixed: cancelled line hides on reopen; no hero row height change (86.4 / 72.2 px = no-guide baseline) with pins on, also on lines 4 and 6; slot 6 is the 539 / 300 px figure; pins are out of flow; the 375 card does not cover the last account row. Remaining: 375 slot 4 (reconcile cell) is still 0x0, so pin 4 and its hole are missing. Below 1200 px the pill replaces the card while the dialog is open (by design).

Screenshots: scratchpad `a344b/`.

## UI review
