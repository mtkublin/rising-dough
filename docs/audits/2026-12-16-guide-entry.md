# Visual audit: guide entry (#340)

Skill run, scratch DB, new user, driven through the app: `/today` as Meet Levi, welcome, welcome plain, later, paused, stop confirm, at 1440, 1024, 375, light and dark. Each of the 6 rows: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0.

Step 3b: no template arithmetic; flags and step number match the service; `not now` 403/500 and stop-confirm 500 show errors. Minor: welcome `later` 404/409/500 shows no in-app error.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: /today[welcome, later, paused, stop-confirm] x 1440/1024/375 x light/dark; diagnostics 0
FINDINGS:
  - RETURN base-ui /today[stop-confirm] @ all, both: submit answers 403 invalid_csrf, guide stays paused; form has no token, no hx_post (stop-submit-403__1440-light.png, fragments/guide/stop-confirm.html:7)
  - RETURN handoff /today[later, paused] @ all, both: panel's negative top margin covers the notice's lower edge; move it into the panel's first row, full width (later__1440-light.png, pages/today/index.html:38)
SUGGESTIONS:
  - Levi line fixed. Primary stop matches goal-archive; list it under Design deviations.
VERDICT: RETURN
