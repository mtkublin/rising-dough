# Visual audit: guide re-offer (#354)

Skill run, scratch DB `/tmp/scratch-354.sqlite` (demo copy, budget/planned/goals cleared; guide finished at version 1). The app is a throwaway copy under `/tmp` with GUIDE_VERSION 2 and budget/planned/goal changed in 2; the worktree is unedited. `/today`: notice, not now (and reload), show me what's new, at 1440, 1024, 375, light and dark. Each of 42 rows: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0 (forced-failure rows show only the expected 4xx/5xx lines).

Step 3b: text exact, no template arithmetic; `not now` 404/409/500 shows an error. Minor: `show me` 500 shows a bare error page; card reads 6/12.

## UI review
