# Visual audit: Plan and goals tours (#351)

At 9aae3e33, demo DB copy: `/plan?tab=year`, analytics, goals, `/goals/2`, `/goals/3` x 1440/1024/375 x light/dark, 978 checks. horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures: 0. Step 3b: hx-targets unique, numbers unchanged, no writes. `done` returns to the exact page; focused slots clear the card. Screenshots: scratchpad `a351/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: same [rest, help, each line] x 1440/1024/375 x light/dark
FINDINGS:
  - closed: badge 3 over ⋮ (goals line 3) is the run-wide corner-pin deviation (PR #734, fix #357); intent kept (a351c/goals-focus3__light-1440.png)
SUGGESTIONS:
  - none
VERDICT: PASS
