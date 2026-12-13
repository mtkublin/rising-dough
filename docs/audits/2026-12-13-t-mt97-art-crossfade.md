# Visual audit: Levi art state change as a two-still crossfade (T-MT97, #726)

Skill frontend-visual-audit at 89c5e176, then re-run in full on 53ddca31 (clone positioned by WAAPI keyframes): the numbers below are from the 53ddca31 run (132 captures, check-in flow run 3 times per config). Scratch DB only (migrated, one login user; never data/budget.sqlite), one uvicorn, Chromium via Playwright, under the heavy lock. Files changed: starter-motion.js, starter-motion.css (no template).

Routes: /today (Levi card, header badge, drawer). Flows, each sampled every animation frame for 2.6 s: A wake-up after a real posted entry (card + badge), B check-in (card + badge sleepy to rising), C stale-card drawer open then close (card art sleepy to bubbly), D wake-up with the drawer open. 1440, 1024, 375 x light, dark x motion on and reduced motion = 96 captures plus 24 mid-fade frames.

| Route / flow | 1440 | 1024 | 375 |
|--------------|------|------|-----|
| /today A, B, C, D, motion on and reduced, light and dark | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, all 0 in every capture of all three runs (data: result.json, result2.json on 89c5e176, result3.json on 53ddca31).

## Behaviour checks (per-frame sampler, 48 flow runs)
- Art slot never empty: #starter-art and the badge art exist, have a box and an svg in every sampled frame, in all runs (min count 1, visible 1).
- Clone: .rd-starter__swap is aria-hidden="true" and has no id in every frame (0 violations); it fades from opacity 1 to about 0 while the new still stays at opacity 1 (new-still opacity min 1); 16-22 frames of overlap, about 300 ms; 0 leftover .rd-starter__swap nodes 2.6 s later; wake-up clone appears after the 500 ms lid blink-out (first clone at 526-571 ms).
- Reduced motion: no clone in any of the 24 reduced-motion runs, state swaps at once.
- Alignment (clone box vs new still box, every frame): equal within 0.2 px for A, C, D. B (check-in) shows 0.5 px at 1440 and 1024 (the card grows a line). See finding.

## Step 3b
- Swap targets #starter-badge-slot, #starter-badge, #starter-checkin, #modal-root, #starter-art each match exactly 1 element in all captures; no duplicate ids after swaps.
- No template changed; no new HX-Trigger emitter or listener; no money on these surfaces; failing saves unchanged (covered by T-MT88 audit); rg float, "/ 100", "* 100" over the starter templates: none.

## Findings
- STILL PRESENT on 53ddca31 (8 of 18 check-in runs, all widths, light and dark): in one frame at 84-127 ms after the check-in the clone box differs from the new still's box: badge clone vs new still delta 729 px at 1024 (clone 752,20; new still 23,44), 1089 px at 1440 (clone 1112,20), 251 px at 375; the card clone is 11 px off in the same frame (clone top 1217, new 1206). The new badge still is momentarily at (23,44) (or the matching offset at 375) while the clone is at the slot position, so one frame shows two stills far apart. Wake-up, drawer close and drawer-open wake-up stay within 0.2 px (check-in 0.5 px at rest). Changing from el.style to keyframes did not change it: the box is still read once at htmx:afterSwap, before the card/badge/check-in swaps have settled. Suggested fix: place the clone from a measurement taken after layout settles (requestAnimationFrame, or on htmx:afterSettle), or stack both stills in one shared grid cell so the clone follows the new still.
- Unchanged and fine on 53ddca31: art slot never empty (0 empty frames), clone has no id and is aria-hidden (0 violations), fades 1 to about 0 with the new still at opacity 1, 0 leftover .rd-starter__swap nodes, reduced motion 0 clones in 36 runs, 0 diagnostics.
- Pre-existing, not this change: multi-milestone toast clips at 375 (seen in T-MT88).

Screenshots viewed: 1024 dark B check-in mid-fade, 375 light A wake-up mid-fade. All PNGs: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/out (names <width>-<theme>-mo-<flow>-midfade.png and -after.png; mo = motion on, rm = reduced motion). Data: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/T-MT97/result.json, result2.json.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (design reference: docs/design/goals-starter/MOTION-SPEC.md "state change", "wake up")
CHECK-UI: PASS
ROUTES: /today[wake-up A, check-in B x2, stale card drawer close C], /ledger[new entry saved through the dialog E: badge wakes], /plan[badge wake] x 1440/1024/375 x light/dark, motion on and reduced (base comparison: base JS/CSS at 1440 and 375 light)
FINDINGS:
  - RETURN design-system /ledger[E, real entry saved in the new-entry dialog] @ 375 light and dark, and /ledger, /plan @ 1440, 1024 light and dark: the crossfade clone is not overlaid. `.rd-starter__swap` gets `position: absolute` only from starter-motion.css, which is page-scoped (Today, drawer, welcome, dev components); the header badge (base.html, every page) is cloned on every page, and the WAAPI left/top do nothing on a static box. For the 300 ms fade the header shows two jars side by side: the new badge pushed left out of its ring, the old (lidded dormant) still beside it overflowing into the menu button (computed position static in 18-19 frames per run; new badge x 259 vs clone 289 at 375, new badge shifts 15 px at 1024). Base fades the one still in place, so this is a regression; it breaks "no jump/shift" and the issue's badge AC. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/rv97/out/crop-head-375-light-mo-E-mid0.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/rv97/out/crop-head-375-dark-mo-E-mid0.png, full: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/rv97/out/head-375-light-mo-E-mid0.png; src/budget_planner/web/static/rd/css/components/starter-motion.css:155, src/budget_planner/web/static/rd/js/starter-motion.js:70). Fix: put the swap rule where the badge's CSS is global (or skip the clone when starter-motion.css is absent), and add an e2e case for the badge crossfade off Today.
SUGGESTIONS:
  - Deviation "new still at 1 under a fading old still" vs MOTION-SPEC "opacity crossfade": accepted. On Today the mid-fade frames show one jar blending old into new, aligned (0 frames off by more than 1 px in 24 motion-on check-in, wake and drawer-close runs at 1440/1024/375 light and dark; the clone is aria-hidden, has no id, 0 left after the fade; slot opacity min 1, base min 0). Reads as the spec's crossfade; intent unchanged. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/rv97/out/crop-card.png)
  - The author's one-frame check-in misplacement (audit Findings above) did not reproduce in my 12 motion-on check-in runs; measuring the box in a requestAnimationFrame after settle would rule it out.
  - The clone restarts its idle loops from 0 (it is a fresh .rd-starter), so its sheen/blink phase can jump in the first frame; cancelling the clone's animations (getAnimations({subtree:true}) at their current time) would freeze the old still as it was.
  - Pre-existing, not this change: off Today the lid blink-out (T-MT88) has no CSS either (starter-motion.css absent), so the wake-up waits 500 ms with no visible blink.
VERDICT: RETURN
