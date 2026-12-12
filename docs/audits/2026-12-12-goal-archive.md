# Frontend audit 2026-12-12: T-GS06g archive and delete goal dialogs

Item T-GS06g (#284), branch `wi/feat/goals/T-GS06g`.
Change: `fragments/dialogs/goal-archive.html` (reached and open variants) and `fragments/dialogs/goal-delete.html`, rendered by the existing routes `GET /goals/{id}/archive` and `GET /goals/{id}/delete` (`web/routers/plan.py`); no CSS change.
Design-Ref: `docs/design/goals-starter/pages/goals/archive--reached.html`, `archive--open.html`, `delete.html`, `list--archived-menu.html`.

## Audit result (frontend-visual-audit skill diagnostics, scratch copy of data/demo.sqlite, password login)

Method: uvicorn on a scratch DB copy (never data/budget.sqlite), Chromium via Playwright. Each dialog was opened with `htmx.ajax('GET', <dialog route>, target #modal-root)`, the swap the row menu and the detail action links perform.

Cases: archive reached (Vacation, `/goals/2`), archive open (New laptop, `/goals/4`), archive net worth (`/goals/3`), delete from the detail page (Vacation), delete from the goals tab row menu (Emergency fund, two accounts), delete of an archived goal (Wedding gift, `/plan?tab=goals`), each at 1440, 1024, 375, light and dark: 36 rows.
Per row: horizontalScroll=false, overflowingElements=[], duplicateIds=[], requestFailures=[]; dialog scrollWidth equals clientWidth (438 at 1440 and 1024, 373 on the phone sheet).
consoleErrors: 0, except one "404 (Not Found)" resource line on the first page load of each browser context (the archive_reached row, the first navigation after login), not a dialog request: every dialog GET answered 200.

Rendered copy at 1440 (equals the service values, asserted in `tests/unit/web/test_goal_archive_dialog.py`):
- Archive Vacation (reached): `Archive Vacation? Archiving keeps Vacation in your record as reached and releases 9,300.00 PLN in Investments A back to free balance.` with `keep it` / `[ archive ]`.
- Archive New laptop (open): `Set this goal down? Archiving releases 1,200.00 PLN back to free balance in Investments C. The goal and its history stay under archived; you can bring it back.` with `keep it` / `archive and release`.
- Archive net worth: no release line.
- Delete Emergency fund: `... releases 4,500.00 PLN in Investments A and 10,000.00 PLN in Savings back to free balance. To keep it in your record, archive it instead.`; Vacation adds `Its loaf leaves the shelf.`; archived Wedding gift names no release.

Screenshots viewed: archive reached (dark 1440), delete from tab (dark 1440, mid fade-in), archive open (light 375 sheet). Checked: title, text, both actions, the phone sheet fills the width.

## Step 3b
- Templates: no `float`, `/ 100`, `* 100` or arithmetic; amounts use the `money` filter on the service breakdown (`share.amount`, `share.currency`); the only logic is joining the per-account list and the reached / loaf / archived conditions from the service view. No `<script>`, no inline `style`.
- Rendered numbers equal the service values: asserted exactly in the dialog tests (1,200.00 PLN; 5,000.00 PLN and 1,000.00 EUR).
- Failing actions: a goal that is not the caller's (or gone) answers 404 for GET and POST (asserted, including the second user's goal); there is no field to fail, so no 422 path. The shell renders dialog-level `▲` lines from `field_errors` should a route ever return one.
- DB state after confirm asserted: archive writes `-120000` release row and `archived_at` plus the audit row; delete soft-deletes goal and allocation with the audit row; unarchive clears `archived_at` and writes no allocation.

## Deviations from the boards
- The board's `rd-gdialog` frame is not used; the dialogs use the shared `rd-dialog` confirm shell (dialog.js, focus, phone sheet), as T-GS06e.
- `archive and release` (open variant) is the shell's primary button; the board draws a plain `rd-btn`. The shell has no neutral tone.
- The delete archive-it link opens the archive dialog in place (hx-get into `#modal-root`); the board links to the archive page.
- Reached variant with one or several accounts always names the release per account; the open variant with one account uses the board sentence "back to free balance in <account>".
- An archived goal's delete dialog drops the "archive it instead" line (already archived).

## Findings left for other items
- Delete from `/goals/{id}` leaves the stale page in place: the detail page refetches on `today-stale` and the goal is gone (404, htmx does not swap it). The router should answer a delete issued from the detail page with `HX-Redirect: /plan?tab=goals` (`web/routers/plan.py`, not in this item's files).

## UI review
