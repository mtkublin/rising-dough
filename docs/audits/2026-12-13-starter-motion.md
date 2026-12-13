# Visual audit: starter motion (T-GS18d, #300)

Skill frontend-visual-audit at d4174ff8: scratch demo.sqlite copy, Chromium, heavy lock; 1440, 1024, 375 x light, dark x reduced motion off, on. Handoff: MOTION-SPEC.md, static/js/starter-motion.js.

| Route | 1440 | 1024 | 375 |
|-------|------|------|-----|
| /today check-in (POST /starter/checkins, undo, forced 404/409/500) | pass | pass | pass |
| /ledger (module loaded, no card) | pass | pass | pass |

Every run: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0 (beside the 3 forced-error notes), requestFailures=0.

Motion: badge `.rd-starter--fed` added about 150 ms after the click, removed on animationend; every animation is opacity only; reduced motion adds no class, getAnimations()==0. CSS on /today 42,645 B gzip (budget 51,200); starter-motion.js 1,024 B gzip.

Step 3b: #starter-checkin, #starter-art, #starter-badge, #starter-live, #modal-root match once before and after swaps; forced 404/409/500 show a visible alert; templates add only a data-fed conditional and a script tag; starter-changed has emitters and listeners.

Findings:
- Card fed flash missing. RESOLVED: seed-specific (a check-in feeds only with a real entry in the last 14 days, S1.3); e2e pins it (33b93c14).
- Wake-up not exercised. COVERED: the check-in control refetch answers `#starter-art` out of band (e92867ed, contract test); e2e wake and reduced-motion tests (33b93c14); browser sweep below.

Screenshots: scratchpad gs18d/out (`A1-initial` to `A5-ledger`, `B1-dormant`).

## Design deviations
- HTMX swaps the dormant art before the motion module sees it: no lid blink-out; the new still fades in over 300 ms; the flash follows. Lid blink-out before swap tracked in follow-up #685 (T-MT85). The unreachable `.rd-starter__lid` rule is removed from starter-motion.css.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/MOTION-SPEC.md,docs/design/goals-starter/pages/starter/drawer.html,docs/design/goals-starter/pages/today/milestone-toast.html,docs/design/goals-starter/pages/today/today--milestone-toast.html,docs/design/goals-starter/static/js/starter-motion.js
CHECK-UI: PASS (HINT new-component .rd-sdrawer, .rd-feeds, .rd-feed, .rd-milestones, .rd-milestone: T-GS18b drawer, handoff drawer.html)
ROUTES: /today[fed: check-in, card + badge] /today[dormant, real entry, wake] x motion off/on x 1440/1024/375 x light/dark (24 runs at d87e43bc)
Evidence (scratchpad uireview: out/ fed, wake/ wake, probe/strip.png frames): fed on card and badge, wake on card and badge (dormant to sleepy together), one-shot classes gone after 2 s, one #starter-art; reduced motion: no class, 0 animations; only opacity on Levi (transform only on the milestone `.rd-toast`); five signals 0 on every run; dark legible.
FINDINGS:
  - RETURN handoff /today[wake] @ 1440/1024/375 light+dark: MOTION-SPEC "wake up" blinks the lid out (500 ms) before the swap; "state change" crossfades two stills. HTMX has already replaced the dormant art at htmx:afterSwap; the awake art has no `.rd-starter__lid`, so starter-motion.css:128 never matches: the awake still fades in from blank, then the flash. Not in the run PR `## Design deviations` ("none yet"). (uireview/probe/strip.png; static/rd/js/starter-motion.js:28-38). Fix: list it there ("HTMX swaps the dormant art before the motion module sees it: no lid blink-out; the new still fades in over 300 ms; the flash climbs from 500 ms") and drop the dead lid rule, or play `.rd-starter--waking` on the outgoing node in htmx:beforeSwap and swap after 500 ms.
SUGGESTIONS:
  - Pre-existing: after the demo check-in the badge reads overflowing, the card bubbly (out/fed-*-3-after.png): the control refetch reads the card while the badge refetch syncs. Follow-up.
  - On wake the badge gets fed and waking at once; skip fed when waking.
VERDICT: RETURN
