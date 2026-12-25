# Visual audit: ⋮ menu accessible names (#762)

Skill run (frontend-visual-audit, Playwright Chromium) at 92c9e129 (branch wi/feat/guide-rework/762, fix for the template `fragments/menus/help-menu.html`: shortcut chips aria-hidden, `aria-keyshortcuts="?"` on keyboard shortcuts). Scratch copy of `data/demo.sqlite` (migrated to head 24, login user added), dev server on 127.0.0.1:8123, under the orch-feat-guide-rework heavy lock. Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/762/audit/` (one PNG per row, full page, named `<viewport>__<theme>__<route>.png`).

## Routes and diagnostics
Routes: `/today`, `/ledger?view=actual`. Each opens the header ⋮ (desktop `#help-menu`, phone `#help-sheet`), light and dark.

| Viewport | Theme | Route | Container | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|---|
| 1440 | light | /today | #help-menu | false | 0 | 0 | 0 | 0 |
| 1440 | light | /ledger?view=actual | #help-menu | false | 0 | 0 | 0 | 0 |
| 1440 | dark | /today | #help-menu | false | 0 | 0 | 0 | 0 |
| 1440 | dark | /ledger?view=actual | #help-menu | false | 0 | 0 | 0 | 0 |
| 1024 | light | /today | #help-menu | false | 0 | 0 | 0 | 0 |
| 1024 | light | /ledger?view=actual | #help-menu | false | 0 | 0 | 0 | 0 |
| 1024 | dark | /today | #help-menu | false | 0 | 0 | 0 | 0 |
| 1024 | dark | /ledger?view=actual | #help-menu | false | 0 | 0 | 0 | 0 |
| 375 | light | /today | #help-sheet | false | 0 | 0 | 0 | 0 |
| 375 | light | /ledger?view=actual | #help-sheet | false | 0 | 0 | 0 | 0 |
| 375 | dark | /today | #help-sheet | false | 0 | 0 | 0 | 0 |
| 375 | dark | /ledger?view=actual | #help-sheet | false | 0 | 0 | 0 | 0 |

## Accessible names (behaviour check, every row)
- The menu rows read as label only: `keyboard shortcuts`, `send feedback`, `your reports`, `settings`, `sign out` (guide rows `tour this page` / `take the guide` absent for this user).
- `get_by_role("menuitem", name=…, exact=True)` finds exactly one row for `keyboard shortcuts`, `send feedback` and `settings` on all 12 rows.
- Chips (`kbd.rd-kbd`, `aria-hidden="true"`) show with their text `?`, `f`, `g s` at 1440 and 1024 (21 px, 21 px, 34 px wide). At 375 the sheet hides them through the existing rule `.rd-menu--sheet .rd-kbd { display: none }` (`components/menu.css:252`); this branch does not change that rule.

## Per item
- #762: row names are label only on every row and viewport; chips visible and unchanged at 1440 and 1024, both themes.

## Findings
- None blocking. Diagnostics are zero on all 12 rows.

## Notes
- The first two audit runs were invalid and are not counted here: the scratch copy was at migration 21 (missing guide tables, OperationalError in the server log), and then the Starter welcome dialog blocked the ⋮ click. The driver now migrates the scratch copy to head and dismisses open dialogs with Escape before opening the menu.
- Not checked here: the ui-reviewer verdict (run by the orchestrator, G33); forced failing saves and money formatting (not in scope of a menu-only change).

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[⋮ menu open], /ledger?view=actual[⋮ menu open] x 1440/1024/375 x light/dark (scratch copy of data/demo.sqlite, port 8034, review at f19d2e6c; screenshots `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/762-review/shots/<width>__<theme>__<route>__{closed,open}.png`)
FINDINGS:
  - none. Accessibility tree (Playwright aria_snapshot, all 12 rows): menuitems read "tour this page", "take the guide", "keyboard shortcuts", "send feedback", "your reports", "settings", "sign out", no trailing shortcut letter; exact-name lookup finds one row each. aria-keyshortcuts is "?", "f", "g s" on the three rows. Chips are aria-hidden, still drawn at 1440 and 1024 in both themes (tokens, legible in dark), hidden in the 375 sheet by the existing menu.css rule. The ? and f keys still open #shortcuts and #feedback (shortcuts.js handles ? before the aria-keyshortcuts lookup, so no double action). Diagnostics 0 on every row; no visible change from the base UI.
SUGGESTIONS:
  - 375 sheet: on open the focus sits on a button outside the menu items and ArrowDown does not move into the list (desktop popover moves through the items). Pre-existing, not changed here; worth an issue for sheet keyboard reach.
VERDICT: PASS
