# Visual audit: Plan and goals tours (#351)

At 9aae3e33, demo DB copy: `/plan?tab=year`, analytics, goals, `/goals/2`, `/goals/3` x 1440/1024/375 x light/dark, 978 checks. horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures: 0. Step 3b: hx-targets unique, numbers unchanged, no writes. `done` returns to the exact page; focused slots clear the card. Screenshots: scratchpad `a351/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: same [rest, help, each line] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /plan?tab=goals[line 2] @ 1440, 375 light/dark: pin 2 sits on the whole row, so badge 3 (menu) covers badge 2 in the row's corner; board pins the goal name (a351/goals-focus2__light-375.png, fragments/goals/row.html:5)
SUGGESTIONS:
  - none
VERDICT: RETURN
