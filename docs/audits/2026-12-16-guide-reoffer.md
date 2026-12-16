# Visual audit: guide re-offer (#354)

Skill run, scratch DB `/tmp/scratch-354.sqlite` (demo copy, budget/planned/goals cleared; guide finished at version 1). The app is a throwaway copy under `/tmp` with GUIDE_VERSION 2 and budget/planned/goal changed in 2; the worktree is unedited. `/today`: notice, not now (and reload), show me what's new, at 1440, 1024, 375, light and dark. Each of 42 rows: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0 (forced-failure rows show only the expected 4xx/5xx lines).

Step 3b: text exact, no template arithmetic; `not now` 404/409/500 shows an error. Minor: `show me` 500 shows a bare error page; card reads 6/12.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide,docs/design/guide/,docs/design/specs/guide.md
CHECK-UI: PASS (HINTs are the #337 guide CSS already on the base)
ROUTES: /today[notice, not now, reload, take, not-now 500, take 500], /plan[after take] x 1440/1024/375 x light/dark
FINDINGS:
  - none. Card `6/12 · give it a shape` after take matches the board: `today-reoffer` links to `steps/08-upcoming--do`, which draws `8/12`, not a re-offer count. Notice is the #340 `rd-guide-notice` with the same actions; both themes legible.
SUGGESTIONS:
  - `not now` as quiet button, not the board's link (recorded deviation).
  - `show me` 500 shows a bare error page (being fixed in parallel).
VERDICT: PASS
