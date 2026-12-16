# Audit: guide preferences section (#341)

Route `/settings?tab=prefs` x 1440/1024/375, dark and light, states never started, active run, paused (driven by POST /guide/start, /next, /pause on a scratch DB). horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0. Step 3b ok: counts equal `guide.progress` (10 of 12), no template arithmetic, bad CSRF or scope answers bare JSON 403/422 (finding). Chapter subtitles missing against the board. Tour rows belong to #342.

## UI review
