# Visual audit: one header menu (T-MT82, #682)

Skill frontend-visual-audit at 4899ed6c. Scratch copy of demo.sqlite (migrated, login user set), uvicorn per run, Chromium via Playwright, run under the heavy lock (plan orch-feat-starter-followups). Design: docs/design/specs/starter-followups-3.8.1.md (Header, option D).

Routes: /today, /accounts, /settings, /plan?tab=forecast, /plan?tab=goals (the goals page; /goals itself is POST-only), plus the unauthenticated /auth/login header after sign out. Viewports 1440, 1024, 390, 375 and 320 (overlap check), light and dark: 2 themes x 5 widths x 5 routes = 50 route renders, all with the starter badge visible.

| Route | 1440 | 1024 | 390 | 375 | 320 |
|-------|------|------|-----|-----|-----|
| /today, /accounts, /settings, /plan?tab=forecast, /plan?tab=goals (light and dark) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /auth/login after sign out | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures. Menu and sheet open states were also measured (no overflow, no duplicate ids).

Header assertions (every route, width and theme): one row (all header children share one vertical band, header height 62 px, centres equal) and `.rd-brand` overlapped by nothing, including 320 (brand 16..156 px, the ⋮ right edge at 304 of 320). The starter badge sits between the brand group and the ⋮ at all widths.

Menu states (checked on /today and /settings at all widths, light and dark, and on the other routes at 1440 and 375):
- Closed: one ⋮ button, aria-label "Menu", no settings or sign out links left in the header.
- Open at 1440 and 1024: popover `#help-menu` inside the viewport with 5 rows (keyboard shortcuts, send feedback, your reports, settings, sign out) and exactly one `hr.rd-menu__sep` before settings; first row focused.
- Open at 390, 375, 320: bottom sheet captioned MENU with the same 5 rows.
- Escape closes menu and sheet and returns focus to the ⋮ button (all widths).
- Sign out (menu row, a POST form with csrf) ends at /auth/login in every theme and width (10 of 10); the login page has no header menu and is clean.

Step 3b (98 + 276 checks, 0 failed after excluding my own bad route, see Findings):
- Failing save substitute: the feedback dialog opened from the menu (row "send feedback") is open, and submitting it empty shows a visible validation error in the dialog at every width and theme (10 of 10), the dialog then closes on Escape with no overflow or duplicate id.
- `hx-target` selectors starting with # or . on /today match exactly one element at every width (10 of 10).
- No float, / 100, * 100 or {% set %} in the template lines this item adds (git diff against the merge base, rg: no hit). No money is printed by the header or the menu; the /today figure (121.87 PLN / day) is unchanged and not touched by this item.
- HX-Trigger: this item adds no event. Money formatting by currency does not apply (no amounts in the touched templates).
- Duplicate ids after opening menu or sheet: 0 (the rows exist twice in the DOM, menu and sheet, without ids).

Screenshots viewed (scratch, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt82/out/): light_375__today_sheet.png (sheet MENU, 5 rows, separator), dark_1440__today_open.png (popover, focus ring on first row, dark), light_320__today.png (one row at 320, brand intact), plus the per-width feedback_error and login captures. All looked as designed.

## Design deviations (declared by the implementer, verified)
1. Phone wrap breakpoint is below 20rem, not the package's below 24rem: at 320 (exactly 20rem) and 375/390 the header stays one row, which the issue demands.
2. The ⋮ icon is sized with var(--space-5) (20 px).

Findings:
- None in the app. 10 failures in my first sweep were my own route error (GET /goals answers Method Not Allowed); the goals page was audited at /plan?tab=goals instead (98 checks, 0 failed).
