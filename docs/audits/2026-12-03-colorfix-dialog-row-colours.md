# Frontend audit: COLORFIX (T-UR110), dialog and row category colours

Date: 2026-12-03. Branch wi/docs/post-v3.3.0-handoff/COLORFIX at 2172a27a, compared with MAIN docs/post-v3.3.0-handoff at c51ef933 (served from a git archive on a second port, same scratch data).
Tool: `frontend-visual-audit` skill (Playwright, Chromium) on a scratch copy of `data/demo.sqlite` (migrated, login user seeded; custom hues set on categories #00b7db, #123456, #ff6a00, no prod DB). Scripts and PNGs: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/508e007f-34ba-4968-8f9c-4044398cfcc0/scratchpad/CF (cf.py, b.py, shots/).

Change: new partial `fragments/color-rules.html` (`<span hidden data-color-rules>`), included in `rows/category-row.html` inside the first `<th>` and once in `fields/category-picker.html`; `color-rules.js` applies it on htmx:load.

## Routes

/settings?tab=categories (edit save re-renders a row), /ledger (new-entry dialog, edit dialog), /add, /today (new-entry dialog), plus regression routes /ledger?view=planned, /ledger?view=recurring, /plan?tab=budget, /plan?tab=year, /plan?tab=analytics. Each at 1440, 1024 and 375.

## Diagnostics (every route x viewport row, 3 viewports)

| Route | 1440 | 1024 | 375 |
|---|---|---|---|
| /settings?tab=categories (load, after edit save) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /ledger + new-entry dialog + edit dialog | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /add | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today + new-entry dialog | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /ledger planned, recurring; /plan budget, year, analytics | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cell = horizontalScroll (false)/overflowingElements/duplicateIds/consoleErrors/requestFailures, all zero. CSP violations (securitypolicyviolation): 0 on every row.

## Behaviour checks

1. Settings row re-render (category 15 edited to #abcdef via the dialog, no reload): row chip and swatch computed `--cat` = #abcdef at 1440, 1024, 375. On MAIN at 1440 both are empty (grey): bug reproduced, fixed on the item. Layout: column widths of the table and first row (118,200,180 at 1440/1024; 118,145,150 at 375), header widths and table width (1232/928/311) are identical before the save, after the save and on MAIN; the hidden span measures 0x0, display none. No column shift.
2. Pickers: in the ledger add dialog, ledger edit dialog, /add and the Today dialog, the chips of custom categories with no ledger rows (#00b7db, #123456, #ff6a00) have computed `--cat` set at all three widths. On MAIN: #00b7db is empty in all four, and /add has no colours at all (0 rules); item /add has 7 rules.
3. Regressions: `--cat`/`--cat-edge` of every `[data-color]` element on /today, /ledger (3 views), /plan (3 tabs), /settings is identical to MAIN at every width (only /add differs, by the fix). Constructed-sheet rule count per page is 1 to 7 (bounded by the palette, equal to MAIN except /add 0 -> 7 and picker pages 6 -> 7); no growth across dialog opens.

## Step 3b

- Template arithmetic: `rg` of float, `/ 100`, `* 100`, `{% set` over color-rules.html, category-row.html, category-picker.html finds nothing; the rules text comes from the view model (`color_rules`).
- Swap targets: settings page `hx-target` set is `#modal-root`, exactly 1 element.
- Failing saves: forced 404, 409 and 500 on the category edit POST each keep the dialog open with a visible alert ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side...").
- Duplicate ids after the swap and after each dialog: 0. No numbers rendered by the change (no money/service value to compare).
- The new span has no HX-Trigger; no new events or listeners.

## Screenshots viewed

shots/item_desktop_settings_after.png (coloured rows, intact table, "Category saved" flash), shots/item_mobile_today_add.png (picker list with coloured chips, no overflow); the other PNGs in shots/ (settings before/after, ledger_add, ledger_edit, add_page, today_add at three widths, item and main) were captured, not all individually opened.

## Findings

None. Result: CLEAN.
