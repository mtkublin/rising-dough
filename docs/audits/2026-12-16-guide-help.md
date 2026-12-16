# Visual audit: guide help rows (#342)

Skill sweep at 7ffe160d, scratch DB, guide driven by DB state plus the real `take the guide` button. `/today` ⋮ menu (not started, `4 of 12`, `again`), shortcuts sheet, page tours `/ledger`, `/accounts`, `/today` at 1440, 1024, 375, light and dark: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Rows 44 px (56 phone sheet, 52 in the sheet dialog). Step 3b: no arithmetic in the rows; `guide_state`, steps, tours and audit_log unchanged after each tour.

Screenshots: scratchpad `a342/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs are #337/#338 files)
ROUTES: /today[shortcuts sheet, 4 of 12; tour from sheet] x 1440/1024/375 x light/dark; diagnostics 0
FINDINGS:
  - RETURN handoff /today[shortcuts sheet] @ 1440, 1024, 375 light/dark: caption and buttons now match the board, but `rd-dialog__actions` right-aligns them (`justify-content: flex-end`); the board's group sits left under `guide`, and at 375 they stack right-aligned. Use a start-aligned row, e.g. `rd-empty__actions` (r342/sheet__375-dark.png, layouts/_shortcuts.html:27)
SUGGESTIONS:
  - #337: at 375 the pill covers the ⋮ while a dialog is open (guide.css:322-325)
VERDICT: RETURN
