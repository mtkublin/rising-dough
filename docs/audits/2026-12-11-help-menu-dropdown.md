# Frontend audit 2026-12-11: T-FB30 help menu drop-down

Item T-FB30 (#573), branch `wi/fix/feedback-ui/T-FB30`. Change: `help-menu.js` keeps the desktop help menu inside the viewport; `menu.css` gets `.rd-help__menu--start`.
Design-Ref: `docs/design/feedback/pages/feedback/entry.html` (help menu open), `help-sheet-phone.html`, `docs/design/specs/feedback.md`.

## Root cause of the operator report (stale bundle, found after the first pass)
The operator saw it in Chrome at a wide window. `layouts/base.html` linked `rd/css/app.bundle.css` and every `rd/js` module without a version, and the static mount sends ETag
and Last-Modified but no Cache-Control, so Chrome's heuristic cache can keep the v3.5.0 bundle (no `.rd-help__menu` rules) beside v3.6.0 HTML.
Confirmed by serving the v3.5.0 bundle (0 `rd-help` rules) to the v3.6.0 page through `page.route`:
- 1440, 1920 and 2560 alike: menu `static/block`; header height 60 -> 192, `<main>` top 76 -> 208, page height 2346 -> 2478 when `?` is clicked.
- Current bundle at 1440, 1920, 2560: menu `absolute/flex`, header 60 -> 60, main top 76 -> 76 (menu x 902, 1142, 1462; box 240 x 146 at y 68).
Fix: `templating.versioned_asset_url` and the Jinja filter `asset` append `?v=<app_version>`; all 45 first-party `url_for('static', ...)` links in templates use it; `feedback.js` imports
`feedback-snapshot.js` dynamically with its own `?v=` query (a static relative import would drop it). Sprite `<use href="/static/rd/icons/sprite.svg#...">` links are unchanged (icons only).
Tests: `tests/unit/web/test_asset_versioning.py` (helper, filter, every template link versioned), e2e `test_rendered_pages_link_first_party_css_and_js_with_the_version_query`.

## Cause of the 768-1023 defect (step 1)
The reported "header row expands" did not reproduce at 1440 or 1024 on the source: `.rd-help` is `position: relative`, `.rd-help__menu` is `position: absolute`
(`z-index: var(--z-popover)`, 30), `display: flex` only when not `[hidden]`. Header box and `<main>` top are identical before and after opening on /today, /ledger, /plan,
/accounts, /settings, /settings/feedback, /forecast, /guide (Chromium; Firefox 1440 screenshot also shows a floating menu).
The real defect found: from 768 to about 1023 px the header wraps to two rows (118 px) and the `?` sits at x=183..227, so the right-aligned 240 px menu started at x=-13, outside the viewport.

## Measurements (Chromium, /today, scratch copy of demo DB, menu closed -> open)
Header box [x, y, w, h] and `<main>` top, before = after in every case (0 px change), before and after the fix:
- 1440 light and dark: header [80, 16, 1280, 60], main top 76 -> 76. Menu box [902, 68, 240, 146], right edge 1142 = right edge of the `?` (1098 + 44).
- 1024 light and dark: header [24, 16, 976, 60], main top 76 -> 76. Menu box [542, 68, 240, 146], right edge 782 = `?` right edge.
- 800 (wrapped header): header height 118, main top 134 -> 134. Before: menu x=-13..227 (13 px outside the viewport). After: menu x=183..423, aligned to the `?` left edge.
- 375 and 320: header 60 / 84 high, main top 76 / 100, unchanged; the `?` opens the sheet (`#help-menu` stays `display: none`).
Computed style, app vs package `entry.html` (1440): box [902, 68, 240, 146], radius 18px, padding 6px, shadow `0 16px 40px rgba(18,16,16,0.12)` light and `rgba(0,0,0,0.5)` dark, background raised: identical.

## Audit result (frontend-visual-audit diagnostics with the menu or sheet open, /today)
Viewports 1440, 1024, 800, 375 and 320, light and dark: horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0 in all 10 captures.
Behaviour (e2e `test_help_menu_floats_without_moving_the_header_or_content` at 1440, 1024, 800): header box and main top equal before/open/closed, menu below the `?` and inside the viewport,
`position: absolute`, Escape closes and focus returns to the `?`, an outside click closes; the existing `test_help_menu_and_f_open_the_dialog_at_1440` keeps choosing a row and `f` working.

## Step 3b
No template change; no arithmetic, no money. JS measures rects only; the failing-save check does not apply (no form).

## Comparison with the package
Screenshots viewed: app light 1440 and dark 1024 with the menu open, app dark 375 sheet, package `entry.html` 1440 light/dark and `help-sheet-phone.html` 375 light/dark.
Match: ink-filled `?`, 240 px menu under it, three rows with `?` and `f` key hints, same radius, shadow and spacing; the sheet is unchanged.
Design deviations: none at 1440/1024. At 768-1023 the package has no board; the menu aligns to the `?` left edge instead of its right edge so it stays inside the viewport.

Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb30/ (before-*, after-*, pkg-1440-*, pkg-375-*, x-chromium-800.png).
Findings: none blocking. The 1440/1024 expansion in the report is not reproducible on this source; see Cause.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (no trailer; the brief names `feedback/pages/feedback/entry.html` and `help-sheet-phone.html`, judged strictly with no deviation allowance)
CHECK-UI: PASS (base fix/feedback-ui, tip a6c18edf)
ROUTES: /today[help menu open] x 1440/1024/800, /today[help sheet open] x 390/375/320, /today[header] x 360/375/380/384/390, resize with the menu open 1000-1200-900-800-1440 x light/dark
EVIDENCE: shots in the scratchpad `uir30b/shots/` (app-*, pkg-*, pair-*). Desktop menu app vs package at 1440 and 1024: box [902, 68, 240, 146] and [542, 68, 240, 146], pixel diff 0 px at 1440 (1024: corner pixels only). Header box and `<main>` top equal closed and open at every width. 800: menu x 183..423 inside the viewport (the package itself is at x=-13). Resize with the menu open re-anchors (x 183, 718, 183, 183, 902). Brand at 390 [16, 28, 140.3, 20] 18px, package identical; at 320 [16, 16, 140.3, 20] 18px, header 84 high, package [12, 16, ...] (12px board padding is a board artefact, orchestrator decision, closed). Help sheet at 390 and 320 matches the board apart from the `guide rows go here later` annotation, which the spec says the app does not render. 0 console errors, 0 failed requests, 0 duplicate ids, no horizontal scroll at every width.
FINDINGS:
  - ESCALATE (closed) handoff /today @ 320: 12px board page padding against the app's 16px. The orchestrator answered: a board artefact, the app keeps 16px.
  - RETURN base-ui/UX /today[header] @ 375 light and dark (and every width from 336 to 383): with the `< 24rem` rule gone the 18px brand (140.3 px wide, `white-space: nowrap`) no longer fits its `.rd-topbar__start` slot (`min-width: 0`, shrinks to 134.2 at 375, 119.2 at 360), so the brand runs under the `?` button: the brand ends at x=156.3 while the `?` starts at 154.2 at 375 (2 px), 139.2 at 360 (17 px, the `?` circle covers the "h"). No board at 375, but the header looks broken there. (uir30b/shots/app-375-light-brand-overlap.png, app-375-dark-brand-overlap.png, app-360-light-brand-overlap.png; src/budget_planner/web/static/rd/css/components/shell.css:11-16, 81-98)
SUGGESTIONS:
  - A fix that keeps the 18px brand at 390 and 320: let the topbar wrap (brand on its own line, as at 320) whenever the one-line header does not fit, i.e. move the `< 21rem` wrap breakpoint up to where brand + actions fit (about 24rem), or give `.rd-topbar__start` `flex-shrink: 0` so the actions wrap instead. Re-check 360, 375 and 383.
  - The shell.css comment at line 81 says "one header line at 375 ... keeps its package size"; that is not true today.
VERDICT: RETURN

## Brand size parity (UI review RETURN, 2026-12-11)
The `@media (width < 24rem)` rule in `shell.css` (T-FB28) that dropped the brand to the 16px step is removed. Brand box [x, y, w, h], font size, app vs package `help-sheet-phone.html`:
- 390: app [16, 28, 140.3, 20] 18px; package [16, 28, 140.3, 20] 18px. Identical.
- 320: app [16, 16, 140.3, 20] 18px, header 84 high; package [12, 16, 140.3, 20] 18px, header 84 high. Same size and row layout; the 4px x offset is the board's own 12px page padding (board artefact, decided by the orchestrator).
- 375: app one line 140.3 x 20 at 18px, horizontalScroll=0 overflowingElements=0 (the package board at 375 is not a drawn size).
Resize while the menu is open: `help-menu.js` re-evaluates the anchor (open at 1000 -> menu x 183 left-aligned; resized to 1200 -> x 718 right-aligned; back to 900 -> x 183).

## Header wrap breakpoint (second UI review RETURN)
With the 18px brand, widths 336-383 left the brand under the `?` (2px at 375, 17px at 360). The wrapped header (brand on its own line, as the 320 board draws it) now starts below 24rem (was 21rem) in `shell.css`.
Measured, light and dark identical (brand [x, y, w, h], 18px, no horizontalScroll): 320, 336, 360, 375, 383 wrapped, brand [16, 16, 140.3, 20], header 84 high; 384 one line, brand [16, 28, 140.3, 20], 6.9px clear of the `?`; 390 one line, same box, 12.9px clear, identical to the 390 board; 320 identical to the 320 board (x 16 vs the board's 12px padding artefact).
E2E `test_phone_header_brand_never_runs_under_the_help_button` covers 320, 336, 375, 383, 384, 390.
