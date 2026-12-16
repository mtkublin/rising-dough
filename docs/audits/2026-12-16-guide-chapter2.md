# Visual audit: guide steps 2 and 3 (#344)

Skill run at 56a800d5 on `/accounts` (step 2 ring, dialog, cancelled, empty and forced-500 save, done + fed line, tour lines 2 and 3), light and dark at 1440, 1024, 375, demo copy with allocations (one over). Five signals 0 on 54 rows (expected 422 and forced 500 console lines excluded). Step 3b ok: copy exact, error shown, no toast, no template logic.

Re-audit e6af6cc2, `/accounts`, six themes x widths, signals 0: fixed cancelled line on reopen, hero row height (= baseline), slot 6, card over last row. Remaining: 375 slot 4 (reconcile) 0x0, no pin or hole.

Screenshots: scratchpad `a344b/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs from stacked #337/#338/#339)
ROUTES: /accounts[ring, dialog, cancelled, reopen, empty and 500 save, done + fed, tour] x 1440/1024/375 x light/dark
FINDINGS:
  - Decided (brief): "Name is required" error, all 6 lines listed, 375 slot 4 text-only (#347), dialog line at 1440 only (#337 pill).
  - RETURN handoff /accounts[cancelled] @ all widths, both themes: the board replaces the body with the cancelled line in body text; the app keeps the body and adds the line as the uppercase step caption, card taller, covers the empty-state CTA at 375 (a344b/s2-cancelled__light-375.png, fragments/guide/card.html:27,51).
  - RETURN UX /accounts[tour] @ 1440/1024/375, both themes: the card covers the slots; 1440 slots 4, 5 under it, 1024 slot 1 under it and 3-5 off screen, 375 slots 1, 2, 5 under it; a line click/tap does not bring its slot into view (375 scrolls it to centre, under the card) (u344/tour-click4__light-1024.png, u344/tour-click1__light-375.png, u344/probe.json, static/rd/js/guide-spotlight.js:135-136).
SUGGESTIONS:
  - Empty list: ring the empty-state `[ new account ]` CTA rather than the toolbar button (two buttons, ring on the quieter one).
  - Base: "1 accounts" in the hero count.
VERDICT: RETURN
