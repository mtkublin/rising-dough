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
