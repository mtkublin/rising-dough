# Visual audit: starter category checklist (#772)

Skill run on a fresh migrated scratch DB (no own categories, login user), dev server on 127.0.0.1:8231, Chromium, under the orch-feat-guide-rework heavy lock. Design-Ref: `docs/design/specs/guide-rework.md` D8, board `docs/design/guide-rework/pages/steps/03-starter-dialog.html`. Screenshots (scratchpad `a772/`): `empty-*`, `dialog-*`, `error-*`, `nameerror-*`, `after-dark-375`.

## Routes and diagnostics
| Route / state | Widths x themes | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /settings?tab=categories, 0 own categories (starter categories button beside + new category) | 1440, 1024, 375 x light, dark | 0 | 0 | 0 | 0 | 0 |
| Starter dialog open (5 ticked, Bills unticked) | 1440, 1024, 375 x light, dark | 0 | 0 | 0 | 0 | 0 |
| Failing save, all unticked: `▲ Tick at least one category` | 1440, 1024, 375 x light, dark | 0 | 0 | 0 | see note | 0 |
| Failing save, blank name: `▲ Name is required` under its row, edits kept | 1440, 1024, 375 x light, dark | 0 | 0 | 0 | see note | 0 |
| After add these (dark 375): flash, list refetched, starter button gone; after reload still gone | 375 dark | 0 | 0 | 0 | 0 | 0 |

Note: the only console entries are the browser's "Failed to load resource ... 422" lines of the two deliberate failing saves (the same 422 dialog pattern as the other category dialogs).

## Behaviour
- Anchor note reads `your periods start on its paydays · saves on change`; the select's empty option reads `calendar months` (value stays empty). Seen at all widths.
- Dialog matches the board: pre-ticked rows, editable names, direction caption (beside the name at 1440 and 1024, under it at 375), note and "prefer your own" line, cancel and add these. Focus ring and tick box are visible in both themes.
- Failing saves are visible errors; nothing is created (contract test `tests/contract/test_starter_categories.py` asserts the DB).

## Step 3b
- Template: no arithmetic, `float` or `/ 100` in `categories.html` or `starter-categories.html` (the offer test is `groups | rejectattr("key", "equalto", "system")`).
- HTMX: the dialog posts to `/categories/starter`, swaps into `#modal-root`; success clears it out of band, deletes `#starter-categories-open` out of band and fires `settings-categories-stale`; duplicate ids 0 after every action.
- Rendered values equal the service: names and directions come from `services.starter_categories.STARTER_SET`.

## Findings
- None blocking. Screenshots of the failing saves were taken during the dialog's fade-in, so the dialog looks translucent in them; the DOM diagnostics are unaffected.

## Design deviations
1. `.rd-checklist*` in `pages/settings.css` instead of the package-only `.gr-checklist`: same grid, tokens and look.
2. A native checkbox instead of `button[role=checkbox]`: same 20 px box and tick, native semantics, no JS.
3. A `starter categories` button beside `+ new category` in the Settings head. It is not on board 03-categories, where the offer is the step 3 card (D8). Reason: F1.6b and #772 require Settings to offer the set without the guide. It shows only with no own category and removes itself when the list refetches.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS (HINT new-component `settings.css:301 .rd-checklist`, HINT new-template `starter-categories.html`: both drawn by the handoff, D8 / `pages/steps/03-starter-dialog.html`, so not a skipped designer). `check-handoff --parity` does not apply: it compares package boards with canvas renders (needs a refs dir), not the app; the package pages were rendered at 1440 and 390, light and dark, and compared by eye instead.
ROUTES: /settings?tab=categories[empty, dialog open, rename, untick-all error, blank-name error, after create (toast + list), anchor select = Salary, keyboard, stale 409, forced 500] x 1440/1024/375 x light/dark
Scratch: copy of `data/demo.sqlite` with migrations 0022 to 0024 applied, a fresh user with only the two system categories, server on 127.0.0.1:8037 at 7c308f18. Failing saves recaptured after a 1.6 s settle, dialog fully opaque. Screenshots in the reviewer scratchpad `ur772/shots/` (`01-empty-*`, `02-dialog-*`, `03-rename-*`, `04-untick-error-*`, `05-blank-error-*`, `06-after-create-toast-*`, `07-after-create-*`, `08-anchor-salary-*`, `09-kbd-*`, `10-stale-409-*`, `11-forced-500-*`); package renders in `ur772/pkg/`. Diagnostics: 48 captures, horizontalScroll 0, overflowingElements 0, duplicateIds 0, requestFailures 0; console errors only the browser's "422" lines of the deliberate failing saves.
Checked: dialog layout, copy, ticks (Bills unticked), direction caption beside the name (1440, 1024) and under it (375) as on the board; both errors in place with the edits kept, nothing created; toast `Starter categories added`, list refetched, button gone; anchor empty option `calendar months` and note `your periods start on its paydays · saves on change`; Tab order checkbox, name per row, cancel, add these, ✕, focus trapped, Space toggles, focus ring on the box in both themes, Esc closes and returns focus to the trigger; 44 x 44 tick targets at 375; stale submit gives the 409 toast, a forced 500 gives the error toast, dialog kept open.
Declared deviations (implementer report): 1. `.rd-checklist*` in `pages/settings.css` instead of the package-only `.gr-checklist`: same grid, tokens and look, intent kept, accepted. 2. Native checkbox instead of `button[role=checkbox]`: same 20 px box and tick, 44 px target, native semantics and Space key, intent kept, accepted.
FINDINGS:
  - RETURN handoff /settings?tab=categories[empty] @ 1440, 1024, 375 light and dark: the settings head carries a second `starter categories` button beside `+ new category` (wraps to its own row at 1024 and 375). The handoff draws Settings › categories with `+ new category` only and puts the offer on the step 3 card (`pages/steps/03-categories.html`, D8 "Step 3's card offers"). F1.6b and the issue ask for the offer in Settings, so the button may stay, but it is not in the declared deviations. Fix: list it as design deviation 3 with its reason (F1.6b: Settings offers the set without the guide) in the PR's `## Design deviations`, or drop it. (`ur772/shots/01-empty-1440-light.png`, `01-empty-1024-light.png`, `01-empty-375-light.png`; `src/budget_planner/web/templates/pages/settings/categories.html:24`)
SUGGESTIONS:
  - Rows are uneven: the `auto` kind column makes Salary's field 8 px wider than the five `expense` rows and the captions don't line up (`02-dialog-1440-light.png`). The board has the same; a fixed caption column (`max-content` of the widest, or a grid on the list) would align them. `settings.css:311`.
  - The checkbox `aria-label` is fixed at render (`keep Groceries`), so after a rename it names the old value; label it by the row's input (`aria-labelledby`) or by the direction.
  - After untick-all the focus lands on the first name field, not on the `Tick at least one category` line below the list; point the checkboxes at it with `aria-describedby`, or focus the first checkbox.
  - Stale 409: the toast explains, but the dialog stays open with add these active and the page behind still offers the button; closing the dialog and refetching the list on 409 would leave nothing to retry.
  - Copy: with `calendar months` selected the note `your periods start on its paydays` refers to nothing; the wording owner (#785) may want a note per state.
  - With both buttons the 1024 head wraps the actions under the tabs while the base keeps one row (`base-demo-1024.png` vs `01-empty-1024-light.png`); fine while the offer is temporary.
VERDICT: RETURN
