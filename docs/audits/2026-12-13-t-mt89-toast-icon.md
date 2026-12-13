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
Reviewed at 3d89f89e + c7e07fda. Shots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt89-uir/out/`. Measured (light = dark), board vs app: text starts 66 vs 78 px from the toast edge, text to action 16 vs 28 px (1440, 1024, 375); 3-line milestone toast 72 vs 88 px high (390 board, 375 app). Icon 44 x 44 and action 44 px at every width; focus is on #starter-badge (focus-visible ring drawn) after Enter on `milestones` and Escape; no console errors.
FINDINGS:
  - RETURN handoff /accounts[milestone toast] and /today[undo toast] @ 1440, 1024, 375 light+dark: `.rd-toast__text` padding (space-2 space-3) moves the text of every toast 12 px off the icon/start and 12 px further from the action, and adds 16 px height when it wraps; the spec says "Other toasts unchanged" and the Toast--A boards draw the text 16 px from the icon and the action. The stated deviation (long text) does not cover one-line or plain toasts, and it does not fix the long toast either (next finding). (milestone_crop__1440_dark.png vs pkg__1440_dark.png, milestone__375_light.png vs pkg__375_light.png, plain__375_light.png; src/budget_planner/web/static/rd/css/components/feedback.css:131-135)
  - RETURN design-system /today[multi-milestone toast] @ 375 light+dark: the joined multi-milestone toast (real: badge_response joins every announced milestone) is a 343 x 248 radius-pill ellipse with an 11-line, ~120 px text column; in dark it is a large light blob over the page. Decision on the auditor's question: not acceptable. Fix with existing tokens only: in feedback.css set `.rd-toast { border-radius: var(--radius-lg); }` (28 px = half the 56 px one-line toast, so every one-line toast still renders as the same pill; a wrapped toast becomes a rounded rectangle whose corners clear the text) and drop the `padding` line from `.rd-toast__text` (keep `min-width: 0` and `overflow-wrap: anywhere`); list it under Design deviations (a wrapped toast of 3+ lines has 28 px corners where the 390 board's 72 px toast has 36). (multi_crop__375_light.png, multi_crop__375_dark.png; preview of the fix: multi_radiuslg__375_dark.png; feedback.css:122 .rd-toast border-radius)
SUGGESTIONS:
  - Designer follow-up: at 375 a long toast could drop the action under the text (or cap the message and leave detail to the drawer) so the column is not ~120 px wide; that is new layout, not for this item.
  - The "Already in sync" flash at /accounts after a reconcile sits above the net-worth card on phone together with the toast: two confirmations for one action (pre-existing).
VERDICT: RETURN
