# Visual audit: guide help rows (#342)

Skill sweep at 7ffe160d, scratch DB, guide driven by DB state plus the real `take the guide` button. `/today` ⋮ menu (not started, `4 of 12`, `again`), shortcuts sheet, page tours `/ledger`, `/accounts`, `/today` at 1440, 1024, 375, light and dark: horizontalScroll 0, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Rows 44 px (56 phone sheet, 52 in the sheet dialog). Step 3b: no arithmetic in the rows; `guide_state`, steps, tours and audit_log unchanged after each tour.

Screenshots: scratchpad `a342/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (HINTs are #337/#338 files)
ROUTES: /today[shortcuts sheet, 4 of 12; tour from sheet] x 1440/1024/375 x light/dark; diagnostics 0
FINDINGS:
  - closed: round-1 RETURN (right-aligned guide buttons) fixed at b64b2da4, `rd-empty__actions` start-aligns them under `guide` at every width and theme, wrapping at 375 (r342/sheet__375-dark.png, layouts/_shortcuts.html:27)
SUGGESTIONS:
  - #337: at 375 the pill covers the ⋮ while a dialog is open (guide.css:322-325)
VERDICT: PASS
