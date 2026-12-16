# Visual audit: Plan and goals tours (#351)

At 9aae3e33, demo DB copy: `/plan?tab=year`, analytics, goals, `/goals/2`, `/goals/3` x 1440/1024/375 x light/dark, 978 checks. horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures: 0. Step 3b: hx-targets unique, numbers unchanged, no writes. `done` returns to the exact page; focused slots clear the card. Screenshots: scratchpad `a351/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: same [rest, help, each line] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /plan?tab=goals[line 3] @ all widths, both themes (e36c88d3; badge whole): badge 3 now hides the ⋮ glyph; board keeps it visible (a351c/goals-focus3__light-1440.png, guide.css:445)
SUGGESTIONS:
  - none
VERDICT: RETURN
