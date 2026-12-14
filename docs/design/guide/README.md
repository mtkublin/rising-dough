# Guide: handoff package (slices a to d: entry points, steps 1 to 12, spotlight, states, errors, variants)

An extension package on top of `../rising-dough-frontend/` (kind `extension`). It is built in slices on one branch (#324..#329, T-UG04a..f); this is slice d (spotlight, states, errors and variants) on top of slices a to c. Open `index.html`.

## Source

- Canvas: <https://claude.ai/artifact/KU63LRxEj9i8APcWTh6Cmb> (`Rising Dough · Guide`, read only). The tours and changes canvas <https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3> supplies steps 1, 3, 4, 5, 7, 8, 9 and 12 (and the page tours of #328).
- Spec: [`docs/design/specs/guide.md`](../specs/guide.md) (and [`guide-tours.md`](../specs/guide-tours.md) for the second canvas).
- Design system: Rising Dough — Sourdough ([`docs/design/system/`](../system/)); base package `../rising-dough-frontend/`.
- Delivered: 2026-12-14 (slice a). Later slices extend this package whole.

Canvas page index, boards built in this slice (every board is drawn dark and light; `.pNNN` boards are the phone widths):

| Canvas board | Package page | Widths |
|---|---|---|
| Ref-components | `components.html` | 1440 |
| guide-welcome-flow | `pages/entry/guide-welcome-flow.html` | 1600 |
| guide-meet-levi | `pages/entry/guide-meet-levi.html` | 1440, 390, 320 |
| guide-welcome | `pages/entry/guide-welcome.html` | 1440, 390, 320 |
| guide-welcome-plain | `pages/entry/guide-welcome-plain.html` | 1440, 390 |
| guide-meet-levi-rollout | `pages/entry/guide-meet-levi-rollout.html` | 1440, 390 |
| today-guide-later | `pages/entry/today-guide-later.html` | 1440, 390 |
| today-guide-paused | `pages/entry/today-guide-paused.html` | 1440, 390 |
| settings-preferences-guide | `pages/entry/settings-preferences-guide.html` | 1440, 390 |
| help-guide-entry | `pages/entry/help-guide-entry.html` | 1440, 390 |
| guide-stop-confirm | `pages/states/guide-stop-confirm.html` | 1440, 390 |

The canvas has 270 artboards of 69 distinct boards (the spec's count of 70 included one that does not exist); the spec's board plan names 68, the 69th is `Main` (deviation 4). Ref-copy, Ref-motion and Ref-contract become `COPY-DECK.md`, `MOTION-SPEC.md` and `CONTRACT.md` in #329.

Slice b boards (dark and light, every drawn width; steps 1, 4, 5 and 3 come from the tours canvas <https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3>, boards `step01-make-it-yours`, `step04-categories--do`, `step05-salary--done-anchor-offer`, `tour-accounts`):

| Canvas board | Package page | Widths |
|---|---|---|
| step01-make-it-yours | `pages/steps/01-make-it-yours.html` | 1440 |
| guide-01-done, -levi-hidden, -levi-off | `pages/steps/01-done.html`, `01-levi-hidden.html`, `01-levi-off.html` | 1440, 390 |
| guide-02-account-do | `pages/steps/02-account-do.html` | 1440, 390, 320 |
| guide-02-account-dialog, -done | `pages/steps/02-account-dialog.html`, `02-account-done.html` | 1440, 390 |
| tour-accounts | `pages/steps/03-accounts-tour.html` | 1440 |
| step04-categories--do | `pages/steps/04-categories--do.html` | 1440 |
| guide-04-categories-done | `pages/steps/04-categories-done.html` | 1440, 390 |
| guide-05-salary-do, -dialog | `pages/steps/05-salary-do.html`, `05-salary-dialog.html` | 1440, 390 |
| step05-salary--done-anchor-offer | `pages/steps/05-salary--done-anchor.html` | 1440 |
| guide-06-budget-do | `pages/steps/06-budget-do.html` | 1440, 390, 320 |
| guide-06-budget-dialog, -done | `pages/steps/06-budget-dialog.html`, `06-budget-done.html` | 1440, 390 |

Slice c boards (dark and light, every drawn width; the `step07`, `step08`, `step09` and `step12` boards come from the tours canvas):

| Canvas board | Package page | Widths |
|---|---|---|
| guide-07-entry-do, -dialog | `pages/steps/07-entry-do.html`, `07-entry-dialog.html` | 1440, 390 |
| step07-ledger--tour | `pages/steps/07-ledger--tour.html` | 1440 |
| step08-upcoming--do | `pages/steps/08-upcoming--do.html` | 1440, 390 |
| step08-upcoming--dialog, --done | `pages/steps/08-upcoming--dialog.html`, `08-upcoming--done.html` | 1440 |
| step09-rules--do, --dialog | `pages/steps/09-rules--do.html`, `09-rules--dialog.html` | 1440 |
| step09-rules--tour | `pages/steps/09-rules--tour.html` | 1440, 390 |
| guide-10-ripple-tour | `pages/steps/10-ripple-tour.html` | 1440, 390, 320 |
| guide-10-forecast-tour | `pages/steps/10-forecast-tour.html` | 1440, 390 |
| guide-11-goal-do, -done | `pages/steps/11-goal-do.html`, `11-goal-done.html` | 1440, 390 |
| step12-today--tour | `pages/steps/12-today--tour.html` | 1440, 390 |
| guide-12-finish | `pages/steps/12-finish.html` | 1440, 390, 320 |
| guide-12-finish-plain | `pages/steps/12-finish-plain.html` | 1440, 390 |
| guide-spot-ledger | `pages/states/guide-spot-ledger.html` | 1440, 390 |
| guide-spot-ledger-hover | `pages/states/guide-spot-ledger-hover.html` | 1440, 390 |
| guide-spot-today | `pages/states/guide-spot-today.html` | 1440, 390 |
| guide-spot-today-hover | `pages/states/guide-spot-today-hover.html` | 1440, 390 |
| guide-err-account | `pages/states/guide-err-account.html` | 1440, 390 |
| guide-err-budget | `pages/states/guide-err-budget.html` | 1440, 390 |
| guide-err-entry | `pages/states/guide-err-entry.html` | 1440, 390 |
| guide-err-save-failed | `pages/states/guide-err-save-failed.html` | 1440, 390 |
| guide-state-resumed | `pages/states/guide-state-resumed.html` | 1440, 390 |
| guide-state-off-path | `pages/states/guide-state-off-path.html` | 1440, 390 |
| guide-state-dialog-closed | `pages/states/guide-state-dialog-closed.html` | 1440, 390 |
| guide-state-existing-data | `pages/states/guide-state-existing-data.html` | 1440, 390 |
| guide-state-chapter-done | `pages/states/guide-state-chapter-done.html` | 1440, 390 |
| guide-state-renamed | `pages/states/guide-state-renamed.html` | 1440, 390 |
| guide-variant-already-done | `pages/states/guide-variant-already-done.html` | 1440, 390 |
| guide-variant-tablet-1024 | `pages/states/guide-variant-tablet-1024.html` | 1024 |
| guide-variant-tablet-dialog | `pages/states/guide-variant-tablet-dialog.html` | 1024 |
| guide-variant-tablet-768 | `pages/states/guide-variant-tablet-768.html` | 768 |
| guide-variant-tablet-768-dialog | `pages/states/guide-variant-tablet-768-dialog.html` | 768 |

## What changed

- **Tokens** (`static/css/tokens.css`, new only): `--ring` (light `#c9400c`, dark `#d7ff5c`), `--gap-c` (the surface under a ringed control, ground by default), `--guide-card-w` (380 px; 440 px for the finish card), and the spotlight dim tokens `--guide-dim` (dark 0.8, light 0.7), `--guide-hole`, `--guide-veil`. No base token is redefined.
- **Components** (`static/css/guide.css`, `components.html`): card (waiting, done with fed line, done with Levi hidden, two tasks), ring on an outline and a filled control, pins 1..3, pill, field error and save failed (shipped `rd-field__error`, `rd-alert`), Today notice. The card, pill and spotlight rules for the dialog-open and phone cases are in `guide.css`; the steps that use them follow in #325 and #326.
- **Entry points** (section A): Meet Levi, guide welcome with and without Levi, the existing-user rollout, the Today notices after later and while paused, Settings › preferences › Guide section, the shortcuts sheet with the guide rows, the welcome sequence diagram, and the stop confirmation. They sit on the base chrome (top bar, tab bar, hero, panel, tabs) and the base `dialog.js`, `segmented.js`, `shortcuts.js`, `theme-switch.js`.
- **Behaviour** (`static/js/guide.js`): `not now` removes the Today notice; Esc or a backdrop click on Meet Levi and on the welcome leaves like their ✕ (Meet Levi returns to Today with `starter_welcomed` unset; the welcome counts as later); the shortcuts sheet opens on load; pause collapses a card to the pill.
- **Wiring**: links go to the page the canvas leads to (`say hi` → welcome, `hide it` → plain welcome, `later` and ✕ → Today with the notice, `stop` → the confirmation, `keep it` → paused Today). Controls whose target is a step or chapter page that a later slice builds carry `data-handoff-inert` with that slice named.

## What changed (slice b)

- **Steps 1 to 6** (`pages/steps/`): each step has its waiting page with the ring, a dialog page where the canvas draws one, and a done page. The card, ring, pins, fed line and pill are the slice a components. Dialog pages are their own pages (the card at the left, the pill on phone and tablet); the dialog leaves by its close, cancel or save link.
- **Wiring**: ringed control leads to the next state, `back`, `skip` and `next` lead to the step pages, `pause` collapses the card to the pill, step 1 theme switch changes the theme, the Levi toggle leads to the hidden pages. The chapter and `take`, `again`, `start the guide` controls of slice a pages still say they are built later and are swapped in #328. `next` on step 6 done and `skip` lead to step 7 (#326) and are inert until then.
- **Real Levi art (#326)**: every `pages/steps/*.html` (steps 1 to 12) links `../../../goals-starter/static/css/tokens.css` and `starter.css` before the guide `tokens.css` and draws Levi with the shipped `rd-starter` badge art (the SVG of `goals-starter/pages/settings/preferences.html`; the Today card art of `goals-starter/pages/today/today.html` on step 12). `handoff.toml` declares `links_to = ["goals-starter"]`. The entry pages and `components.html` still draw the labelled placeholder (deviation 1).

## What changed (slice c)

- **Steps 7 to 12** (`pages/steps/07-*` .. `12-*`): the do page with the ring, the dialog page where the canvas draws one, and the done or tour page, for steps 7 (log a payment), 8 (plan a one-off, on `/ledger?view=upcoming`), 9 (repeating payment, on `/plan/rules`), 10 (ripple and forecast tours), 11 (goal, optional) and 12 (Today tour, finish, finish with Levi hidden). Steps 7, 8, 9 and 12 follow the tours canvas boards (`guide-tours.md`), the rest the base canvas.
- **Board-drawn chrome**: these pages draw the page as the boards draw it (header, bake hero, panel, tabs, tables, dialog, phone tab bar), not the shipped app chrome; the base boards and the tours boards share one hand-drawn shell (spec `guide.md` D2). Its rules are `pages/steps/board.css` (the canvas stylesheet with the colours taken from the base tokens, classes renamed `b-*`; no colour literal) and `board.js` (a segmented option becomes the pressed one). The card, ring, pins, pill, tasks and fed line are the slice a components. Category chips and Levi are the base `rd-chip` and the goals-starter `rd-starter`.
- **Page**: the card, pill and tab bar are positioned inside the page (the board keeps them in the artboard), the page keeps the board height (`--b-h`, phone `--b-hp`).
- **Tours**: tour pages carry `data-guide-pin="n"` on the explained element, matching the pin number of the card line (7 ledger tour 1..3, 8 done 1..2, 9 rules tour 1..4, 10 ripple 1..3 and forecast 1..2, 12 Today 1..6); pin 4 and its line on Today are `data-starter-only`.
- **Wiring**: the ringed control leads to the dialog or the next state, dialog close and cancel lead back, the save leads to the done page, `back`, `skip` and `next` lead to the neighbouring step pages (step 6 done `skip` and `next` now lead to step 7), tabs lead to the step pages or to the shipped base pages, `promote` and the period button open the shipped overlay pages, `done` leads to Today. Row ⋮ menus under a tour card and the sample steppers are `data-handoff-inert`, as the board draws them without a menu.
- **Finish**: the summary has no password line (UG2), the finish card is 440 px.

## What changed (slice d)

- **Spotlight** (`pages/states/guide-spot-*`): the page dims (`--guide-dim`, 0.8 dark and 0.7 light, opacity only, 160 ms fade) and the slots of the card's pins stay lit with a 1 px outline (`--guide-hole`). `static/js/guide-spotlight.js` draws the svg from the layout, so the slots follow the elements at every width: hover or focus on a card line rings its slot (2 px `--ring`), veils the other slots (`--guide-veil`) and marks the line and its pin; a click outside the card clears the fade; under `prefers-reduced-motion` the fade shows and clears at once. The hover pages start in the hover state (`data-guide-hover`).
- **Errors** (`guide-err-account`, `-budget`, `-entry`, `-save-failed`): the dialog page of the step with the field error (`▲ ...`, `b-field--error`) or the save-failed alert and `[ try again ]`; the card stays on the step, no fed line. The primary button of a field error stays on the error page; `[ try again ]` leads to the saved state.
- **States and variants** (`guide-state-*`, `guide-variant-*`): reopened mid-step, off path (`take me back`), dialog cancelled, existing user, chapter finished, Levi renamed, step already done, and the 1024 and 768 px pages (card in the corner; with a dialog open the card becomes the pill). The stop confirmation is rebuilt in the board chrome with Levi's real art.
- **Board chrome**: all of these draw the page as the boards draw it (`pages/steps/board.css`, additive: field error, alert, spotlight fade, pin marks), the real Levi art as the step pages. Strict pixel parity is measured in #329.
- **Wiring**: card `back`, `skip`, `next` lead to the neighbouring step pages, `take me back` to the step, `done for now` to Today, `next chapter` to step 7, dialog close and cancel to the step's do page, the tablet dialogs' save to the done page. Sample controls the board draws without a target (period arrows, row menus) are `data-handoff-inert`.

## Deviations

1. Levi art (`[[deviation]]` id 1, six entry-point pages): the entry pages and `components.html` use a labelled placeholder (`g-levi`); the step pages use the linked goals-starter art. The entry pages swap in #328.
2. Overlays (id 2, five pages): the overlay uses the base scrim (`--color-scrim`); the boards mix their own backdrop colour at 80 % over the page dimmed to 35 %. The package adds no backdrop token (the issue limits `tokens.css`).
3. `help-guide-entry` (id 3): the spec maps it to `pages/entry/help-menu-guide`, the tours canvas board with the header ⋮ menu, which #328 builds. This slice draws the base canvas board of the same name, the shortcuts sheet, as `pages/entry/help-guide-entry.html`; #328 adds `help-menu-guide` and `help-menu-guide--menu` (no_board).
4. Board `Main` (id 4, no page): a scenario document, not a screen. The steps table and the Levi notes are in the spec.

5. Replaced base boards (id 5, no page): `guide-01-make-it-yours`, `guide-03-accounts-tour`, `guide-04-categories-do`, `guide-05-salary-done` (1440 and p390, dark and light) are replaced by the tours canvas boards; their phone layout follows the 1440 board on the shipped chrome.
6. Chrome (id 6, step pages 1 to 6): the pages use the base package chrome and components, not the canvas re-drawing of them; pixel parity is measured in #329. Steps 7 to 12 draw the board chrome and need no such row.
7. `01-done`, `12-finish`, `12-finish-plain` (id 7): the board draws the retired password task; removed per UG2.
8. `03-accounts-tour` (id 8): the step 3 page from the tours board `tour-accounts`, under `pages/steps`; `pages/tours/accounts` (#328) will link to it. `take the guide` leads to step 4, `got it` and `close` remove the card.
9. `05-salary--done-anchor` (id 9): named as in guide-tours.md (the brief says `guide-05-salary-done`); the offer links on to step 6 and draws no state change.

10. Replaced base boards, steps 7 to 9 and 12 (id 10, no page): `guide-07-ledger-tour`, `guide-08-*`, `guide-09-*` and `guide-12-today-tour` are replaced by the tours canvas boards (spec `guide.md` Changes).
11. `11-goal-do` (id 11): the canvas draws no goal dialog, so the ring on `[ new goal ]` and the two goal kinds lead to the done page.
12. `10-forecast-tour` (id 12): the chart is the board's own simplified line, as its caption says.
13. Older base boards (id 13, `guide-spot-*`, `guide-state-existing-data`, `guide-state-renamed`, `guide-variant-tablet-768`): the boards draw the Ledger with the tabs actual, planned and recurring and date filters, and Today with four pins; the tours canvas (steps 7 and 12) replaced both. The pages follow the boards they are measured against; the current Ledger and Today are the step 7 and step 12 pages.
14. `guide-err-password` (id 14, no page): retired with the temporary-password task (UG2).

The error dialog pages and the two tablet dialog pages (`guide-err-*`, `guide-variant-tablet-dialog`, `-768-dialog`) also use deviation 2. Dialog pages (steps 2, 5, 6, 7, 8 and 9: `02-account-dialog`, `05-salary-dialog`, `06-budget-dialog`, `07-entry-dialog`, `08-upcoming--dialog`, `09-rules--dialog`) also use deviation 2 (base scrim). No ratio or cluster tolerance is set yet; parity runs in the closing slice and any tolerance is then recorded here.

## Not in this package

- The controls that start the guide (`start the guide`, `take`, `again`, `resume`, `start over`) stay `data-handoff-inert`: the app opens the guide at the first open step.
- Tours, the Today re-offer and the header ⋮ menu rows (`help-menu-guide`, `help-menu-guide--menu`, the `tour this page` row): #328.
- `COPY-DECK.md`, `MOTION-SPEC.md`, `CONTRACT.md` (Ref-copy, Ref-motion, Ref-contract): #329. The motion figures read off the canvas are in `docs/design/specs/guide.md` § Motion.
- Retired boards (`guide-01-invited` (UG2), `guide-err-password` (UG2, deviation 14), `guide-04-categories-cant` (UG6)) and the boards the tours canvas replaces: see the spec.
- Levi art on the entry pages and `components.html`: see deviation 1.
- Base canvas boards replaced by the tours canvas (`guide-07-ledger-tour`, `guide-08-*`, `guide-09-*`, `guide-12-today-tour`): deviation 10.
- A new goal dialog and the starter drawer: the goals-starter package.
