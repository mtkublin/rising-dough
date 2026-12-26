# Guide rework: handoff package (3.10.0)

An extension package on top of `../rising-dough-frontend/` (kind `extension`), linking the `guide` and `goals-starter` packages' `static/` (`links_to`). It redraws only what the 3.10.0 rework changes: where the guide card sits, how it layers with app dialogs, how lit targets and badges behave, the single welcome, the starter checklist, step 7's "how it works", the budget walkthrough, first-visit tours, Settings › Guide, pause, and the empty or deferred point states. Everything else stays as the `guide` package draws it. Open `index.html`.

## Source

- Canvas: <https://claude.ai/artifact/LhTpjjqgEk8DBrHhGUGRD5> (`Rising Dough · Guide rework`), 92 artboards (46 boards in light and dark) plus `Main` (read me first).
- Spec: [`docs/design/specs/guide-rework.md`](../specs/guide-rework.md), decisions D1 to D12.
- Copy: per wording doc final (wording v2 plus the review conditions). "Set aside" replaces "allocated" in 3.10.0.
- Design system: Rising Dough — Sourdough ([`docs/design/system/`](../system/)); base package `../rising-dough-frontend/`.
- Delivered: 2026-12-25.

Each package page carries every drawn size of its board: a `gr-v--wide` (1200 px and up), `gr-v--desk` (768 to 1199 px), `gr-v--deskwide` (768 px and up), `gr-v--phone` (under 768 px) and `gr-v--short` (under 500 px tall) block; only the matching one shows. Resize the window, or open the page at the board's size, to see each.

| Canvas board | Package page | Widths |
|---|---|---|
| Welcome, Welcome-plain, Today-later | `pages/entry/welcome.html`, `welcome-plain.html`, `today-later.html` | 1440, 390 / 1440 / 1440 |
| Place-accounts (-open, -short) | `pages/tours/accounts.html`, `accounts--open.html`, `accounts--short.html` | 1440, 1024, 390 / 390 / 667 × 375 |
| Geometry-planned (-menu) | `pages/tours/planned.html`, `planned--menu.html` | 1440, 390 / 390 |
| Dialog-pay | `pages/steps/06-pay--dialog.html` | 1440, 1024, 390 |
| Follow-done, Follow-arrive, Follow-off | `pages/steps/02-accounts-done.html`, `03-categories.html`, `pages/states/off-path.html` | 1440 / 1440, 390 / 1440, 390 |
| Starter-dialog, Starter-done, tour-starter-dialog | `pages/steps/03-starter-dialog.html`, `03-categories-done.html`, `pages/tours/starter-dialog.html` | 1440, 390 / 1440 / 1440, 390 |
| Anchor, Anchor-how | `pages/steps/07-anchor.html`, `07-anchor--how.html` | 1440, 390 |
| Budget-do, -dialog, -done, -month | `pages/steps/11-budget.html`, `11-budget--dialog.html`, `11-budget-done.html`, `12-one-month.html` | 1440 / 1440, 390 / 1440, 390 / 1440, 390 |
| State-out-of-range, -prerequisite, -paused | `pages/states/out-of-range.html`, `prerequisite.html`, `paused.html` | 1440, 390 |
| Tour-first-visit, Settings-guide | `pages/tours/plan-year--first.html`, `pages/settings/guide.html` | 1440, 390 |

## What changed

- **Placement (D1, D2).** The card takes the corner that leaves the active point and the control the step asks for uncovered; only the active point is spelled out, the others keep one line. On the phone the card is a peek bar above the tab bar (at most 50 % open, 85 % with "how it works" open); under 500 px tall it docks as a 300 px rail.
- **Holes and badges (D3, D5).** 6 px hole padding; neighbours closer than 12 px share one hole and one badge (`3·4`); badges sit outside the hole. A phone row menu is the base's bottom sheet; the point opens it and rings the item.
- **Dialogs (D4).** From 1200 px the card sits beside the dialog, above its backdrop; below 1200 px the instruction is a strip inside the dialog. The card is never dimmed behind a modal.
- **Flow (D6 to D11).** Forward labels (`next: Categories`, `now on …`, `continue: …`), the single welcome with "Make it yours", the starter checklist, step 7's window and disclosure, the budget walkthrough, first-visit tours and Settings › Guide, the pause pill.
- **States (D12).** Out-of-range, prerequisite and off-path cards.
- New tokens: `static/css/tokens.css` (layout only, no colour). New classes: `static/css/guide-rework.css`. Wiring: `static/js/guide-rework.js`.

## Deviations

1. `static/css/board.css` is a copy of `../guide/pages/steps/board.css` (the board chrome). `links_to` allows a sibling's `static/` only, and that file lives under the guide package's `pages/`. Keep the two in step until the guide package moves it to `static/`.
2. The app's own page content (headers, tables, dialogs) is chrome for the guide and is marked `data-handoff-inert`; its behaviour is the base package's. Only the guide's controls are wired.
3. Links to guide steps this package does not redraw (steps 1, 4, 5, 8, 10, 13 to 15) go to `index.html`; the `guide` package keeps those boards.
4. Three pages have no canvas board (`no_board`, deviation 4): `pages/steps/01-account-done.html`, `12-finish.html`, `12-finish-plain.html`. They are drawn from the spec and the approved wording (step 1 done, finish card), without the retired password task (UG2); the canvas boards are follow-up #797. They supersede the guide package's `01-done` and `12-finish*` pages.

## Not in this package

- Steps and tours the rework keeps as they are: see `../guide/`.
- Motion: unchanged from `../guide/MOTION-SPEC.md` (the card moves corners with the guide's existing 160 ms fade; reduced motion: no movement).
- The welcome at 320 px and the step 11 do and step 3 done boards at 390 px: the 390 board's rules apply (spec, "States not drawn").
