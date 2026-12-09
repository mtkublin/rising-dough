# Rising Dough · Upcoming and Rules (extension package)

Static HTML and CSS for Ledger › upcoming, Plan › rules and the paid-by-existing flow. It extends the base package
`../rising-dough-frontend/` and links its `static/` by relative path; it copies none of it. Open **`index.html`**
from disk (theme switch: system · light · dark); **`components.html`** shows the new pieces.

## Source
- Canvas: https://claude.ai/artifact/JAjAyWFFX1mg8ZEwpjMWNA (*Rising Dough · Ledger upcoming + Plan rules*, dark page and light page; agreed with the operator 2026-12-08).
- Spec: `docs/design/specs/upcoming-and-rules.md`; change request `docs/design/requests/2026-12-08-upcoming-paid-by.md`; feature #474, task T-LU04 (#480).
- Design system: Rising Dough · Sourdough (`docs/design/system/`). Delivered 2026-12-08.

## What changed
- **New pages:** `ledger/upcoming` (+ `--next`, `--all`, `--empty`, `--no-match`, `--phone`, `--linked`, `--phone-link`), `plan/rules` (+ `--expanded`, `--empty`, `--phone`). They replace the base's `ledger/planned*` and `ledger/recurring*`.
- **New overlays:** `period-picker--range`, `upcoming-type-filter`, six `row-menu--upcoming-*` menus, two phone action sheets, `row-menu--rule`, `toasts--upcoming`, `paid-by` (+ `--search`, `--empty`, `--error`, `--phone`), `delete-rule`, `delete-account--blocked-planned-rules`.
- **One feature stylesheet:** `static/css/upcoming.css` (tokens only; linked by these pages, not part of the base `main.css`). No new tokens.
- **Edited in the base package, in place:** the ledger tabs are `actual · upcoming` and the Plan tabs `budget · year · rules · forecast · analytics` on every ledger and plan page and in its `index.html`; `ledger/planned*`, `ledger/recurring*` and the overlays `row-menu--planned`, `row-menu--recurring` and `row-menu--upcoming` are removed and every link to them goes to the pages here; `overlays/override--occurrence` (Taxes, "formula gives 3,080.65 for nov"), `overlays/edit-category` ("locked by 41 entries" with `2 planned` and `3 rules` links) and `overlays/delete-account--blocked-planned` (link `view recurring rules` to `plan/rules`) follow the canvas. Their boards are not part of this check because the base package is not checked against the template (ADR-0155 section 5).
- Example figures are checked page by page: day nets, hero in, out and net equal the sums of the rows shown (Taxes is 3,080.65 for nov on every page it appears).

## Deviations
Numbered like the `[[deviation]]` rows in `handoff.toml`. The base package is not part of this check. Pieces boards (menus, dialogs, toasts, empty states, sheets) are compared piece by piece: each page has a `region` (the piece's crop of the artboard) and a `selector` (the page element), so the ratios below are like-for-like, not a page against a whole board. Every ratio over 0.05 has a numbered cause here; ratios are the measured value rounded up, cluster caps the measured largest region rounded up.

1. upcoming.css maps the canvas raw sizes without a token to the nearest size tokens: 880 px detail grid to --layout-reading (820), 360 px candidate list to --size-picker-list (300), 92 px candidate date column to --size-pct (96), 220 px row menu to the base --size-menu (200); candidates and details differ by those pixels.
2. Open row menus are native popovers placed under the row button by row-menu.js (the base behaviour); the canvas draws them as static rd-menu--static inside up-menu-anchor, which the package does not ship. Page: `ledger/upcoming--linked`.
3. The phone page keeps the base fixed tab bar; the canvas draws the tab bar in flow under the list (rd-tabbar--static) with extra bottom space. Page: `ledger/upcoming--phone`.
4. The base rd-dialog is 520 px wide (rd-dialog--sm 440 px); the canvas piece is 560 px (340 px), so hero, rows and buttons reflow and text sits at other x. Pages: `overlays/paid-by`, `--search`, `--empty`, `--error`, `overlays/delete-account--blocked-planned-rules`.
5. The canvas draws the phone sheets as 343 px cards inset 16 px; the page sheet is the base full-bleed 375 px bottom sheet, so every line shifts 16 px. Pages: `overlays/paid-by--phone`, `overlays/row-menu--upcoming-phone`, `overlays/row-menu--upcoming-phone-linked`.
6. The page menu is the base rd-menu (rows from --size-control-sm, 1 px taller than the canvas piece), so item rows sit 1 px lower and every text line differs. Pages: all `overlays/row-menu--*` and `overlays/upcoming-type-filter`.
7. The canvas toasts are a fixed 441 px with the action pill after the text; the page toasts hug their text (331 to 371 px), so the pill and the tail differ. Page: `overlays/toasts--upcoming` (six toasts, one board row each; the page ratio is the largest).
8. The canvas range picker is 340 px wide and 470 px tall; the page maps its raw sizes to --size-picker-list and the base period picker (301 x 434 px). Page: `overlays/period-picker--range`.
9. The canvas piece is a stand-alone card (1200 px wide, or 520 px for no-match); the page screenshots the whole panel (1280 px, or the full-width card), so the width and the left offsets differ. Pages: `ledger/upcoming--empty`, `ledger/upcoming--no-match`, `plan/rules--empty`.
10. `ledger/upcoming--phone-link` has no board row (`no_board`): the canvas draws the phone paid-by flow as three stacked pieces (action sheet, paid-by sheet, linked action sheet), each its own overlay page here; the phone list with a linked row has no artboard of its own.
11. `plan/rules--phone` has no board row (`no_board`): the canvas has no phone board for Rules; the page is derived from `ledger/upcoming--phone` (rows with the state in the sub line, the row menu opens the action sheet).
12. `plan/rules--expanded` has no board row (`no_board`): the PlanRules board draws Salary and Taxes open (that is `plan/rules`); the state with only the Taxes formula rule open is not drawn on the canvas.
13. `overlays/delete-rule` has no board row (`no_board`): the canvas has no board for the delete-rule confirmation; it follows the delete-account confirm dialog (CategoryLinks) and the Rules page.
14. Pages are drawn at 1440 (and 375 for phone) like the canvas; 1024 is held by the base layout rules (rd-table-scroll, phone rows) and has no board.

Also recorded here: `up-menu-anchor` is not shipped (deviation 2). The scaffolding classes `up-anno`, `up-board`, `up-piece` and `up-bar` are not shipped (spec). `rd-menu--static` and `rd-dialog--static` stay canvas-only; open states are their own pages.
Controls with `data-handoff-inert`: the open menus of `ledger/upcoming--linked` and of the `row-menu--upcoming-skipped`, `-linked-recurring`, `-linked-planned` and `-phone-linked` pages sit below the 900 px viewport that `check_handoff.py` clicks in ("open menu sits below the 900 px check viewport; its links are real", the same links are wired and clicked on the pages whose menus open near the top); overlay pages with a modal (`delete-account--blocked-planned-rules`) mark the page behind the dialog inert in the same way, and an already-picked radio is marked inert. Links to base package pages are real relative links (`../../../rising-dough-frontend/pages/...`), checked by `links`.

## Not in this package
- The base package pages, scripts, fonts and icons: used from `../rising-dough-frontend/`.
- Boards of the three overlays edited in the base package (`override--occurrence`, `edit-category`, `delete-account--blocked-planned`), see What changed.
- Application code: the screens are built from this package in later tasks (issue #481).
