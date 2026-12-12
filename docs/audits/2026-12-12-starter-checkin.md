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
- After undo `activeElement` is the open button; after a check-in (today and earlier day) it is the new `undo` (browser re-run at 35f9729f, 1440/1024/375 light+dark).
- `starter-changed` refetch keeps the earlier day (`?acted=`), the control stays "covered".
- Failing saves are visible: 422 shows the flash "day must be a date like 2026-01-31" / "A check-in cannot be in the future."; 404 shows "Check-in not found" and sends `starter-changed` so the control refetches to the open control, flash still visible (browser re-run at 35f9729f); the control is not left looking saved.
- No arithmetic, `float`, `set` or literals in the template; dates go through `date_fmt`. No money on this fragment.
- `HX-Trigger` `starter-changed` is emitted by the mutations and listened to by the fragment itself.
- Screenshots checked (scratchpad `shots/`, 108 full-page and element PNGs): control fits at 375 in both themes, error flash visible above the control, states distinct. Unstyled by design until T-GS17.

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/starter-checkin-undo.md
CHECK-UI: PASS (HINT new-template checkin-control.html, covered by the handoff spec)
ROUTES: /starter/checkins/control mounted in /today [open, checked-today, after-undo, yesterday-covered, refetch, 404, 422 garbage, 422 future, tab order] x 1440/1024/375 x light/dark (35f9729f, scratch demo copy)
Markup, classes, copy and accessible names match package pages `today/checkin-undo.html` and `checkin-undo--earlier.html` (weekday lower case); system classes only; both themes legible; no overflow, one `#starter-checkin` per swap; 422/404 flash visible. Card styling is T-GS17's.
FINDINGS:
  - closed (was RETURN at 2ba5b869): focus after a check-in now lands on the new `undo` (today and earlier day, all 6 runs); a stale undo's 404 now refetches the open control with the flash shown.
SUGGESTIONS:
  - After the 404 refetch focus drops to `<body>`; could focus `[ nothing to log today ]`.
  - `role="status"` arrives inside swapped content; a persistent live region in the card (T-GS17) would announce reliably.
VERDICT: PASS
