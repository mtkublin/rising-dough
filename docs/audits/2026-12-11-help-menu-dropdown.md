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

## UI review
LAYERS design-system=on: base-ui=on handoff=none (no trailer; the brief names `feedback/pages/feedback/entry.html` and `help-sheet-phone.html`, judged strictly)
CHECK-UI: PASS (base fix/feedback-ui, tip 2c5d98fd)
ROUTES: /today[header closed, help sheet open] x 320/336/360/375/383/384/390, /today[help menu open] x 800/1024/1440 x light/dark
EVIDENCE: shots in the scratchpad `uir30c/shots/` (app-*, pkg-*, strip-headers-*, pairsheet-*, pairmenu-*). Brand 18px at every phone width. 320-383: wrapped, brand [16, 16, 140.3, 20] alone on row 1, `?` on row 2 (y 40), header 84 high, no box overlaps. 384: one line, 6.9px between brand and `?`; 390: 12.9px. 390 header equals the board (brand, `?` and header boxes identical). 320 equals the board apart from the closed 12px padding. Sheet rows equal both boards; only the `guide rows go here later` annotation is missing, which spec line 98 says the app does not render. Desktop menu boxes equal `entry.html` at 1024 and 1440, pixel-equal apart from page content; 800 menu at x 183..423. Header box and `<main>` top do not move when the menu or sheet opens, at any width. Esc closes and focus returns to the `?`. 0 horizontal scroll, 0 overflowing elements, 0 duplicate ids, 0 console errors, 0 failed requests in all 20 captures.
FINDINGS:
  - ESCALATE (closed) handoff /today @ 320: 12px board page padding against the app's 16px. The orchestrator answered: a board artefact, the app keeps 16px.
  - Previous RETURN (brand under the `?` at 336-383) is fixed: no overlap at 320, 336, 360, 375, 383, 384, 390 in either theme.
SUGGESTIONS:
  - At 384-389 the brand-to-`?` gap is 7-12px against the 13px drawn at 390. It is clear but tight; a 25rem breakpoint would keep the drawn gap. No board covers these widths.
VERDICT: PASS

## CI follow-up (pr.yml run 48769411844)
Shard 2: `test_budget_override_nojs` compared the script `src` without the version query; it now expects `?v=dev`. Advisory Lighthouse: LCP 2.7-2.9 s against 2.5 s on several routes, where main's run 48753685551 passed all 12 routes. Cause: the two font preloads in `layouts/base.html` were versioned, so they no longer matched the `@font-face` URLs in the CSS and each font was fetched twice. Preloads are unversioned again (fonts are exempt in `test_asset_versioning.py`).
