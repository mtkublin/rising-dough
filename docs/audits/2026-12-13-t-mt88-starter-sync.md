# Visual audit: Levi wake-up lid blink-out and card/badge state sync (T-MT88, #685)

Skill frontend-visual-audit at 98a0a2c0. Scratch DB only (migrated, login user, one account and category; never data/budget.sqlite), one uvicorn, Chromium via Playwright, under the heavy lock. Design ref: MOTION-SPEC (wake up row), docs/design/specs/starter-followups-3.8.1.md.

Routes: /today (Levi card, header badge, drawer). States per run: A1 dormant, A2 dormant drawer open, A3 wake-up 250 ms after the trigger (inside the 500 ms lid-out), A4 awake, A5 awake drawer, B1 before check-in, B2 checked in, B3 checked-in drawer, B4 after undo, C failing check-in (404, 409, 500 forced with page.route). Each at 1440, 1024, 375 x light, dark x motion on, reduced motion = 120 captures.

| Route / state group | 1440 | 1024 | 375 |
|---------------------|------|------|-----|
| /today A1-A5 (wake-up, drawer), motion on and reduced | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today B1-B4 (check-in, drawer, undo), motion on and reduced | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today C (forced 404/409/500 on check-in) | 0/0/0/3*/0 | 0/0/0/3*/0 | 0/0/0/3*/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light and dark and with reduced motion. *The three console lines are Chrome's "Failed to load resource" for the provoked 404, 409 and 500; every other state has 0.

## Behaviour checks
- Wake-up, motion on (all widths, both themes): the card art (#starter-art) gets rd-starter--lid-out while still data-state=dormant (first seen at 21-31 ms), the state changes to bubbly 504-506 ms later (swap waited 500 ms, then the crossfade); no lid-out class remains afterwards. At 250 ms the screenshot shows the card still dormant.
- Wake-up, reduced motion: the card swaps within 28-44 ms, no lid-out class at all.
- Check-in and undo: card and badge data-state equal in all 24 check-in/undo runs (rising/rising, including after undo); POST 200; no lid-out class on a check-in. Covered line "today's covered", toast and undo render; after undo the check-in button returns.
- Failing saves: forced 404, 409, 500 on POST /starter/checkins each show a visible alert "That item was not found...", "That item changed in the meantime...", "Something went wrong on our side. Try again."; the covered pill is not shown (0).
- Swap targets: #starter-badge-slot, #starter-badge, #starter-checkin, #modal-root, #starter-art each match exactly 1 element in all 120 captures (before and after swaps); no duplicate ids.
- Templates: no template changed in this commit; rg float, "/ 100", "* 100", "set" over fragments/today/starter-*.html and fragments/starter/*.html: none. No money on these surfaces. HX-Trigger: no emitter or listener added (starter-changed only).

## Findings
- None blocking. Observation (non-blocking, per MOTION-SPEC the lid blink is on the card art): with motion on, the header badge is a separate response and swaps to the awake state about 500 ms before the card art (1440/1024: no lid-out on the badge, state change at ~15 ms; 375: badge lid-out then swap at +10 ms), so for 500 ms the badge shows bubbly while the card still shows dormant. After the swap both agree.

Screenshots viewed: 375 dark A3 wake-up at 250 ms (card dormant, header badge awake, toast), 1440 light B2 checked-in (card rising, covered pill, undo, toast). All PNGs: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/out (names <width>-<theme>-<mo|rm>-<state>.png; mo = motion on, rm = reduced motion).

## UI review
LAYERS design-system=on: base-ui=on handoff=none (design ref named in the brief: docs/design/goals-starter/MOTION-SPEC.md "wake up" and "state change" rows)
CHECK-UI: PASS
ROUTES: /today[dormant, wake-up motion on, wake-up reduced motion, wake-up after drawer open/close, awake, check-in, undo, failing check-in 500] x 1440/1024/375 x light/dark
FINDINGS:
  - none. Wake-up with motion on (12 runs): both outgoing dormant arts get rd-starter--lid-out at 22-62 ms, both swaps carry swapOverride "outerHTML swap:500ms", card and badge go bubbly together at 531-553 ms (at most 22 ms apart), then the crossfade; the lid cells' opacity steps 1 -> 0 left to right (frames: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/1440-light-mo-wake-300.png lid half gone, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/1440-dark-mo-wake-450.png crossfade, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/375-dark-mo-wake-650.png awake). Reduced motion: no lid-out, no override, swap at 27-46 ms, lid opacity stays 1. Check-in and undo: card = badge (rising/rising) at 1440 and 375, light and dark. Failing check-in 500: visible alert "Something went wrong on our side. Try again.", button stays unsaved (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/375-light-mo-fail500.png). Touch targets: check-in button 44 px high, badge 44 x 44. Tab order: badge, check-in button and undo are reachable in reading order with a visible focus style.
  - Auditor's observation (badge awake about 500 ms before the card art): not reproduced on the real path; in all 12 motion runs the badge swap waits too (the badge art has no lid group, so its lid-out is invisible and it just stays dormant for 500 ms). It happens only when the drawer was opened and closed first in the audit harness, where the drawer-close badge refetch syncs milestones that the harness deleted, so the badge is already bubbly before the wake-up (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/drawerclosed-1440.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/wake250-drawer1-1440.png). MOTION-SPEC's wake-up row names the lid layer, which only the card art has; no change needed.
SUGGESTIONS:
  - Pre-existing, not from this change: right after the drawer closes, the card art is blank for a moment (sequence() in starter-motion.js keys seen state by variant, and the drawer art shares the card variant) (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/drawerclosed-1440.png). Possible follow-up: key the seen state by element (id) instead of by variant.
  - Pre-existing toast: at 375 a long multi-milestone toast wraps to 6 lines and the pill radius clips the first and last letters ("ar on the counter", /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uirev88/out/375-dark-mo-wake-450.png). The state comes from the harness (all milestones at once) but could happen for a new user; a smaller radius when the toast wraps would avoid it.
VERDICT: PASS
