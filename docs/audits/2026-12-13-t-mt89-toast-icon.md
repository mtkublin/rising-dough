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

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/starter-followups-3.8.1.md
CHECK-UI: PASS (HINT new-template fragments/starter/toast-icon.html: the spec's toast icon cell, covered by the handoff)
ROUTES: /accounts[milestone toast, action by keyboard, drawer closed], /today[undo toast, multi-milestone toast], package toast/milestone (390, 1440) x 1440/1024/375 x light/dark
History: round 1 at 35ce4d0d RETURN: (1) `.rd-toast__text` padding moved every toast's text 12 px off the Toast--A spacing; (2) the 375 multi-milestone toast was a 343 x 248 pill ellipse. Fix asked: `.rd-toast` radius `--radius-lg`, no text padding.
Round 2 at 7a5a79c6 (fix applied exactly), shots `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt89-uir/out2/`. Board vs app (light = dark): text 66 vs 66 px from the edge, 16 vs 16 px to the action at 1440, 1024, 375; 3-line milestone toast 72 vs 72 px high (390 board, 375 app). One-line toasts are 56 px with 28 px corners, so they still render as the pill. Undo toast: text 20 px in, 16 px to `undo`, one line at 375, as on the base CSS. Multi-milestone toast at 375: 343 x 232 rounded rectangle, every line clear of the corners, legible in both themes. Icon 44 x 44, action 44 px everywhere; focus on #starter-badge (ring drawn) after Enter on `milestones` then Escape; no console errors.
FINDINGS:
  - Round 1 findings closed at 7a5a79c6 (measurements above; milestone_crop__1440_light.png, milestone__375_light.png, plain__375_dark.png, multi_crop__375_{light,dark}.png).
  - Design deviation for the PR (from this fix): a wrapped toast has 28 px corners (`--radius-lg`) where a tall pill would be rounder; a 3-line toast at 375 has 28 px corners where the board's has 36.
SUGGESTIONS:
  - At 375 the multi-milestone text column is ~120 px wide (11 lines); the long-toast layout is filed as #725 (out of scope).
  - The "Already in sync" flash plus the toast after a reconcile on phone confirm one action twice (pre-existing).
VERDICT: PASS
