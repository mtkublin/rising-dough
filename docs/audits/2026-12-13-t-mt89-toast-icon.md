# Visual audit: shared toast icon cell, 44 px action, focus return (T-MT89, #683)

Skill frontend-visual-audit at 5673575e. Fresh migrated scratch DB per run (never data/budget.sqlite), uvicorn on a free port, Chromium via Playwright, run under the heavy lock. Design ref: docs/design/specs/starter-followups-3.8.1.md (Toast, option A). Change: toast rules in components/feedback.css, app-toast.js (icon cell, badge focus), toast-icon.html fragment.

Routes: `/accounts` (real milestone toast from a first reconciliation, toast action to the /starter drawer, Escape, focus), `/today` (plain toast with action, multi-milestone toast, diagnostics), forced reconcile failures. Widths 1440, 1024, 375 x light, dark (prefers-color-scheme): 6 runs. The multi-milestone toast is a synthetic `toast` event with the three milestone sentences and the real badge art (the app emits one milestone at a time).

| Route / state | 1440 | 1024 | 375 |
|---|---|---|---|
| /accounts (before and with milestone toast, after forced failures), /today | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light and dark. consoleErrors: the 3 forced 404/409/500 reconcile saves each log one Chrome "Failed to load resource" line (provoked, excluded); none otherwise.

Measurements (getBoundingClientRect, light = dark):
- Milestone toast (real): icon cell 44 x 44 with the badge svg; action (`milestones`) 44 px at 1440/1024/375. Toast 557 x 56 at 1440 and 1024 (one line), 343 x 88 at 375 (3 lines, text starts 66 px in, all lines inside the toast box, radius 999px).
- Plain toast (no icon): no icon cell, action 44 px at all widths, 215 x 56, text starts 20 px in.
- Multi-milestone toast (long copy): 1337 x 56 at 1440, 1000 x 68 at 1024 (2 lines), 343 x 248 at 375; every text rect inside the toast box, no letters clipped at the rounded caps; action 44 px, icon 44 x 44.
- Focus: toast action click opens the drawer, Escape closes it, `document.activeElement.id` is `starter-badge` at every width and theme; the toast is removed on click.

Screenshots (viewed: milestone 1440 light, milestone 375 dark, multi 375 light, plain 375 light, forced 500 375 dark; all others measured): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt89/out/{milestone,plain,multi,drawer}__<width>_<scheme>.png`, `forced{404,409,500}__375_dark.png`, `forced500__<width>_<scheme>.png`.

Step 3b:
- Swap targets: every `hx-target` selector on /accounts and /today matches exactly one element before and after the toast, drawer and failure flows (no mismatches reported).
- Failing saves: forced 404, 409, 500 on POST reconcile show a visible error flash ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side...") in the open dialog's page and the saved state is not shown; all widths and themes.
- No arithmetic or float in templates: `rg` over the touched templates (git diff main...HEAD under templates) for float, / 100, * 100 and set blocks: no match. The toast prints no money.
- Money formatting by currency and rendered number vs service: not applicable (no money printed by the toast; /accounts balance 70.00 PLN equals the reconciled amount entered).
- Duplicate ids after each swap: 0. HX-Trigger `toast` emitter (web/htmx.py) has the listener in app-toast.js; unchanged.
- Scratch data only.

Observation (not blocking): at 375 the long multi-milestone toast is a 248 px high pill (radius 999px), so it reads as an ellipse; text and icon stay inside, per the spec's wrap rule.

Findings:
- None. No layout, overflow, duplicate-id, console, request or failing-save finding.
