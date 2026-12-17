# Guide — handoff spec

- Canvas: https://claude.ai/artifact/KU63LRxEj9i8APcWTh6Cmb (`Rising Dough · Guide`: Ref-components, Ref-copy, Ref-motion, Ref-contract; 69 distinct boards, 270 artboards; read only). Changes and additions: https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3 (see § Changes)
- Design doc (backend contract): https://claude.ai/artifact/7msG3EpswrGErUj7k9LBBC (read only). Levi and Meet Levi: https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg (unchanged, owned by #163)
- Design system: Rising Dough — Sourdough (docs/design/system/)
- Package: docs/design/guide/ (kind: extension, base: rising-dough-frontend), built by #324..#329 (T-UG04a..f)
- Issue: #322 (this spec), parent #225 · Requirements: docs/requirements.md guide section (T-UG01 #320) · Change request: docs/design/requests/2026-12-11-guide-tours.md, docs/design/requests/2026-12-13-one-header-menu.md
- Agreed with the operator: 2026-12-11 (guide canvases and tours), 2026-12-13 (header ⋮ menu; guide canvases not redrawn)

The guide walks a user through setting up the app with their own money in 12 steps (about ten minutes) on the real pages. A card in the corner says what to do, a ring marks the control to press, numbered pins explain a page. Nothing is simulated; everything entered stays. Where the canvas and this spec disagree, the canvas wins and the builder records a deviation ([ADR-0155](../../adr/0155-designer-skill-handoff-builder-and-package-template.md) §2).

## Components

