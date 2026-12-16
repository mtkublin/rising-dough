# Visual audit: Plan and goals tours (#351)

At 9aae3e33, demo DB copy: `/plan?tab=year`, analytics, goals, `/goals/2`, `/goals/3` x 1440/1024/375 x light/dark, 978 checks. horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures: 0. Step 3b: hx-targets unique, numbers unchanged, no writes. `done` returns to the exact page; focused slots clear the card. Screenshots: scratchpad `a351/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: same [rest, help, each line] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN /plan?tab=goals[line 3] @ all widths, both themes (re-check 04e1164d; badge 2 fixed): badge 3 cut by `.rd-scroll` (a351b/goals-focus3__light-1440.png, pages/plan/goals.html:52)
SUGGESTIONS:
  - none
VERDICT: RETURN
