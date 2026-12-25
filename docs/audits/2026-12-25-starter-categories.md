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

## UI review
Pending: the orchestrator sends the `ui-reviewer`; this record carries no verdict yet.
