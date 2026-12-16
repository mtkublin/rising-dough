# Visual audit: guide entry (#340)

Skill run, scratch DB, new user, driven through the app: `/today` as Meet Levi, welcome, welcome plain, later, paused, stop confirm, at 1440, 1024, 375, light and dark. Each of the 6 rows: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0.

Step 3b: no template arithmetic; flags and step number match the service; `not now` 403/500 and stop-confirm 500 show errors. Minor: welcome `later` 404/409/500 shows no in-app error.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: /today[meet-levi, welcome, welcome-plain, later, later-fail 404/409/500, paused, stop-confirm] x 1440/1024/375 x light/dark; shots /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4120e2e7-fe07-4da3-a0cc-5aa72884aebd/scratchpad/shots
FINDINGS:
  - RETURN handoff /today[welcome] @ all, both: literal "+" before the Levi line; board has none (welcome__1440-light.png, web/guide_copy.py:244)
  - RETURN handoff /today[later, paused] @ all, both: notice above the hero; boards draw it at the top of the panel below it, not a recorded deviation (later__375-light.png, pages/today/index.html:38)
  - RETURN base-ui /today[stop-confirm] @ all, both: hand-rolled body without the band, title cramped at the top edge, small band title; the board and sibling confirms use the dialog macro's confirm variant (stop-confirm__1440-dark.png, fragments/guide/stop-confirm.html:4)
SUGGESTIONS:
  - Failed later (X, Esc): flash shows, dialog closes, welcome returns on reload: fine.
VERDICT: RETURN
