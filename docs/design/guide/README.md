# Guide: handoff package (slices a and b: entry points, steps 1 to 6)

An extension package on top of `../rising-dough-frontend/` (kind `extension`). It is built in slices on one branch (#324..#329, T-UG04a..f); this is slice b (steps 1 to 6) on top of slice a. Open `index.html`.

## Source

- Canvas: <https://claude.ai/artifact/KU63LRxEj9i8APcWTh6Cmb> (`Rising Dough · Guide`, read only). The tours and changes canvas <https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3> is built in later slices.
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

## What changed

- **Tokens** (`static/css/tokens.css`, new only): `--ring` (light `#c9400c`, dark `#d7ff5c`), `--gap-c` (the surface under a ringed control, ground by default), `--guide-card-w` (380 px; 440 px for the finish card), and the spotlight dim tokens `--guide-dim` (dark 0.8, light 0.7), `--guide-hole`, `--guide-veil`. No base token is redefined.
- **Components** (`static/css/guide.css`, `components.html`): card (waiting, done with fed line, done with Levi hidden, two tasks), ring on an outline and a filled control, pins 1..3, pill, field error and save failed (shipped `rd-field__error`, `rd-alert`), Today notice. The card, pill and spotlight rules for the dialog-open and phone cases are in `guide.css`; the steps that use them follow in #325 and #326.
- **Entry points** (section A): Meet Levi, guide welcome with and without Levi, the existing-user rollout, the Today notices after later and while paused, Settings › preferences › Guide section, the shortcuts sheet with the guide rows, the welcome sequence diagram, and the stop confirmation. They sit on the base chrome (top bar, tab bar, hero, panel, tabs) and the base `dialog.js`, `segmented.js`, `shortcuts.js`, `theme-switch.js`.
- **Behaviour** (`static/js/guide.js`): `not now` removes the Today notice; Esc or a backdrop click on Meet Levi and on the welcome leaves like their ✕ (Meet Levi returns to Today with `starter_welcomed` unset; the welcome counts as later); the shortcuts sheet opens on load; pause collapses a card to the pill.
- **Wiring**: links go to the page the canvas leads to (`say hi` → welcome, `hide it` → plain welcome, `later` and ✕ → Today with the notice, `stop` → the confirmation, `keep it` → paused Today). Controls whose target is a step or chapter page that a later slice builds carry `data-handoff-inert` with that slice named.

## What changed (slice b)

- **Steps 1 to 6** (`pages/steps/`): each step has its waiting page with the ring, a dialog page where the canvas draws one, and a done page. The card, ring, pins, fed line and pill are the slice a components. Dialog pages are their own pages (the card at the left, the pill on phone and tablet); the dialog leaves by its close, cancel or save link.
- **Wiring**: ringed control leads to the next state, `back`, `skip` and `next` lead to the step pages, `pause` collapses the card to the pill, step 1 theme switch changes the theme, the Levi toggle leads to the hidden pages. The chapter and `take`, `again`, `start the guide` controls of slice a pages still say they are built later and are swapped in #328. `next` on step 6 done and `skip` lead to step 7 (#326) and are inert until then.
- **Real Levi art, how to flip (#326)**: once `render_checks` allows `links_to` requests, on every `pages/steps/*.html` (a) add `<link rel="stylesheet" href="../../../goals-starter/static/css/tokens.css">` and `.../starter.css` before the guide `tokens.css` link, and (b) replace each `<span class="g-levi g-levi--badge" ...></span>` with `<span class="rd-starter rd-starter--badge" data-state="sleepy" role="img" aria-label="Levi the starter" data-starter-only>` plus the `<svg class="rd-starter__badge-art">` badge art copied from `goals-starter/pages/settings/preferences.html`. Then narrow deviation 1 to the entry pages.
- **Levi**: `handoff.toml` declares `links_to = ["goals-starter"]`. The step pages still draw the placeholder: `check-handoff --render` does not yet allow requests into a `links_to` sibling (`render_checks` builds its allowed list from the package and base only), so linking the real art fails the render check. Once that is fixed the step pages swap to the linked `rd-starter` art.

## Deviations

1. Levi art (`[[deviation]]` id 1, six entry pages): entry and step pages use a labelled placeholder (`g-levi`); the swap to the linked goals-starter art waits for the render check to allow `links_to` requests (see What changed, slice b).
2. Overlays (id 2, five pages): the overlay uses the base scrim (`--color-scrim`); the boards mix their own backdrop colour at 80 % over the page dimmed to 35 %. The package adds no backdrop token (the issue limits `tokens.css`).
3. `help-guide-entry` (id 3): the spec maps it to `pages/entry/help-menu-guide`, the tours canvas board with the header ⋮ menu, which #328 builds. This slice draws the base canvas board of the same name, the shortcuts sheet, as `pages/entry/help-guide-entry.html`; #328 adds `help-menu-guide` and `help-menu-guide--menu` (no_board).
4. Board `Main` (id 4, no page): a scenario document, not a screen. The steps table and the Levi notes are in the spec.

5. Replaced base boards (id 5, no page): `guide-01-make-it-yours`, `guide-03-accounts-tour`, `guide-04-categories-do`, `guide-05-salary-done` (1440 and p390, dark and light) are replaced by the tours canvas boards; their phone layout follows the 1440 board on the shipped chrome.
6. Chrome (id 6, every step page): the pages use the base package chrome and components, not the canvas re-drawing of them; pixel parity is measured in #329.
7. `01-done` (id 7): the board draws the retired password task; removed per UG2.
8. `03-accounts-tour` (id 8): the step 3 page from the tours board `tour-accounts`, under `pages/steps`; `pages/tours/accounts` (#328) will link to it. `take the guide` leads to step 4, `got it` and `close` remove the card.
9. `05-salary--done-anchor` (id 9): named as in guide-tours.md (the brief says `guide-05-salary-done`); the offer links on to step 6 and draws no state change.

Dialog pages also use deviation 2 (base scrim). No ratio or cluster tolerance is set yet; parity runs in the closing slice and any tolerance is then recorded here.

## Not in this package

- Steps 7..12, spotlight boards, error and state boards, tablet variants (#326, #327): the controls that lead there (`start the guide`, `take`, `again`, `resume`, `start over`) are `data-handoff-inert` until then.
- Tours, the Today re-offer and the header ⋮ menu rows (`help-menu-guide`, `help-menu-guide--menu`, the `tour this page` row): #328.
- `COPY-DECK.md`, `MOTION-SPEC.md`, `CONTRACT.md` (Ref-copy, Ref-motion, Ref-contract): #329. The motion figures read off the canvas are in `docs/design/specs/guide.md` § Motion.
- Retired boards (`guide-01-invited` (UG2), `guide-err-password` (UG2), `guide-04-categories-cant` (UG6)) and the boards the tours canvas replaces: see the spec.
- Levi art on the entry pages: see deviation 1.
