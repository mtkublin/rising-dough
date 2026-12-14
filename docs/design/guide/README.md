# Guide: handoff package (slice a: scaffold, components, entry points)

An extension package on top of `../rising-dough-frontend/` (kind `extension`). It is built in slices on one branch (#324..#329, T-UG04a..f); this is slice a. Open `index.html`.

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

## What changed

- **Tokens** (`static/css/tokens.css`, new only): `--ring` (light `#c9400c`, dark `#d7ff5c`), `--gap-c` (the surface under a ringed control, ground by default), `--guide-card-w` (380 px; 440 px for the finish card), and the spotlight dim tokens `--guide-dim` (dark 0.8, light 0.7), `--guide-hole`, `--guide-veil`. No base token is redefined.
- **Components** (`static/css/guide.css`, `components.html`): card (waiting, done with fed line, done with Levi hidden, two tasks), ring on an outline and a filled control, pins 1..3, pill, field error and save failed (shipped `rd-field__error`, `rd-alert`), Today notice. The card, pill and spotlight rules for the dialog-open and phone cases are in `guide.css`; the steps that use them follow in #325 and #326.
- **Entry points** (section A): Meet Levi, guide welcome with and without Levi, the existing-user rollout, the Today notices after later and while paused, Settings › preferences › Guide section, the shortcuts sheet with the guide rows, the welcome sequence diagram, and the stop confirmation. They sit on the base chrome (top bar, tab bar, hero, panel, tabs) and the base `dialog.js`, `segmented.js`, `shortcuts.js`, `theme-switch.js`.
- **Behaviour** (`static/js/guide.js`): `not now` removes the Today notice; Esc or a backdrop click on Meet Levi and on the welcome leaves like their ✕ (Meet Levi returns to Today with `starter_welcomed` unset; the welcome counts as later); the shortcuts sheet opens on load; pause collapses a card to the pill.
- **Wiring**: links go to the page the canvas leads to (`say hi` → welcome, `hide it` → plain welcome, `later` and ✕ → Today with the notice, `stop` → the confirmation, `keep it` → paused Today). Controls whose target is a step or chapter page that a later slice builds carry `data-handoff-inert` with that slice named.

## Deviations

1. Levi art (`[[deviation]]` id 1, six pages): drawn as a labelled placeholder (`g-levi`). The brief links the art from the goals-starter package; `check-handoff` `links` allows only the package and its base, and the brief forbids a copy. The app uses the shipped `rd-starter`. Parity on the Levi regions will not close until this is decided (see the report's questions).
2. Overlays (id 2, five pages): the overlay uses the base scrim (`--color-scrim`); the boards mix their own backdrop colour at 80 % over the page dimmed to 35 %. The package adds no backdrop token (the issue limits `tokens.css`).
3. `help-guide-entry` (id 3): the spec maps it to `pages/entry/help-menu-guide`, the tours canvas board with the header ⋮ menu, which #328 builds. This slice draws the base canvas board of the same name, the shortcuts sheet, as `pages/entry/help-guide-entry.html`; #328 adds `help-menu-guide` and `help-menu-guide--menu` (no_board).
4. Board `Main` (id 4, no page): a scenario document, not a screen. The steps table and the Levi notes are in the spec.

No ratio or cluster tolerance is set yet; parity runs in the closing slice and any tolerance is then recorded here.

## Not in this package

- Steps 1..12, spotlight boards, error and state boards, tablet variants (#325, #326, #327): the controls that lead there (`start the guide`, `take`, `again`, `resume`, `start over`) are `data-handoff-inert` until then.
- Tours, the Today re-offer and the header ⋮ menu rows (`help-menu-guide`, `help-menu-guide--menu`, the `tour this page` row): #328.
- `COPY-DECK.md`, `MOTION-SPEC.md`, `CONTRACT.md` (Ref-copy, Ref-motion, Ref-contract): #329. The motion figures read off the canvas are in `docs/design/specs/guide.md` § Motion.
- Retired boards (`guide-01-invited`, `guide-err-password`, `guide-04-categories-cant`) and the boards the tours canvas replaces: see the spec.
- Levi art: see deviation 1.
