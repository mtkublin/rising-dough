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
ROUTES: /settings?tab=categories[empty, dialog, rename, untick-all error, blank-name error, after create, anchor select, keyboard, stale POST 409, stale GET 409, forced 500] x 1440/1024/375 x light/dark
Setup: scratch copy of `data/demo.sqlite` (migrations applied, fresh user with the two system categories), port 8037, captures after a 1.6 s settle, reviewer scratchpad `ur772/shots-r2/` (48 captures: horizontalScroll, overflowingElements, duplicateIds, requestFailures 0; console only the deliberate 422 and 409 lines) and `ur772/shots/r3-*`.
Round 3 at 76271998 (Python only; templates and CSS unchanged since round 2): a stale submit (set created in another tab) closes the dialog, refetches the list, removes the button and shows one message, the error flash `▲ You already have categories of your own, so the starter set is not offered.`, no toast (1440 light, 1024 dark, 375 dark). A stale GET (button pressed after the set was created elsewhere) shows the same single flash, no dialog, button removed.
Rounds 1 and 2 hold (spot-checked at 1440, 1024 and 375): layout, copy, ticks (Bills unticked), errors in place with edits kept, focus on `#field-picks-error` after untick-all, tick named by its edited input, `Starter categories added` flash and list after create, `calendar months` and the anchor note, Tab order, focus trap, Esc, 44 px targets.
Deviations 1 to 3 (`## Design deviations`) keep the design's intent: accepted.
FINDINGS:
  - none open. Closed: round 1 RETURN (undeclared Settings-head button) by deviation 3; round 2 RETURN (two messages on a stale 409) by the single flash body (`r3-stale-post-1440-light.png`, `r3-stale-get-375-dark.png`).
SUGGESTIONS:
  - Uneven rows: the `auto` kind column makes Salary's field 8 px wider (`settings.css:311`); the board has the same.
  - The name field's own accessible name stays `name of groceries` after a rename.
  - After the stale close focus falls to `body` or `main` (the trigger is gone); `+ new category` would keep keyboard users in place.
  - With `calendar months` selected, `your periods start on its paydays` refers to nothing (wording owner #785).
  - The 1024 head wraps the two buttons under the tabs.
VERDICT: PASS
