# Frontend audit 2026-12-10: T-FB24a Your reports (Settings > feedback)

Item T-FB24a (#264), branch `wi/feat/feedback/T-FB24a`, audited at tip ae851f23.
Change: new Settings tab "feedback", page `GET /settings/feedback` ("Your reports" list, empty state, unreachable state),
CSS `rd/css/components/feedback-report.css`, tab strip gains a sixth tab. Design-Ref: `docs/design/feedback/pages/feedback/reports*.html`, `docs/design/specs/feedback.md`.

## Audit result (frontend-visual-audit skill diagnostics, scratch copy of demo DB, password login as admin)

Method: the feedback sink is off locally, so the app ran in-process (uvicorn, Chromium via Playwright) on a scratch copy of
`data/demo.sqlite` with a fake sink (same `find_reports` port as `tests/fakes/feedback_sink.py`) switched per route:
empty, unreachable (`SinkUnavailableError`) and list (3 reports: long-title bug in progress, feature received, bug done).
Run under the heavy lock; runner: scratchpad `run_audit.py` (uses `scripts/audit_frontend.py` DIAGNOSTIC_JS).

Routes x 1440/1024/375/320 x light/dark (64 rows): /settings?tab=categories, /settings?tab=fx, /settings?tab=prefs,
/settings/security, /settings/users (admin), /settings/feedback (empty), /settings/feedback (unreachable), /settings/feedback (list).
Totals over all 64 rows: horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0 brokenImages=0.

Tab strip (6 tabs, 649 px wide): fits at 1440 and 1024; at 375 and 320 it scrolls inside its own box (overflow-x auto, same pattern as
the existing strip), page itself does not overflow.

## Step 3b
- Template: `rg` of pages/settings/feedback.html and fragments/nav/settings-tabs.html for float, /100, *100, set blocks, digit arithmetic: none. Rows print view-model fields.
- Dates formatted server-side: rendered 08 DEC, 03 DEC, 27 NOV equal the fixture created_at values 2026-12-08, 12-03, 11-27; count line "3 · newest first" equals the 3 rows; order newest first; status glyph and label as the service returns (in progress, received, done).
- hx-target: the page has none of its own; the only selector found, `#modal-root`, matches exactly 1 element. No state-changing form on the page; "try again" is a plain link, [ send feedback ] opens the dialog (T-FB21).
- Unreachable state renders a visible alert with the can't-reach text (role=alert) and keeps [ send feedback ]; HTTP 200.
- Scratch data only; money formatting not applicable (no amounts).

## Comparison with the package (reports.html, reports--empty, reports--unreachable)
Screenshots viewed: dark 1440 list, light 375 list, light 375 unreachable, package reports at 1440 and 375. Columns, header, count, status glyphs, row stacking on phone and the alert match.
Observations (not blocking, no finding raised):
- At 375/320 the strip starts at its left edge, so the active "feedback" tab is off-screen; the package shows the strip scrolled to the active tab. Cosmetic.
- The header "settings" link is not marked current on any settings page (also on /settings/security: existing behaviour, `nav_current` is unset by the settings router); package marks it.
- The phone header omits the "?" button on the list screenshots at 375 (present in the package); not touched by this change.
- No rows with a note or "won't do" status were captured (fixture without comments).

Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fe-audit/ (e.g. dark_1440_settings_feedback_list.png, light_375_settings_feedback_list.png, light_375_settings_feedback_down.png, pkg_reports_1440.png).
Findings: none blocking.
