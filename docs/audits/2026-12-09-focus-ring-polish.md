# Frontend audit: focus-ring polish (T-MT40, issue #535)

Date 2026-12-09. Branch wi/maint/trunk-2026-12-09/T-MT40 (sweep at 3b23f5ee). Skill run under the heavy lock on a scratch copy of data/demo.sqlite. CSS only: date-input calendar-picker focus ring (field.css), inset ring on the Row menu button (menu.css).

Routes x 1440 / 1024 / 375, light and dark: /accounts and /plan (Row menu focused by keyboard, Esc from its dialog returns focus there), /ledger new-entry dialog (Tab onto the calendar icon).

| Route | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|
| /accounts, /plan, /ledger x 6 viewport/theme combos (18 rows) | false | 0 | 0 | 0 | 0 |

At 375 the /ledger add button is hidden, so the dialog diagnostics there were not taken; the 1440 and 1024 dialogs were.

Screenshots in /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/uir40/shots (viewed; compared with T-MT19 in uir19/shots): row menu ring complete (inset) at all widths and themes and after Esc, where T-MT19 showed it clipped on the right; calendar icon (tab10) now shows a ring in light and dark, where T-MT19 showed none.

Step 3b: CSS only, no template or HTMX change; nothing to check.

Finding (minor): the calendar-icon ring in light renders blue (browser default), not the ink token the rule sets; dark renders white. Not verified whether the rule or the UA draws it. Visible and non-blocking.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /accounts[row menu Esc, edit dialog Esc], /plan[row menu Esc, edit budget dialog Esc], /ledger[new-entry dialog Tab 7-10 to calendar icon] x 1440/1024/375 x light/dark
FINDINGS: none. At c0a0fbad the Row menu ring is whole (inset, offset -2px) after Esc from the menu and from its dialog, focus returns to the trigger; the calendar-icon ring is ink in light, light ink in dark (the earlier blue-ring finding is fixed). Inset ring follows category-picker.css and plan.css. 0 horizontal scroll, duplicate ids, console errors. Shots: scratchpad/uirev40/shots.
SUGGESTIONS:
  - The date segment highlight stays the UA blue selection (pre-existing, outside this change).
VERDICT: PASS
