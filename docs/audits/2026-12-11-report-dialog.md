# Frontend audit 2026-12-11: T-FB24b report dialog (Settings > feedback)

Item T-FB24b (#265), branch `wi/feat/feedback/T-FB24b`, audited at tip 3c8ae8b1.
Change: a Your reports row opens a read-only report dialog (`GET /settings/feedback/{issue}` into `#modal-root`, sheet on phone),
template `fragments/dialogs/feedback-report.html`, CSS `rd/css/components/feedback-report.css`; another user's or unknown issue number answers the app's 404.
Design-Ref: `docs/design/feedback/pages/feedback/reports--detail.html`, `docs/design/specs/feedback.md`.

## Audit result (frontend-visual-audit skill diagnostics, scratch copy of demo DB, password login as admin)

Method: sink off locally, so the app ran in-process (uvicorn, Chromium via Playwright, `scripts/audit_frontend.py` DIAGNOSTIC_JS) on a scratch copy of
`data/demo.sqlite` with a fake sink (`find_reports`, same port as `tests/fakes/feedback_sink.py`), run under the heavy lock. Four reports with body text:
#4 open, long title, in progress, 2 lines of details incl. escaped `&lt;b&gt;` and a 120-char unbroken token (created 2026-11-20T09:30Z);
#3 received (2026-12-03T23:30Z, crosses midnight in Warsaw); #2 done with note "Fixed in 2.15.0." (2026-11-27T10:00Z); #1 won't do with note (2026-07-15T12:00Z, summer time).
Pass 1 (no notes): light 1440/1024/375 and dark 1440/1024. Pass 2 (with notes on #2, #1): light and dark at 1440 and 375 (the dark 375 capture of pass 1 hit the login throttle).

Routes x viewports (each capture: list page, then each of the 4 rows clicked to open the dialog, then close; plus the 404 route):
/settings/feedback (list), /settings/feedback/{4,3,2,1} (dialog opened by click), /settings/feedback/999 (404) x 1440/1024/375 x light/dark.
Totals over all list + dialog rows (pass 1 25 rows, pass 2 20 rows): horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0.
Dialog scrollWidth equals clientWidth in every capture (560 at 1440/1024, 375 sheet on phone); the 120-char token wraps inside the dialog.
404 rows (5 viewport x theme pairs in pass 1 plus 4 in pass 2): horizontalScroll=0 overflowingElements=0 duplicateIds=0 requestFailures=0; consoleErrors=1 each, which is the browser's own
"Failed to load resource: 404" line for the intentionally forced 404 (no page script error). Not a defect.

Focus: after Esc (rows 4, 2) and after the close button (rows 3, 1) the dialog is closed and `document.activeElement` is the opening row (`a.rd-report`, href /settings/feedback/<n>) in all captures.
404: another user's or unknown number (999) returns HTTP 404 and the app's 404 page ("ERROR 404 / Not found / This page doesn't exist or was removed." with [ back to today ]). Because the fake sink lists only the signed-in user's reports, 999 stands for another user's issue; contract tests cover the sink-side marker scope.

## Step 3b
- Template: `rg` of fragments/dialogs/feedback-report.html and pages/settings/feedback.html for float, /100, *100, set blocks, digit arithmetic: none. The dialog prints view-model fields only.
- Time: rendered sent values equal the fixture converted to Europe/Warsaw by the server: 2026-11-20T09:30Z -> "20 nov 2026, 10:30" (CET), 2026-12-03T23:30Z -> "04 dec 2026, 00:30" (day rolls over, heading "feature request · 04 dec"), 2026-11-27T10:00Z -> "27 nov 2026, 11:00", 2026-07-15T12:00Z -> "15 jul 2026, 14:00" (CEST). List dates 20 NOV, 15 JUL equal the dialog headings.
- Status and note: in progress, received, done + "Fixed in 2.15.0.", won't do + note, as in the list row. "page attached" shown because the body carries the snapshot row; details are the body text before the field table, `&lt;b&gt;` unescaped to literal text (not interpreted as markup).
- hx-target: the page's rows target `#modal-root`; it matches exactly 1 element before and after the swap (query run with the dialog open: the 6 hx-target elements on the page each resolve to 1 match). No duplicate ids after the swap (diagnostic re-run with the dialog open: 0).
- No state-changing form in the dialog (read-only); the failing-save check does not apply. Failing fetch is the 404 above; unreachable sink is the list state audited in T-FB24a (the detail route answers from the same cached call).
- Scratch data only; no amounts, money formatting not applicable.

## Comparison with the package (reports--detail.html at 1440 and 375, light)
Screenshots viewed: light 1440 dialog #4, light 375 dialog #1 (sheet), dark 1440 #4, dark 375 #2, light 1024 404, package reports--detail at 1440 and 375.
Match: peach band with "bug report · 20 nov" and round close button; bordered status box (glyph + label, note beneath); title line; where / sent / page rows with hairlines; details label and text; width 560 on desktop; bottom sheet with rounded top on phone.
Observations (not blocking, no finding raised):
- The package shows "Fixed in 2.15.0. · updated 1 dec" in the status box; the app prints the note only (no updated date in the view model). Cosmetic, content is service-owned.
- The package "where" reads "ledger · actual"; the app prints the location label only ("ledger"), as the list row does (existing label table).
- Dark: the band is solid orange (system primary) where the package light band is peach.

Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/T-FB24b/shots/ and /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/T-FB24b/shots2/ (e.g. light_1440_dlg4.png, light_375_dlg1.png, dark_1440_dlg4.png, light_1024_404.png in shots; dark_375_dlg2.png in shots2; pkg_detail_1440.png, pkg_detail_375.png in shots).
Findings: none blocking.

## UI review
LAYERS design-system=on base-ui=on handoff=docs/design/feedback/
CHECK-UI: PASS (colours, lengths, tokens). HINTs new-component/new-template are covered by the handoff layer (reports--detail.html + 390 sheet, specs/feedback.md).
ROUTES: /settings/feedback/{issue} dialog [done+note, won't do+note, no note, 404] x 1440/1024/375 x light/dark (judged from the visual-auditor shots, shots and shots2; package pkg_detail_1440/375 compared)
FINDINGS:
  - none. Deviations judged: (1) no "updated 1 dec" suffix: accepted, data not in the sink, no intent change (status, note and fields all present). (2) title line-height 22px vs 24px: accepted, no token, imperceptible. (3) straight apostrophe in "won't do": accepted, matches the domain label already used in the list rows and chips; consistent within the app. (4) "where" prints the location label only ("ledger"): accepted, matches the list row sub-line. Dark sheet band is solid orange, same as the page's own Feedback hero in dark: consistent with the base UI.
SUGGESTIONS:
  - Add the three deviations plus the where label to the PR "## Design deviations" list if not already there.
  - Optionally add the updated date later when the sink stores it.
VERDICT: PASS
