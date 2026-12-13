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
