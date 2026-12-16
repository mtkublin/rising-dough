# Visual audit: guide help rows (#342)

Skill sweep at 7ffe160d, scratch DB, guide driven by DB state plus the real `take the guide` button. `/today` ⋮ menu (not started, `4 of 12`, `again`), shortcuts sheet, page tours `/ledger`, `/accounts`, `/today` at 1440, 1024, 375, light and dark: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Rows 44 px (56 phone sheet, 52 in the sheet dialog). Step 3b: no arithmetic in the rows; `guide_state`, steps, tours and audit_log unchanged after each tour.

Screenshots: scratchpad `a342/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs are #337/#338 files, reviewed there)
ROUTES: /today[menu: not started, 4 of 12, again; shortcuts sheet], /ledger, /accounts, /today[tour] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /today[shortcuts sheet] @ 1440, 375 light/dark: board help-guide-entry draws a captioned group (`guide`) with `tour this page` as an outline button and `take the guide` as a quiet button, in a row; the app draws two unlabelled `rd-menu__item` rows, read as plain text at 1440, with no deviation listed. Build the board group (`rd-caption`, `rd-btn`, `rd-btn rd-btn--quiet`) or list a deviation with its reason (a342/today-shortcuts__1440-light.png, src/budget_planner/web/templates/layouts/_shortcuts.html:25-41)
SUGGESTIONS:
  - #337, not this item: at 375 with a sheet open the pill sits over the dimmed avatar and ⋮ (a342/today-menu__375-dark.png). It follows the package's 768 dialog board. To fix, hide it below 48 rem while a dialog is open (guide.css:322-325)
  - /ledger tour has one line ("What's on this page."); its step issue adds the pins
VERDICT: RETURN
