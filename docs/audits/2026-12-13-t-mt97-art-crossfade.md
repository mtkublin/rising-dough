# Visual audit: Levi art state change as a two-still crossfade (T-MT97, #726)

Skill frontend-visual-audit at 89c5e176. Scratch DB only (migrated, one login user; never data/budget.sqlite), one uvicorn, Chromium via Playwright, under the heavy lock. Files changed: starter-motion.js, starter-motion.css (no template).

Routes: /today (Levi card, header badge, drawer). Flows, each sampled every animation frame for 2.6 s: A wake-up after a real posted entry (card + badge), B check-in (card + badge sleepy to rising), C stale-card drawer open then close (card art sleepy to bubbly), D wake-up with the drawer open. 1440, 1024, 375 x light, dark x motion on and reduced motion = 96 captures plus 24 mid-fade frames.

| Route / flow | 1440 | 1024 | 375 |
|--------------|------|------|-----|
| /today A, B, C, D, motion on and reduced, light and dark | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, all 0 in every capture (a second run of B at 1024 and 1440 also 0).

## Behaviour checks (per-frame sampler, 48 flow runs)
- Art slot never empty: #starter-art and the badge art exist, have a box and an svg in every sampled frame, in all runs (min count 1, visible 1).
- Clone: .rd-starter__swap is aria-hidden="true" and has no id in every frame (0 violations); it fades from opacity 1 to about 0 while the new still stays at opacity 1 (new-still opacity min 1); 16-22 frames of overlap, about 300 ms; 0 leftover .rd-starter__swap nodes 2.6 s later; wake-up clone appears after the 500 ms lid blink-out (first clone at 526-571 ms).
- Reduced motion: no clone in any of the 24 reduced-motion runs, state swaps at once.
- Alignment (clone box vs new still box, every frame): equal within 0.2 px for A, C, D. B (check-in) shows 0.5 px at 1440 and 1024 (the card grows a line). See finding.

## Step 3b
- Swap targets #starter-badge-slot, #starter-badge, #starter-checkin, #modal-root, #starter-art each match exactly 1 element in all captures; no duplicate ids after swaps.
- No template changed; no new HX-Trigger emitter or listener; no money on these surfaces; failing saves unchanged (covered by T-MT88 audit); rg float, "/ 100", "* 100" over the starter templates: none.

## Findings
- B check-in, one frame near 100-120 ms: the clone sits where the old still was, but the new still is still in another place. Run 1 at 1024 dark: clone/new box delta 729 px (badge: clone at 752,20, new still at 23,44) and in the same frame the card clone is 11 px off (clone top 1217, new 1206). Run 2 reproduced it at 1024 light (same numbers), so it is intermittent, not a one-off. Cause by reading: crossfade() copies el.offsetLeft/offsetTop/offsetWidth once at htmx:afterSwap, while the card/badge/check-in swaps (separate responses) are still reflowing the page. The clone is then positioned for a layout that moves one frame later; the card shows a permanent 0.5 px residue after the "today's covered" line is added. Visible effect, at most one frame of the fading clone displaced. Suggested fix (implementer): position the clone with a rect-relative approach that follows the new still (e.g. wrap in a grid/stack shared by both stills, or re-measure in requestAnimationFrame), then re-audit B at 1024.
- Pre-existing, not this change: multi-milestone toast clips at 375 (seen in T-MT88).

Screenshots viewed: 1024 dark B check-in mid-fade, 375 light A wake-up mid-fade. All PNGs: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/out (names <width>-<theme>-mo-<flow>-midfade.png and -after.png; mo = motion on, rm = reduced motion). Data: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/T-MT97/result.json, result2.json.
