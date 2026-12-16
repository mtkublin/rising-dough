# Audit: guide preferences section (#341)

Route `/settings?tab=prefs` x 1440/1024/375, dark and light, states never started, active run, paused (driven by POST /guide/start, /next, /pause on a scratch DB). horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0. Step 3b ok: counts equal `guide.progress` (10 of 12), no template arithmetic, bad CSRF or scope answers bare JSON 403/422 (finding). Chapter subtitles missing against the board. Tour rows belong to #342.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide,docs/design/guide/
CHECK-UI: PASS
ROUTES: /settings?tab=prefs[never, in progress, paused, chapter done, bad scope] x 1440/1024/375 x light/dark
FINDINGS: none at 4ee30d17; diagnostics 0 on every capture, count equals `guide.progress`, bad scope shows the error flash, focus visible, targets 44 px. Board count beside the title is under it: PR lists it under Design deviations.
SUGGESTIONS:
  - `start over` sits a button padding right of the rows.
  - 375: resume left-aligned, board aligns right.
  - Never started: only `start over` is offered.
VERDICT: PASS
