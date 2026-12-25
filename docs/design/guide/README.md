# Guide: handoff package (slices a to d and f: entry points, steps 1 to 12, spotlight, states, errors, variants, page tours, re-offer notice, help rows)

An extension package on top of `../rising-dough-frontend/` (kind `extension`). It is built in slices on one branch (#324..#329, T-UG04a..f); this is slice f (page tours, overlay tours, the Today re-offer notice and the help menu rows, #328) on top of slices a to d. Open `index.html`.

## Source

- Canvas: <https://claude.ai/artifact/KU63LRxEj9i8APcWTh6Cmb> (`Rising Dough · Guide`, read only). The tours and changes canvas <https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3> supplies steps 1, 3, 4, 5, 7, 8, 9 and 12 (and the page tours of slice f).
- Spec: [`docs/design/specs/guide.md`](../specs/guide.md) (and [`guide-tours.md`](../specs/guide-tours.md) for the second canvas).
- Design system: Rising Dough — Sourdough ([`docs/design/system/`](../system/)); base package `../rising-dough-frontend/`.
- Delivered: 2026-12-14 (slice a), extended in slice f. Later slices extend this package whole.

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
| guide-12-finish | `pages/steps/12-finish.html` | no board (UG2, deviation 7; superseded by `../guide-rework/`) |
| guide-12-finish-plain | `pages/steps/12-finish-plain.html` | no board (UG2, deviation 7; superseded by `../guide-rework/`) |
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

Slice f boards (tours canvas <https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3>, dark and light; 390 only where the canvas draws one, the other pages' phone layout is derived from the 1440 board on the shipped phone chrome, spec guide-tours D1):

| Canvas board | Package page | Widths |
|---|---|---|
| tour-accounts | `pages/tours/accounts.html` | 1440 |
| tour-ledger-upcoming | `pages/tours/ledger-upcoming.html` | 1440, 390 |
| tour-ledger-recently-deleted | `pages/tours/ledger-recently-deleted.html` | 1440 |
| tour-plan-year | `pages/tours/plan-year.html` | 1440 |
| tour-plan-analytics | `pages/tours/plan-analytics.html` | 1440 |
| tour-plan-goals | `pages/tours/plan-goals.html` | 1440, 390 |
| tour-goal-detail | `pages/tours/goal-detail.html` | 1440 |
| tour-settings-prefs | `pages/tours/settings-prefs.html` | 1440 |
| tour-settings-fx | `pages/tours/settings-fx.html` | 1440 |
| tour-settings-security | `pages/tours/settings-security.html` | 1440 |
| tour-settings-users--admin | `pages/tours/settings-users.html` | 1440, 390 |
| tour-settings-users--member | `pages/tours/settings-member.html` | 1440 |
| tour-settings-feedback | `pages/tours/settings-feedback.html` | 1440 |
| tour-starter-drawer | `pages/tours/starter-drawer.html` | 1440, 390 |
| tour-paid-by | `pages/tours/paid-by.html` | 1440 |
| tour-new-entry | `pages/tours/new-entry.html` | 1440 |
| tour-feedback-dialog | `pages/tours/feedback-dialog.html` | 1440 |
| today-reoffer | `pages/entry/today-reoffer.html` | 1440, 390 |
| help-menu-guide | `pages/entry/help-menu-guide.html` | 1440, 390 |
| (no board) | `pages/entry/help-menu-guide--menu.html` | deviation 16 |

The parts board `PartHeader` is the header every tour board imports (deviation 15); the tour-accounts boards moved from `pages/steps/03-accounts-tour.html` to `pages/tours/accounts.html` (deviation 8).

## What changed

- **Where the CSS lives**: `static/css/tokens.css` (new tokens only) and `static/css/guide.css` (the guide components) are the feature CSS; the board-drawn page chrome (`b-*`) and its script are `pages/steps/board.css` and `pages/steps/board.js`, next to the step pages, and the entry pages, `components.html` and the tour pages link them from there.
- **Tokens** (`static/css/tokens.css`, new only): `--ring` (light `#c9400c`, dark `#d7ff5c`), `--gap-c` (the surface under a ringed control, ground by default), `--guide-card-w` (380 px; 440 px for the finish card), and the spotlight dim tokens `--guide-dim` (dark 0.8, light 0.7), `--guide-hole`, `--guide-veil`, and `--guide-shade` (the black the light category chip edge mixes in). No base token is redefined.
- **Components** (`static/css/guide.css`, `components.html`): card (waiting, done with fed line, done with Levi hidden, two tasks), ring on an outline and a filled control, pins 1..3, pill, field error and save failed (shipped `rd-field__error`, `rd-alert`), Today notice. The card, pill and spotlight rules for the dialog-open and phone cases are in `guide.css`; the steps that use them follow in #325 and #326.
- **Entry points** (section A): Meet Levi, guide welcome with and without Levi, the existing-user rollout, the Today notices after later and while paused, Settings › preferences › Guide section, the shortcuts sheet with the guide rows, the welcome sequence diagram, and the stop confirmation. Since #741 they are drawn on the board chrome (`pages/steps/board.css`, see below), as their canvas boards draw them.
- **Behaviour** (`static/js/guide.js`): `not now` removes the Today notice; Esc or a backdrop click on Meet Levi and on the welcome leaves like their ✕ (Meet Levi returns to Today with `starter_welcomed` unset; the welcome counts as later); the shortcuts sheet opens on load; pause collapses a card to the pill.
- **Wiring**: links go to the page the canvas leads to (`say hi` → welcome, `hide it` → plain welcome, `later` and ✕ → Today with the notice, `stop` → the confirmation, `keep it` → paused Today). Controls whose target is a step or chapter page that a later slice builds carry `data-handoff-inert` with that slice named.

## What changed (slice b)

- **Steps 1 to 6** (`pages/steps/`): each step has its waiting page with the ring, a dialog page where the canvas draws one, and a done page. The card, ring, pins, fed line and pill are the slice a components. Dialog pages are their own pages (the card at the left, the pill on phone and tablet); the dialog leaves by its close, cancel or save link.
- **Wiring**: ringed control leads to the next state, `back`, `skip` and `next` lead to the step pages, `pause` collapses the card to the pill, step 1 theme switch changes the theme, the Levi toggle leads to the hidden pages. The chapter and `take`, `again`, `start the guide` controls of slice a pages still say they are built later and are swapped in #328. `next` on step 6 done and `skip` lead to step 7 (#326) and are inert until then.
- **Real Levi art (#326)**: every `pages/steps/*.html` (steps 1 to 12) links `../../../goals-starter/static/css/tokens.css` and `starter.css` before the guide `tokens.css` and draws Levi with the shipped `rd-starter` badge art (the SVG of `goals-starter/pages/settings/preferences.html`; the Today card art of `goals-starter/pages/today/today.html` on step 12). `handoff.toml` declares `links_to = ["goals-starter"]`. The entry pages and `components.html` followed in #736 and #741.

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
- **Board chrome**: all of these draw the page as the boards draw it (`pages/steps/board.css`, additive: field error, alert, spotlight fade, pin marks), the real Levi art as the step pages. The step 1 to 6 do, done and tour pages are re-drawn with the board chrome (#739); the three step dialog pages (`02-account-dialog`, `05-salary-dialog`, `06-budget-dialog`) follow in their own item.
- **Wiring**: card `back`, `skip`, `next` lead to the neighbouring step pages, `take me back` to the step, `done for now` to Today, `next chapter` to step 7, dialog close and cancel to the step's do page, the tablet dialogs' save to the done page. Sample controls the board draws without a target (period arrows, row menus) are `data-handoff-inert`.

## What changed (slice f)

- **Page tours and overlay tours** (`pages/tours/`, 17 pages): every board of the tours, overlays pages of the tours canvas as its own page, drawn in the board chrome (`pages/steps/board.css`, the header with `?`, settings and sign out as the boards draw it, the page, the phone tab bar and the tour card: `tour · <page>`, `close`, `take the guide`, `got it`). `data-guide-pin="n"` is on the element each card line explains, matching the pin number. The tour pages are menu-open or dialog-open states as the boards draw them: the Ledger upcoming row menu, the goals row menu, the paid by existing, new entry and send feedback dialogs and Levi's drawer.
- **Today re-offer and help rows** (`pages/entry/today-reoffer.html`, `help-menu-guide.html`, `help-menu-guide--menu.html`): the notice with `show me what's new` and `not now`; the `?` menu of the board with the rows `tour this page` and `take the guide · 9 of 12` above the shipped rows; and, after 3.8.1 (#682, operator decision 2026-12-13: the guide boards are not redrawn), the same rows at the top of the shipped ⋮ menu (popover and phone sheet) on the starter-followups header, deviation 16. The app build (#342) uses the shipped ⋮ header, never the board header.
- **Board chrome additions** (`pages/steps/board.css`, additive): the tours canvas's own pieces (`t-menu`, `t-kv`, `t-section`, `t-cand`, `t-shelf`, `t-drawer`, the year grid), boxes and setting rows, category chips and goal tags as the canvas mixes them (base category colours), the canvas rule and backdrop colours as the goals-starter's `--goal-rule-strong` and `--goal-backdrop` (scoped to `.b-tour`, so the tours pages draw the exact overlay), and the link underline for a card link. No colour literal.
- **Parity**: the 50 artboards of the slice f pages (19 boards, dark and light, 1440 and the six 390 boards) were rendered offline from the tours canvas and compared with the pages: 0 differing pixels on every one, with no tolerance row. #329 repeats this with the full reference set.
- **Wiring**: tabs lead to the neighbouring tour or step pages (the Ledger actual and Plan budget tabs to the step 7 and step 10 tour pages, Settings categories to step 4), row menu items to the base overlays or tour pages (`paid by existing…` to the paid by existing tour, `override this month`, `edit rule`, promote, reconcile, new account, add user and invite to the base overlay pages), `restore` and the passkey `remove` take the row away, the segmented and radio controls select, `got it` and `close` close the card, `not now` hides the notice, the Levi badge opens the drawer tour. Controls the goals-starter package owns (new goal, allocate, release, the goal menu) stay `data-handoff-inert` with that reason, as do sample controls the board draws closed under the card.
- **Entry and state pages (wiring only)**: `start the guide`, `resume`, `resume at step 4` and `start over` lead to step 1 or step 4, the chapter `take` and `again` controls to the first step of their chapter (1, 2, 4, 7, 10, 12), and the shortcuts sheet rows `tour this page` and `take the guide` to the tour of the page (Today, Ledger, Plan, Accounts, Settings) and to step 4.
- **Levi art on the entry pages (#736)**: the entry pages link `../../../goals-starter/static/css/{tokens,starter}.css` and draw the shipped `rd-starter` art (badge art in the header, notices and the pill; the compact card art in Meet Levi and the welcome); deviation 1 was narrowed to `components.html` and retired in #741.

## What changed (#739, parity of steps 1 to 6)

- **Board chrome**: the step 1 to 6 do, done and tour pages (`01-*`, `02-account-do`, `02-account-done`, `03-accounts-tour`, `04-*`, `05-salary-do`, `05-salary--done-anchor`, `06-budget-do`, `06-budget-done`) draw the page as their boards do (`pages/steps/board.css`, `b-*`), like steps 7 to 12: header, bake hero, panel, settings and plan tabs, segmented controls, phone tab bar. Their cards, pills and wiring are unchanged. The three dialog pages stay as they were (deviation 6).
- **Levi art**: the badge art is the one each board draws for its state (sleepy art on steps 1 to 6), classes only.
- **Canvas colours**: `static/css/tokens.css` holds `--guide-cat-*`, the category colours the guide canvas defines for its chips (the base palette differs), used by the step 1 to 6 pages (`.b-canvas-cat`); the card border is the canvas's `--rule-strong` (`--goal-rule-strong`) on every board page.
- **Step 1**: the theme options and the Levi toggle are the board's segmented controls; `pages/steps/01-theme.js` saves the theme (`rd-theme`, as the base `theme-switch.js`) and marks the chosen option, so the page keeps the board's look until a choice is made. The option that leads to the other state is a link.
- **Parity**: every board of these pages passes the strict 0.1 % limit with no tolerance row, with `01-done` declared without a board (deviation 7, UG2, #744).

## What changed (#741, parity of the entry pages and components)

- **Board chrome**: `help-guide-entry`, `guide-welcome`, `guide-welcome-plain`, `guide-meet-levi`, `guide-welcome-flow`, `today-guide-later`, `today-guide-paused`, `settings-preferences-guide` and `components.html` draw the page as their boards do (`b-*` from `pages/steps/board.css`, `.ml` rules for the Meet Levi dialog, `.wf` rules for the flow board, `.gd` for the board document layout), replacing the base chrome that shifted the phone boards and the Today empty slot. The card border is the canvas's `--rule-strong` (`b-tour` on the page root).
- **Real Levi art on `components.html`**: the shipped goals-starter badge art in the fed lines, the pill and the notice.
- **Wiring**: close, `later`, `hide it`, `say hi`, `start the guide`, `resume`, the flow nodes and the shortcuts sheet rows lead to the pages the canvas leads to; the theme options apply the theme without the base script's start-up pass (`pages/entry/entry.js`), so the pressed option stays as the board draws it until a choice is made.
- **Parity**: every board of these pages passes the strict 0.1 % limit with no tolerance row, and `Ref-components` matches its board height (1950 px).

## Deviations

1. Levi art (retired in #741): `components.html` draws the shipped goals-starter art and the board chrome like every other page; no deviation row remains.
2. Overlays (retired in #329): the overlay mixes the goals-starter backdrop token (`--goal-backdrop`) at 80 % over the page dimmed to 35 %, as the boards do, on an absolutely placed layer; no deviation row remains.
3. `help-guide-entry` (id 3): the spec maps the name `help-menu-guide` to the tours canvas board with the header menu (built in slice f as `pages/entry/help-menu-guide.html` and `help-menu-guide--menu.html`). The base canvas board `help-guide-entry`, the shortcuts sheet, stays its own page, `pages/entry/help-guide-entry.html`.
4. Board `Main` (id 4, no page): a scenario document, not a screen. The steps table and the Levi notes are in the spec.

5. Replaced base boards (id 5, no page): `guide-01-make-it-yours`, `guide-03-accounts-tour`, `guide-04-categories-do`, `guide-05-salary-done` (1440 and p390, dark and light) are replaced by the tours canvas boards; their phone layout follows the 1440 board on the shipped chrome.
6. Chrome (retired in #740): the step 2, 5 and 6 dialog pages now draw the board chrome like the other step pages; no deviation row remains.
7. (Superseded by `../guide-rework/` pages `01-account-done`, `12-finish`, `12-finish-plain`, deviation 4 there.) `01-done` (id 7, no board), `12-finish`, `12-finish-plain` (id 7): the board draws the retired password task; removed per UG2. For `01-done` the four `guide-01-done` boards are dropped until the canvas is redrawn (#744). `12-finish` and `12-finish-plain` have no board of their own (`no_board`), like `guide-err-password` (14): they cannot match the board by text, spacing and layout.
8. `03-accounts-tour` (id 8, no board): the step 3 page under `pages/steps`, in the board chrome like `pages/tours/accounts.html`, of which it is the step 3 variant (#739). The tours board `tour-accounts` is now drawn by `pages/tours/accounts.html` in the board chrome (its `[[board]]` rows moved there). `take the guide` leads to step 4, `got it` and `close` remove the card.
9. `05-salary--done-anchor` (id 9): named as in guide-tours.md (the brief says `guide-05-salary-done`); the offer links on to step 6 and draws no state change.

10. Replaced base boards, steps 7 to 9 and 12 (id 10, no page): `guide-07-ledger-tour`, `guide-08-*`, `guide-09-*` and `guide-12-today-tour` are replaced by the tours canvas boards (spec `guide.md` Changes).
11. `11-goal-do` (id 11): the canvas draws no goal dialog, so the ring on `[ new goal ]` and the two goal kinds lead to the done page.
12. `10-forecast-tour` (id 12): the chart is the board's own simplified line, as its caption says.
13. Older base boards (id 13, `guide-spot-*`, `guide-state-existing-data`, `guide-state-renamed`, `guide-variant-tablet-768`): the boards draw the Ledger with the tabs actual, planned and recurring and date filters, and Today with four pins; the tours canvas (steps 7 and 12) replaced both. The pages follow the boards they are measured against; the current Ledger and Today are the step 7 and step 12 pages.
14. `guide-err-password` (id 14, no page): retired with the temporary-password task (UG2).

15. Parts board `PartHeader` (id 15, no page): the header part every tours board imports (1440 x 90), not a screen. Every tours and entry page draws it as the board does.
16. `help-menu-guide--menu` (id 16, no board): header and help menu follow 3.8.1 header D (`docs/design/specs/starter-followups-3.8.1.md`, #682); the guide boards predate it and are not redrawn. The page is the starter-followups header with the menu open and the guide rows `tour this page` and `take the guide · 9 of 12` above the shipped rows (the popover; the phone sheet has them too), as the 3.8.1 spec says the 3.9.0 guide adds them. It is rendered at 1440 and the phone sheet follows below 48 rem.
17. `tour-starter-drawer` (id 17, `pages/tours/starter-drawer.html`): the board draws the Levi art as an empty 120 x 96 box (its placeholder renders nothing); the page keeps that box empty so that the pins and spacing match. The app draws the drawer's own art there (goals-starter `pages/starter/drawer.html`).

Parity (#329): `--render --parity` is measured against the downloaded canvases with the strict 0.1 % / 52 px limits and no `ratio` or `cluster` row. Boards still over the limit at the delivery of #329 are listed in the issue's run report; they are open work, not accepted differences.

## Not in this package

- `guide-01-done` (1440 and p390, dark and light): the board still draws the password task UG2 retired; no `[[board]]` row until it is redrawn (UG2, #744, deviation 7).
- The controls that start the guide (`start the guide`, `take`, `again`, `resume`, `start over`) lead to the step pages; the app opens the guide at the first open step.
- The goals-starter dialogs a tour points at (new goal, allocate, release, the goal menu items): that package; the goal detail page is `pages/tours/goal-detail.html` (the tour) only.
- A page tour on every page: the 17 tours of the spec's table are built; `/today`, `/ledger`, `/plan?tab=budget` and `?tab=forecast`, `/settings?tab=categories` and `/plan/rules` reuse the step tours.
- Written in #743: [COPY-DECK.md](COPY-DECK.md), [MOTION-SPEC.md](MOTION-SPEC.md), [CONTRACT.md](CONTRACT.md) (Ref-copy, Ref-motion, Ref-contract). The motion figures are also in `docs/design/specs/guide.md` § Motion.
- Retired boards (`guide-01-invited` (UG2), `guide-err-password` (UG2, deviation 14), `guide-04-categories-cant` (UG6)) and the boards the tours canvas replaces: see the spec.
- Base canvas boards replaced by the tours canvas (`guide-07-ledger-tour`, `guide-08-*`, `guide-09-*`, `guide-12-today-tour`): deviation 10.
- A new goal dialog and the starter drawer: the goals-starter package.
