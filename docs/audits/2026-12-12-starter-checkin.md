# Visual audit: starter check-in control fragment (T-GS15, #179)

Skill frontend-visual-audit at 3e65ffee, scratch copy of demo.sqlite (migrated, login user seeded), dev server, Chromium, light and dark. The fragment is not embedded yet (T-GS17 puts it in the Today card; no `rd-levi__*` rules yet, unstyled by design), so each state was driven with real HTMX clicks on a fragment mounted into `/today` (htmx, flash region and CSRF present), plus the bare route.

Routes: `GET /starter/checkins/control[?acted=<day>]`, `POST /starter/checkins`, `POST /starter/checkins/{day}/delete`.

States: open; checked in today ("✓ today's covered" + undo); after undo (focus on the open button); yesterday covered (open button + "✓ friday's covered" + undo) and its `?acted=` refetch on `starter-changed`; 422 (garbage day, future day); 404 (undo of a day with no check-in); bare fragment route.

| Viewport | Light | Dark |
|----------|-------|------|
| 1440, 1024, 375 | pass | pass |

Each of the 9 states x 3 viewports x 2 themes: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. Exception: the forced 422 and 404 answers each log one Chrome "Failed to load resource" console line (the browser's note for the 4xx we provoked, 3 per run); no other console output.

Step 3b:
- `#starter-checkin` matches exactly 1 element before and after every swap (`hx-target="this"`, outerHTML); duplicate ids 0 after each swap.
- Rendered values equal the service: weekday in "nothing on <weekday>?" and "✓ <weekday>'s covered" equal `starter.checkin_control` on the same DB; stored rows: 1 after check-in, 0 after undo (soft delete).
- After undo `activeElement` is the open button; after a check-in the new `undo` carries `autofocus` (contract-tested; browser re-run pending, see fix commit).
- `starter-changed` refetch keeps the earlier day (`?acted=`), the control stays "covered".
- Failing saves are visible: 422 shows the flash "day must be a date like 2026-01-31" / "A check-in cannot be in the future."; 404 shows "Check-in not found" and sends `starter-changed` so the control refetches without the gone check-in (contract-tested); the control is not left looking saved.
- No arithmetic, `float`, `set` or literals in the template; dates go through `date_fmt`. No money on this fragment.
- `HX-Trigger` `starter-changed` is emitted by the mutations and listened to by the fragment itself.
- Screenshots checked (scratchpad `shots/`, 108 full-page and element PNGs): control fits at 375 in both themes, error flash visible above the control, states distinct. Unstyled by design until T-GS17.

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/starter-checkin-undo.md
CHECK-UI: PASS (HINT new-template checkin-control.html, covered by the handoff spec)
ROUTES: /starter/checkins/control mounted in /today [open, checked-today, after-undo, yesterday-covered, starter-changed refetch, 404, 422 garbage, 422 future, tab order] x 1440/1024/375 x light/dark (2ba5b869, scratch demo copy)
Markup, classes, copy and accessible names match package pages `today/checkin-undo.html` and `checkin-undo--earlier.html` exactly (weekday lower case); system classes only; both themes legible; no overflow, one `#starter-checkin` after each swap, 422/404 flash visible; after undo focus is on `[ nothing to log today ]`. Card styling is T-GS17's.
FINDINGS:
  - RETURN UX /today[checked-today, yesterday-covered] @ 1440/1024/375 light+dark: after a check-in the focused button is swapped out and focus drops to `<body>` (activeElement=body in all 6 runs), so a keyboard user restarts at the skip link; undo gets focus back, check-in should too: autofocus the new `undo` (scratchpad shots/375-dark__checked-today__el.png, results.json; checkin-control.html:15-18 and :30-33, routers/starter.py:37)
SUGGESTIONS:
  - A 404 undo (check-in already gone) leaves the stale "✓ friday's covered · undo"; refresh the control or send `starter-changed` with the error flash.
  - `role="status"` arrives inside the swapped content, so screen readers may not announce it; a persistent live region in the card (T-GS17) would.
VERDICT: RETURN
