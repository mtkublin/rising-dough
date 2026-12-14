# Visual audit: starter art keyed per element, drawer close no longer blanks the card (T-MT96, #724)

Skill frontend-visual-audit at 38f0e80f. Scratch DB only (migrated, login user, one account and category; never data/budget.sqlite), one uvicorn, Chromium via Playwright, under the heavy lock. Change: starter-motion.js `sequence()` keys the last art state by `el.id || variant`, so the drawer art (no id, variant card) no longer shares "card" with the card art (#starter-art).

Routes: /today (Levi card, header badge, starter drawer). Per-frame (requestAnimationFrame) sampling of the computed opacity of #starter-art and the badge art.

| Route / state group | 1440 | 1024 | 375 |
|---------------------|------|------|-----|
| /today a: dormant at load, entry added, drawer opened (drawer shows bubbly) and closed, then badge/card sampled; motion on, reduced motion | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today a2: sleepy at load (entry yesterday), same flow | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today c: wake-up from dormant without drawer (T-MT88 lid blink-out) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today d: drawer open+close, then the card refetch (starter-changed) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today check-in forced 404/409/500 (375 light) | | | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, in light and dark (1440, 375; 1024 light), motion on and reduced motion. 60 captures (a, a2, c, fail) plus 20 (d), all 0.

## Behaviour checks
- a and a2 (drawer opened on a newer state than the card, then closed; 24 runs): #starter-art computed opacity stays 1 in every frame after close (min 1, 109 frames each), no frame without a card art. The badge art min is 0 in the dormant-to-bubbly badge swap with motion on (its own crossfade, unchanged).
- d (close, then card refetch dormant -> bubbly; 10 runs): motion on: lid-out on the card at about 32 ms, state swap at about 530 ms, then the 300 ms fade from 0 (min opacity 0 at the swap) - identical to c without any drawer, i.e. the T-MT88 wake-up design, not new. Reduced motion: swap within 82 ms, opacity stays 1. Card and badge agree (bubbly/bubbly) after the swap in all 10.
- c (wake-up, no drawer): lid-out at 24-51 ms, bubbly at 526-552 ms in all motion-on runs, none left over; reduced motion swaps at 23-56 ms with no lid-out.
- a, a2 without the refetch: after close the badge (refetched by the drawer close) is bubbly while the card still shows the state it loaded with; the audit inserts the entry in the DB without the starter-changed event a real posted entry sends, so card and badge sync in d. Not a defect of this change.
- Failing saves: forced 404, 409, 500 on POST /starter/checkins each show a visible alert ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side. Try again."); the covered pill is not shown.
- Swap targets: #starter-badge-slot, #starter-badge, #starter-checkin, #modal-root, #starter-art each match exactly 1 element in every capture; no duplicate ids.
- Templates: this item changes only starter-motion.js; rg float, "/ 100", "* 100", "set" over the touched templates (drawer.html, help-menu.html, base.html): none. No money on these surfaces. HX-Trigger: no emitter or listener added.

## Findings
- None blocking. Observation: with motion on, the wake-up fade starts from opacity 0 at the swap (as in T-MT88, MOTION-SPEC state change row), so a strict reading of "no blank frame" applies to the drawer-close path (opacity 1 throughout), not to the wake-up itself.
- Pre-existing, not from this change: at 375 a long multi-milestone toast wraps to 6 lines and the pill radius clips the first and last letters (see screenshot below).

Screenshots viewed: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/T-MT96/out/375-dark-mo-d-close-then-event-3t250.png (wake-up 250 ms: card still dormant during lid-out, toast). All PNGs: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/T-MT96/out and /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/T-MT96/out-main (names <width>-<theme>-<mo|rm>-<scenario>-<step>.png).

## UI review
LAYERS design-system=on: base-ui=on handoff=none (motion reference: docs/design/goals-starter/MOTION-SPEC.md rows "state change", "wake up")
CHECK-UI: PASS
ROUTES: /today[dormant load, real entry from the new-entry dialog (POST /transactions, starter-changed) and wake-up, drawer open, drawer close; stale card (entry outside the page) drawer open/close] x 1440/375 x light/dark, motion on and reduced motion (1024 covered by the audit above)
EVIDENCE: per-frame opacity of #starter-art (requestAnimationFrame). Drawer close: min 1, #starter-art present in every frame, all 8 width/theme/motion runs, both flows; card and badge agree (bubbly/bubbly) after close; 0 horizontalScroll, overflow, duplicate ids, console errors, request failures. Wake-up lid-out still plays (lid-out class from about 100 ms, swap at about 600-640 ms). Reduced motion: instant swap, opacity 1 throughout. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uir96/out (<width>-<theme>-<mo|rm>-<A|B|C>-<step>.png).
FINDINGS:
  - RETURN motion (MOTION-SPEC) /today[wake-up after a real posted entry, card refetch] @ 1440 light, 1440 dark, 375 light, 375 dark, motion on: at the state swap the Today card art fades in from opacity 0 over an empty slot (2 frames below 0.05 at 604-648 ms in every motion-on run; the dormant still is already removed), so the card shows no Levi for a moment. MOTION-SPEC "state change" expects an opacity crossfade between two stills (.rd-starter__swap: the outgoing still fades out while the incoming one fades in, never an empty slot); "wake up" expects lid blink-out, SVG swap, then the light flash climbing the dough, with no fade-from-empty. The same fade runs on the drawer and badge arts. Pre-existing since T-GS18d (d4174ff8), not introduced by T-MT96; raised per the review brief. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uir96/out/1440-light-mo-C-wake-fade0ms.png vs /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uir96/out/1440-light-mo-C-wake-fade150ms.png; src/budget_planner/web/static/rd/js/starter-motion.js:67)
    Split to #726 (orchestrator decision, run 381); T-MT96 scope passes. Closed for this item: the defect predates T-MT96 (T-GS18d) and is out of its change.
SUGGESTIONS:
  - T-MT96 itself is correct: closing the drawer never blanks the card art (min opacity 1 in every frame, 16 runs). If the crossfade fix is split out, this item can PASS as is.
  - The 375 long milestone toast clipping is pre-existing and owned by T-MT89 (out of scope).
VERDICT: PASS