| Piece | Class / attribute | Notes |
|---|---|---|
| Card | `g-card`, `g-card--left` | Fixed in the bottom-right corner, `--guide-card-w` 380 px (440 px for the finish summary). Top line `n/12 · chapter`, title, body, tasks (tick, optional marker), actions, optional fed line. Phone: bottom sheet. With a dialog open on wide viewports (1200 px and up, Ref-motion) it slides left (`g-card--left`); below 1200 px a pill takes its place. |
| Ring | `g-spot`, `g-spot--filled` | Outline on a control, filled on a primary button. Colour `--ring`. Added to the control named by the step's `data-guide-target`. |
| Pins | `g-pin`, `g-pinned`, `g-pins` | Numbers 1..n on explained elements; the card lists the same numbers. The rest of the page dims (spotlight) and pinned items stay lit. |
| Pill | `g-pill` | Collapsed card: `guide · n of 12`. While a dialog is open below 1200 px it is display-only (`role="status"`, inert under the modal): the card returns when the dialog closes, never over the form being filled (decided in #752). |
| Fed line | `g-fed` | One line under a done card, `Jar on the counter · Levi's fed`. Only while Levi is shown; no dough word otherwise. |
| Notice | `g-notice` | Today strip: later, paused, re-offer. |

Also drawn: field error and save-failed states (`rd-alert`, `[ try again ]`) using shipped `rd-*` components. Levi art is linked from `docs/design/rising-dough-goals-starter/`, not copied, or a numbered deviation. Ref-components is the component sheet (waiting, done with fed line, done with Levi hidden, two tasks, ring outline and filled, pins 1..3, pill, field error, save failed, Today notice).

## The 12 steps

Step keys, chapters and routes are `domain/guide.py` `STEPS` (#338). Ring target is `data-guide-target`. Steps marked ✱ are changed or replaced by the new canvas (§ Changes).

| # | Key | Chapter | Route | Ring target / tour | Ticks when |
|---|---|---|---|---|---|
| 1 ✱ | `make_it_yours` | 1 make it yours | `/settings?tab=prefs` | `theme` | theme picked (record only), optional Levi name, `keep these` |
| 2 | `account` | 2 where the money is | `/accounts` | `new-account` | an account exists |
| 3 ✱ | `accounts_tour` | 2 where the money is | `/accounts` | tour pins (`tour-accounts`) | `next` |
| 4 ✱ | `categories` | 3 give it a shape | `/settings?tab=categories` | `new-category` | first own (non-system) category |
| 5 ✱ | `salary` | 3 give it a shape | `/ledger?view=upcoming` | `new-entry` (kind repeats, income) | an active recurring income rule |
| 6 | `budget` | 3 give it a shape | `/plan?tab=budget` | `budget:<category>` (row ⋮ → override) | a budget saved on an own category |
| 7 ✱ | `entry` | 4 log what happens | `/ledger` | `new-entry`; tour pins | first actual entry |
| 8 ✱ | `planned` | 4 log what happens | `/ledger?view=upcoming` | `new-entry` (kind planned) | first planned entry |
| 9 ✱ | `recurring` | 4 log what happens | `/plan/rules` | `new-rule` (kind repeats) | first repeating expense rule |
| 10 | `ripple` | 5 see the ripple | `/plan?tab=budget` | pins spent, committed, left; `tab:forecast` | forecast tab opened |
| 11 | `goal` | 5 see the ripple | `/plan?tab=goals` | `new-goal` | first goal (skip allowed) |
| 12 ✱ | `today` | 6 your daily page | `/today` | tour, 6 pins | `finish` (summary: `You're set up.`) |

## Screens and states: board-to-page plan

Rule for every row: the builder renders the dark and light artboard at each drawn width from one page; phone (390) and light twins are not separate rows. Widths of the base canvas are 1440 / 1024 / 768 / 390 / 320; the tablet variants (1024, 768) are the `guide-variant-tablet-*` boards, other pages follow their 1440 board on the shipped chrome (derived, recorded as a deviation by the builder, as in `guide-tours.md` D1). A board "replaced" is listed under README "Not in this package". Pages live under `docs/design/guide/pages/`.

### Base canvas (Rising Dough · Guide)

| Section | Board | Package page | Note |
|---|---|---|---|
| Ref | Ref-components | `components.html` | piece sheet |
| Ref | Ref-copy | `COPY-DECK.md` | every card line |
| Ref | Ref-motion | `MOTION-SPEC.md` | see § Motion |
| Ref | Ref-contract | `CONTRACT.md` | states and endpoints |
| A entry | guide-welcome-flow | `pages/entry/guide-welcome-flow` | Meet Levi then welcome |
| A entry | guide-meet-levi | `pages/entry/guide-meet-levi` | Levi art unchanged |
| A entry | guide-meet-levi-rollout | `pages/entry/guide-meet-levi-rollout` | |
| A entry | guide-welcome | `pages/entry/guide-welcome` | |
| A entry | guide-welcome-plain | `pages/entry/guide-welcome-plain` | Levi hidden |
| A entry | today-guide-later | `pages/entry/today-guide-later` | notice |
| A entry | today-guide-paused | `pages/entry/today-guide-paused` | notice |
| A entry | settings-preferences-guide | `pages/entry/settings-preferences-guide` | Guide section |
| A entry | help-guide-entry | `pages/entry/help-menu-guide` (tours canvas board of the same job) | menu opener moved to header ⋮ (§ Changes) |
| A entry | guide-stop-confirm | `pages/states/guide-stop-confirm` | |
| B step 1 | guide-01-make-it-yours, -done, -levi-hidden, -levi-off | `pages/steps/01-*` | `01-make-it-yours` replaced by `step01-make-it-yours` |
| B step 1 | guide-01-invited | none | retired (UG2) |
| B step 2 | guide-02-account-do, -dialog, -done | `pages/steps/02-account-*` | |
| B step 3 | guide-03-accounts-tour | none | replaced by `tour-accounts` |
| B step 4 | guide-04-categories-do | none | replaced by `step04-categories--do` |
| B step 4 | guide-04-categories-done | `pages/steps/04-categories-done` | |
| B step 4 | guide-04-categories-cant | none | retired (UG6) |
| B step 5 | guide-05-salary-do, -dialog | `pages/steps/05-salary-*` | |
| B step 5 | guide-05-salary-done | none | replaced by `step05-salary--done-anchor-offer` |
| B step 6 | guide-06-budget-do, -dialog, -done | `pages/steps/06-budget-*` | |
| B step 7 | guide-07-entry-do, -dialog | `pages/steps/07-entry-*` | |
| B step 7 | guide-07-ledger-tour | none | replaced by `step07-ledger--tour` |
| B step 8 | guide-08-* (do, dialog, done) | none | replaced by `step08-upcoming--do`, `--dialog`, `--done` |
| B step 9 | guide-09-* (do, dialog, tour) | none | replaced by `step09-rules--do`, `--dialog`, `--tour` |
| B step 10 | guide-10-ripple-tour, guide-10-forecast-tour | `pages/steps/10-*` | |
| B step 11 | guide-11-goal-do, -done | `pages/steps/11-*` | |
| B step 12 | guide-12-today-tour | none | replaced by `step12-today--tour` |
| B step 12 | guide-12-finish, guide-12-finish-plain | `pages/steps/12-finish`, `12-finish-plain` | summary card 440 px |
| C spotlight | guide-spot-ledger, -ledger-hover, -today, -today-hover | `pages/states/guide-spot-*` | `guide-spotlight.js` |
| D errors | guide-err-account, -budget, -entry, -save-failed | `pages/states/guide-err-*` | |
| D errors | guide-err-password | none | retired (UG2) |
| D states | guide-state-resumed, -off-path, -dialog-closed, -existing-data, -chapter-done, -renamed | `pages/states/guide-state-*` | |
| E variants | guide-variant-already-done | `pages/states/guide-variant-already-done` | |
| E variants | guide-variant-tablet-1024, -tablet-dialog, -tablet-768, -tablet-768-dialog | `pages/states/guide-variant-tablet-*` | 1024 and 768 |

The rows name 68 of the canvas's 69 distinct boards (read off `canvas.json` by #324; the earlier count of 70 was one too many). The one unnamed board is `Main` (`Guide · scenario`, 1440 x 3700, a scenario document, no screen): it has no package page and is deviation 4 in the package README. The package README lists the canvas page index.

### Changes canvas (Rising Dough · Guide page tours and changes)

The 30 distinct boards of that canvas are the table in `docs/design/specs/guide-tours.md` § Screens and states, with their package pages. They are not repeated here.

## Behaviour (wiring)

| Control | Behaviour |
|---|---|
| Welcome `start the guide` | `POST /guide/start` scope all, 303 to the first open step's route. `later` and `✕` set later, the Today notice `The guide is here when you want it. About ten minutes.` follows. Shown once. |
| Meet Levi `say hi` | Keeps Levi shown, then the guide welcome. |
| Meet Levi `✕`, Esc, backdrop | Dismiss is not acknowledge: `starter_welcomed` stays unset, Meet Levi returns on the next Today load and the guide welcome waits behind it. |
| Meet Levi `hide it` | Sets `show_starter=false`; the welcome renders plain (`guide-welcome-plain`). |
| Welcome `✕` | Counts as later. `welcome_seen_at` is a separate flag from `starter_welcomed`. |
| Card `next` / `back` / `skip` | Move to the neighbour or mark skipped; `back` on step 1 stays. Never undoes data. |
| Card `pause` | Collapses to the pill; Today shows `Guide paused at step 4 of 12 · make your own categories.` with `resume` and `stop`. |
| `stop` | Opens `Stop the guide?` (`keep it`, `stop the guide`); confirm sets dismissed; accounts and entries are unchanged. |
| Do step | The ring sits on the target; the step ticks from real data (see table) with no reload, fed line on milestone steps, no duplicate toast. |
| Dialog open | The card slides left (wide viewports) or the pill shows; a dialog closed without a save shows the step's dialog-cancelled line, no server write. |
| Error | Field error `▲ …` or save failed: the card stays on the step, no fed line (`Not saved yet, so the step stays open.`). |
| Off path | Card on a page that is not the step's route: `take me back`. Resume after reload, tab or sign-in works from stored state. |
| Chapter scope | `take` on a chapter counts `2/3 · give it a shape`; after its last step the chapter-done state shows. |
| Settings › Guide | `Guide · n of 12 steps done`, six chapter rows (`take` / `again`), `resume at step n`, `start over` (skipped back to todo, done kept while true). |
| Finish | Summary card `You're set up.` and `[ done ]`; status finished; no celebration motion. |
| Help rows, tours, re-offer | As `guide-tours.md` § Behaviour. |
| Levi hidden | No fed line, no name task, no dough word; `data-starter-only` pins dropped, rest renumbered. |

## Copy

The copy is Ref-copy (`COPY-DECK.md` in the package). Strings changed by the new canvas are listed in `guide-tours.md` § Copy and win over Ref-copy for steps 1, 4, 5 and 9.

## Motion

From Ref-motion; the builder transcribes the table into `MOTION-SPEC.md`:

| Element | Motion | Reduced motion |
|---|---|---|
| Spotlight fade | opacity only, no blur; 160 ms ease-out (boards `guide-spot-*`, `Main` § Spotlight; Ref-motion has no row for it) | instant |
| Ring scroll to target | smooth scroll, `block: center` | instant |
| Card slide left with a dialog, 1200 px and up | transform, `translateX` to the left edge, 250 ms ease-in-out (Ref-motion) | jump |
| Card and pill with a dialog, below 1200 px | opacity and transform: the card fades and drops 8 px, the pill fades in, 200 ms (Ref-motion) | instant |
| Card enters | opacity and transform, 0 → 1 and `translateY(8px)` → 0, 200 ms ease-out | instant |
| Next step (card content) | opacity 1 → 0 → 1, content swapped at 0, 120 ms + 120 ms | instant swap |
| Ring appears | opacity and `scale(1.06)` → 1, once, 400 ms ease-out | opacity only, 0 ms |
| Ring moves on | old ring fades out, new one fades in, never travels, 150 ms each | instant |
| Task ticked | `.g-task__mark` opacity, ○ fades to ✓, 150 ms | instant |
| Fed line | the starter's fed reaction (`rd-starter.is-fed`) on the card line and the header badge, 700 ms | none |
| Today notice | opacity 0 → 1, 200 ms | instant |

Finish has no celebration motion. Where this spec gives no figure, the Ref-motion board is the source.

## Tokens

New tokens (package `static/css/tokens.css`, nothing else; no base token redefined):

| Token | Light | Dark | Use |
|---|---|---|---|
| `--ring` | `#c9400c` | `#d7ff5c` | ring and pin accent |
| `--gap-c` | `--ground` by default, `--panel` in the phone tab bar | same | the 3 px gap inside a ring on a filled control (Ref-components) |
| `--guide-card-w` | `380px` (`440px` finish summary) | same | card width |
| `--guide-dim` (spotlight dim) | `0.7` | `0.8` | opacity of the `--ground` colour laid over the page on tour steps; no blur (boards `Main` § Spotlight and `guide-spot-ledger`) |
| `--guide-hole` | `--rule-strong` (`--color-annotation`) | `#4a4a43` | 1 px outline of a lit slot; 2 px `--ring` on the hovered one (`guide-spot-ledger`, `guide-spot-ledger-hover`) |
| `--guide-veil` | `.45` | same | the other slots while one is hovered or focused (`guide-spot-ledger-hover`) |

## Data the app must provide

- Guide state per user (status, current step, scope, done / skipped steps and task ticks, welcome seen, version finished); `GUIDE_VERSION`.
- Facts for ticking: accounts, own categories, recurring income and expense rules, entries, budgets, goals, period anchor.
- Starter state (shown / hidden, name) for the fed line and plain variants.
- Counts for Settings › Guide and the help row `n of 12`.

## Changes

New canvas: https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3 (`Rising Dough · Guide page tours and changes`), specified in full in [docs/design/specs/guide-tours.md](guide-tours.md) with the change request `docs/design/requests/2026-12-11-guide-tours.md`. The base canvas stays unchanged.

| Base board | Change | Replacing or new board (see `guide-tours.md`) |
|---|---|---|
| Step 1 `guide-01-make-it-yours` | no password task; optional passkey hint | `step01-make-it-yours` |
| Step 3 tour (`guide-03-accounts-tour`) | replaced; also the `/accounts` page tour | `tour-accounts` |
| Step 4 `guide-04-categories-do` | system categories only, new copy | `step04-categories--do` |
| Step 5 `guide-05-salary-done` | anchor offer on `/ledger?view=upcoming` | `step05-salary--done-anchor-offer` |
| Step 7 `guide-07-ledger-tour` | current Ledger tabs | `step07-ledger--tour` |
| Step 8 `guide-08-*` | moved to `/ledger?view=upcoming` | `step08-upcoming--do`, `--dialog`, `--done` |
| Step 9 `guide-09-*` | moved to `/plan/rules` | `step09-rules--do`, `--dialog`, `--tour` |
| Step 12 `guide-12-today-tour` | six pins with Levi card, goals card | `step12-today--tour` |
| Added | tours for every page, tab and overlay | `tour-accounts` .. `tour-feedback-dialog` (`guide-tours.md`) |
| Added | Today re-offer | `today-reoffer` |
| Added | help rows | `help-menu-guide` |

Retired, not built: `guide-01-invited` (no temporary password, UG2), `guide-err-password` (UG2), `guide-04-categories-cant` (admin-only categories, UG6). Help menu: the canvases are not redrawn after 3.8.1; the rows sit in the header ⋮ menu (`docs/design/requests/2026-12-13-one-header-menu.md`). Board pages keep the board-drawn header for strict parity; one derived page `pages/entry/help-menu-guide--menu` (no_board, numbered deviation) shows the rows in the shipped ⋮ menu.

## Deviations

- D1: phone and tablet layouts not drawn follow the 1440 board on the shipped chrome (see `guide-tours.md` D1).
- D2: header on board pages is the board-drawn one (parity); the shipped ⋮ header is shown only on `help-menu-guide--menu`.

## Open questions

None.
