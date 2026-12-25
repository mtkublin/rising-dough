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
CHECK-UI: PASS (HINT new-component `settings.css:301 .rd-checklist` and HINT new-template `starter-categories.html` are drawn by the handoff, D8 `pages/steps/03-starter-dialog.html`). `check-handoff --parity` does not apply (package boards against canvas renders, not the app); package pages compared by eye at 1440 and 390, both themes.
ROUTES: /settings?tab=categories[empty, dialog, rename, untick-all error, blank-name error, after create, anchor select, keyboard, stale 409, forced 500] x 1440/1024/375 x light/dark
Round 2 at 3e43bf7c: scratch copy of `data/demo.sqlite` (migrations applied, fresh user with the two system categories), port 8037, captures after a 1.6 s settle, reviewer scratchpad `ur772/shots-r2/` and `ur772/shots/r2-*`. 48 captures: horizontalScroll, overflowingElements, duplicateIds, requestFailures 0; console only the deliberate 422 lines.
Round 1 holds: layout, copy, ticks (Bills unticked), errors in place with edits kept, toast and list after create, button gone, `calendar months` and the anchor note, Tab order, focus trap, Esc, 44 px targets, forced 500 toast.
Round 2 live checks: after renaming Groceries the tick's accessible name is `Food and household` (CDP AX tree); after untick-all focus is on `#field-picks-error`; a stale submit closes the dialog, refetches the list and removes `#starter-offer`.
Deviations 1 to 3 (record, `## Design deviations`) keep the design's intent: accepted. Round 1 RETURN (undeclared Settings-head button) closed by deviation 3.
FINDINGS:
  - RETURN UX /settings?tab=categories[stale 409] @ 1440 light, 375 dark: the stale submit shows two error messages at once, the page flash `▲ That item changed in the meantime. Reload and try again.` and the toast `You already have categories of your own, so the starter set is not offered.` The flash is the shell's generic 409 text (`static/rd/js/app-toast.js:119`, used because the 409 body carries no flash) and its advice is wrong: the list is already refreshed and a retry cannot succeed. Breaks the one-visible-message rule (DUPERR, `app-toast.js:89`). Round 1 showed one message because the dialog stayed open. Fix: one message only, e.g. send the text as the error flash body (`web/errors.py` flash markup) instead of a toast, or a response the shell does not flash. (`ur772/shots/r2-stale-1440-light.png`, `r2-stale-375-dark.png`; `src/budget_planner/web/category_dialogs.py:103`)
SUGGESTIONS:
  - Uneven rows: the `auto` kind column makes Salary's field 8 px wider (`settings.css:311`); the board has the same.
  - The name field's own accessible name stays `name of groceries` after a rename; `name of the expense` or the direction would read better.
  - After the stale close focus falls to `body` (1440) or `main` (375), since the trigger is gone; move it to `+ new category`.
  - With `calendar months` selected, `your periods start on its paydays` refers to nothing (wording owner #785).
  - The 1024 head wraps the two buttons under the tabs (accepted by the coordinator as a suggestion).
VERDICT: RETURN
