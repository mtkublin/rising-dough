# Visual audit: starter motion (T-GS18d, #300)

Skill frontend-visual-audit at d4174ff8, scratch copy of demo.sqlite (migrated, login user, starter launched by one GET /starter/badge), uvicorn per run, Chromium, under the heavy lock. 12 runs: 1440, 1024, 375 x light, dark x reduced motion off, on (emulated `prefers-reduced-motion`). Handoff: docs/design/goals-starter/MOTION-SPEC.md, static/js/starter-motion.js.

Routes: /today (check-in feed: `POST /starter/checkins`, undo, forced 404/409/500), /ledger (no card present, starter-motion.js loaded from base.html).

| Route | 1440 | 1024 | 375 |
|-------|------|------|-----|
| /today initial and after check-in, light and dark, motion on and off | pass | pass | pass |
| /ledger, light and dark, motion on and off | pass | pass | pass |

Every run, every stage: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0. The only console lines are the 3 browser notes for the forced 404/409/500 answers per run (counted apart).

Motion evidence (document.getAnimations() sampled every frame during and after a check-in, motion on):
- Badge: `.rd-starter--fed` added 143-153 ms after the click (302 ms at 375 light), removed at about 1100 ms (animationend); 0 `.rd-starter--fed` left after 2.6 s. Animation `rd-starter-flash`, opacity only, 700 ms, 1 iteration.
- All animations seen (idle loops erode, fringe, rise, blink, bubble; the one-shot flash; htmx/WAAPI fades) animate only opacity. No other property animated.
- Reduced motion ON (matchMedia true): no fed class ever added, document.getAnimations().length == 0 after the feed, in all 6 runs. Motion OFF runs: 56 running (idle loops).
- Stylesheets on /today (gzip -9 per file): app.bundle.css 36,702 + overrides.css 3,568 + starter-motion.css 2,375 = 42,645 B vs the 51,200 budget. starter-motion.js: 2,120 B raw, 1,024 B gzip (module loaded on every page).

Not covered (could not be seeded in the time box):
- Dormant to awake wake-up (`.rd-starter--waking`) and the 300 ms state-change crossfade. A dormant starter was seeded (card and badge dormant) but waking needs a real transaction; the new-entry dialog save returned 422 under automation (category not selected), so Levi never woke. The state-change path of starter-motion.js is unverified in a browser here.
- Card fed flash: the Levi card never got `.rd-starter--fed` (see finding).

Step 3b:
- Swap targets: #starter-checkin, #starter-art, #starter-badge, #starter-live, #modal-root each match exactly 1 element before and after the swap (all 12 runs). Duplicate ids 0 after the swap.
- Failing saves: forced 404, 409 and 500 on POST /starter/checkins each show a visible alert ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side. Try again.") and the control stays on the open button.
- Templates: the diff to starter-art.html and base.html adds only a `data-fed` conditional and a script tag; no float, / 100, * 100, set. No money on these fragments.
- Events: starter-changed unchanged (emitted by the mutations, listened to by the badge and control).

Findings:
- Card fed flash missing (Behavior, triage): after a check-in the swapped-in `#starter-art` has no `data-fed` while the header badge has it and flashes. MOTION-SPEC "fed" asks for the flash on card and badge. `starter-art.html:7` emits data-fed only when `fed` is true; `fed` is `card.fed_today` in `starter_view.control_response`, false here although the badge sees an unseen feed. Decide whether fed_today should be true after a check-in or the card should follow the badge.
- Wake-up and crossfade not exercised (see above).

Screenshots (scratchpad gs18d/out, `<tag>-A1-initial`, `A2-mid`, `A3-after`, `A4-fail404/409/500`, `A5-ledger`, `B1-dormant`): viewed 375 dark after-feed full page; card, goals and upcoming render without overflow.
