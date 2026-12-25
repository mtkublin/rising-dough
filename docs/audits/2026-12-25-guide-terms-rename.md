# Frontend visual audit: guide terms rename (#788)

Change: the Plan > Rules hero label reads `rules · per month` (was `recurring · per month`), and the Ledger
delete confirmation reads `Delete this entry?` (was `Delete this transaction?`). Text only; no CSS or layout edit.
Branch `wi/feat/guide-rework/788` at 1be6143b.

## Routes x viewports

Scratch DB: migrated copy of `data/demo.sqlite` (user 1, 30 rules rows on /plan/rules, 616 actual entries).
Playwright Chromium, `color_scheme` light and dark, `frontend-visual-audit` diagnostic.

| Route [state] | Width | Theme | hScroll | overflowing | dupIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|
| /plan/rules [hero] | 1440 | light, dark | false | 0 | 0 | 0 | 0 |
| /plan/rules [hero] | 1024 | light, dark | false | 0 | 0 | 0 | 0 |
| /plan/rules [hero] | 375 | light, dark | false | 0 | 0 | 0 | 0 |
| /ledger [row menu, delete confirm] | 1440 | light, dark | false | 0 | 0 | 0 (3 forced) | 0 |
| /ledger [row menu, delete confirm] | 1024 | light, dark | false | 0 | 0 | 0 (3 forced) | 0 |
| /ledger [row menu, delete confirm] | 375 | light, dark | false | 0 | 0 | 0 (3 forced) | 0 |

"3 forced": the only console errors are the browser's "Failed to load resource" lines for the 404, 409 and 500
the audit itself returned on the delete request (Step 3b); none without the forced responses.

Hero label fit: `rules · per month`, one line at every width and theme (height 20 px = 1 line-height; scrollWidth
equals clientWidth: 1232/928/303 px), no clip. Dark theme: dark label on the orange hero, legible.

Delete prompt: a native `window.confirm` (`hx-confirm`), so the browser draws it; Playwright's dialog event
reads `Delete this entry?` at all six combinations. Dismissing it leaves the row in place.

## Step 3b

- Swap targets: every `#`-target on both pages matches one element, before and after the failed deletes.
- Failing delete: forced 404, 409, 500 on `POST /transactions/<id>/delete`; each shows one flash
  ("That item was not found. It may have been removed." / "That item changed in the meantime. Reload and try
  again." / "Something went wrong on our side. Try again.") and the row stays. No duplicate ids after.
- Template logic: the change is two literal strings; no arithmetic, no number touched.

## Screenshots (viewed)

Scratchpad `ui788/`: `rules_<w>_<theme>.png`, `rules_hero_<w>_<theme>.png` (label fit), `ledger_menu_<w>_<theme>.png`
(row menu open, delete item), `ledger_fail{404,409,500}_<w>_<theme>.png` (flash after a failed delete).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md
CHECK-UI: PASS
ROUTES: /plan/rules[hero], /ledger[row menu, delete confirm, failed delete 404/409/500] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /plan/rules[hero] @ all widths, both themes: the page's design spec still quotes the old label,
    `docs/design/specs/upcoming-and-rules.md:25` ("Hero \"recurring · per month\"") and `:173` (Copy, hero labels).
    The rendered hero now differs from it with no deviation noted, and #788's acceptance criterion
    (`grep -rn "recurring · per month\|Delete this transaction" src docs/design/specs` returns nothing) fails on
    these two lines. Update both quotes to `rules · per month` in this item (ui788/rules_hero_1440_light.png).
SUGGESTIONS:
  - The vendored package pages (`docs/design/ledger-upcoming/pages/plan/rules*.html`, overlays, and
    `docs/design/guide/pages/steps/09-rules--*.html`) still draw `recurring · per month`; they are snapshots
    outside the AC grep, leave them or note it in the package README.
  - The delete confirm is the browser's native dialog; a styled confirm in the design system would match the app.
VERDICT: RETURN
