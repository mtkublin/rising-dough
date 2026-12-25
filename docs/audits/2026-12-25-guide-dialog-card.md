# Frontend visual audit: the step card stays usable while its dialog is open (#780)

Change: `src/budget_planner/web/static/rd/js/guide.js` only (spec `docs/design/specs/guide-rework.md` D4). While a
`<dialog>` is open the step card moves into it, because a modal makes everything outside it inert and its backdrop
dims the page. The card is a manual popover at every width (top layer: left of the dialog from 1200 px, the corner or phone sheet
below, the existing popover placement; no pill). Below 1200 px the dialog gets bottom padding of the card's measured
height so its last field scrolls clear. When the dialog closes the card goes back to `#guide-root` with its cancelled line. A
dialog tour card replaces the step card while it shows; closing it refetches the step card, which is adopted again
while the dialog stays open. No template, CSS or token change.

## Status: browser sweep not run by the implementer

The item agent's local e2e budget (4 runs) was spent before the sweep, so the 1440 / 1024 / 375 light and dark rows
below are not measured here. The `visual-auditor` run on this worktree fills them; the e2e
`test_the_step_card_stays_usable_while_its_dialog_is_open` (1440, 1024, 375) asserts card on top at its centre,
opacity 1, not over the first field, not over the dialog at 1440, ring on `kind-repeats`, pause focusable, card back
in `#guide-root` after Escape with the cancelled line.

| Route | Viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /ledger?view=upcoming, new entry open | 1440 | pending | pending | pending | pending | pending |
| /ledger?view=upcoming, new entry open | 1024 | pending | pending | pending | pending | pending |
| /ledger?view=upcoming, new entry open | 375 | pending | pending | pending | pending | pending |

## Behaviour contract

No arithmetic or `float` in templates (none touched). Rendered numbers are unchanged server values. A failing save
still shows the card's save-failed line (the card stays in the dialog).

Design reference: `docs/design/specs/guide-rework.md` D4. Departure: below 1200 px the card is the corner popover, not the
`.gr-dstrip` strip, whose CSS is owned by #783.
