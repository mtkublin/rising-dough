# Visual audit: guide steps 2 and 3 (#344)

Skill run at 56a800d5 on `/accounts` (step 2 ring, dialog, cancelled, empty and forced-500 save, done + fed line, tour lines 2 and 3), light and dark at 1440, 1024, 375, demo copy with allocations (one over). Five signals 0 on 54 rows (expected 422 and forced 500 console lines excluded). Step 3b ok: copy exact, error shown, no toast, no template logic.

Re-audit e6af6cc2, `/accounts`, six themes x widths, signals 0: fixed cancelled line on reopen, hero row height (= baseline), slot 6, card over last row. Remaining: 375 slot 4 (reconcile) 0x0, no pin or hole.

Screenshots: scratchpad `a344b/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs from stacked #337/#338/#339)
ROUTES: /accounts[empty ring, cancelled, tour lines 1-6 focus/tap/hover] x 1440/1024/375 x light/dark
FINDINGS:
  - Decided (brief): "Name is required", 6 lines, 375 slot 4 text-only (#347), dialog line 1440 only.
  - Fixed: cancelled line replaces the body as body text (matches board); every slot lands fully visible above the card on focus/tap; hover never scrolls; empty list rings only the empty-state CTA. Five diagnostics 0 on all 18 captures.
  - RETURN UX /accounts[cancelled] @ 375, both themes: opening the dialog resets scroll to 0 and the close does not re-centre the ring, so the card covers the lower half of the ringed `[ new account ]` (u344r/cancelled__light-375.png, static/rd/js/guide.js:70-73).
SUGGESTIONS:
  - 1024: slot pins 4, 5 clip at the table top.
  - Base: "1 accounts" in the hero count.
VERDICT: RETURN
