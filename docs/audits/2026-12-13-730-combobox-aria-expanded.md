# Frontend visual audit: #730 combobox aria-expanded

Change (JS only, `static/rd/js/combobox.js`): `setExpanded()` sets `aria-expanded` on the opener and on `input[role=combobox]` in `open()`/`close()`. Scratch copy of `data/demo.sqlite`, Chromium, scripted Playwright (scratch script, not pytest) after the dialog's picker reported `data-ready`.

## Routes and viewports

Route `/today`, new-entry dialog with the category picker open. Light and dark at 1440, 1024 and 375.

| Route | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|-------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| /today (picker open) | 1440 | light | false | 0 | 0 | 0 | 0 |
| /today (picker open) | 1440 | dark | false | 0 | 0 | 0 | 0 |
| /today (picker open) | 1024 | light | false | 0 | 0 | 0 | 0 |
| /today (picker open) | 1024 | dark | false | 0 | 0 | 0 | 0 |
| /today (picker open) | 375 | light | false | 0 | 0 | 0 | 0 |
| /today (picker open) | 375 | dark | false | 0 | 0 | 0 | 0 |

Screenshots (viewed 1440 light and 375 dark: dialog, search field and option list intact): `shots/730-branch-<width>-<theme>.png` under the session scratchpad.

Visual change vs base: the base was the same script with the input half removed (served in place of combobox.js). 375 light/dark and 1440 light are byte-identical; 1440 dark, 1024 light and 1024 dark differ by 309, 35 and 26 pixels (of about 1.3M), sparse anti-alias or timing noise in the page behind the dialog, none in the picker. No visual change.

## (a) Branch behaviour (opener, input)

| Step | aria-expanded opener | aria-expanded input |
|------|----------------------|---------------------|
| ready, closed | false | false |
| click opener | true | true |
| Escape | false | false |
| reopen, Enter pick | false | false |

## (b) Input half reverted (served without the input line, file untouched)

| Step | opener | input |
|------|--------|-------|
| closed | false | false |
| open | true | **false** |
| Escape | false | false |
| reopen, Enter pick | false | false |

The input stays "false" while open, so the new e2e (`test_combobox_aria.py`) fails without the change.

## (c) e2e locator

`get_by_role("dialog").get_by_label("Search categories", exact=True)` resolves to exactly 1 element, an `INPUT` with `role=combobox` (page-wide also 1). `get_by_role("combobox", name=...)` finds 0 while the panel is closed (input hidden), which is why the test addresses it by label. The dialog holds 2 `[aria-expanded]` elements (opener and input).

## Step 3b

JS-only change, no template touched: no arithmetic or `float` added, no numbers rendered by the change, no state-changing form or `hx-target` touched. ok.

## Findings

None. STATUS CLEAN.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[new-entry dialog, category picker closed/open/Escape/Enter pick] x 1440/1024/375 x light/dark (author's captures and pixel diff vs base; no visual change, JS attribute only)
FINDINGS:
  - none. AT semantics: `input[role=combobox]` (fragments/fields/category-picker.html:50-52, aria-controls the listbox) now reports aria-expanded true exactly while its listbox is shown, as the WAI-ARIA combobox pattern requires; the template already rendered both attributes from the same `open` flag, so server and JS states agree. The opener (category-picker.html:26-28, aria-haspopup + aria-controls the panel) is a disclosure-style popup button; carrying aria-expanded there is correct, and the two never disagree since setExpanded() writes both (combobox.js:32-35). Focus moves opener -> input on open and back on close, unchanged.
SUGGESTIONS:
  - Pre-existing, not this change: the opener says aria-haspopup="listbox" but the popup is a panel holding a search input plus the listbox; "dialog" (or dropping haspopup and keeping a plain disclosure) would describe it more exactly. Follow-up only if a screen-reader pass shows confusion.
VERDICT: PASS
