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
Numbered like the `[[deviation]]` rows in `handoff.toml` (1 to 8). The base package is not part of this check.

1. upcoming.css maps the canvas raw sizes without a token to the nearest size tokens: 880 px detail grid to --layout-reading (820), 360 px candidate list to --size-picker-list (300), 92 px candidate date column to --size-pct (96), 220 px row menu to the base --size-menu (200); menus and candidates differ by those pixels. Pages: `ledger/upcoming--linked`, `overlays/paid-by`, `overlays/paid-by--empty`, `overlays/paid-by--error`, `overlays/paid-by--phone`, `overlays/paid-by--search`, `overlays/row-menu--rule`, `overlays/row-menu--upcoming-linked-planned`, `overlays/row-menu--upcoming-linked-recurring`, `overlays/row-menu--upcoming-phone`, `overlays/row-menu--upcoming-phone-linked`, `overlays/row-menu--upcoming-planned`, `overlays/row-menu--upcoming-promoted`, `overlays/row-menu--upcoming-recurring`, `overlays/row-menu--upcoming-skipped`.
2. Row menus are native popovers placed under the row button by row-menu.js (the base behaviour); the canvas draws them as static rd-menu--static inside up-menu-anchor, which the package does not ship. Pages: `ledger/upcoming--linked`, `overlays/row-menu--upcoming-linked-planned`, `overlays/row-menu--upcoming-linked-recurring`, `overlays/row-menu--upcoming-phone`, `overlays/row-menu--upcoming-phone-linked`, `overlays/row-menu--upcoming-planned`, `overlays/row-menu--upcoming-promoted`, `overlays/row-menu--upcoming-recurring`, `overlays/row-menu--upcoming-skipped`.
3. The phone page keeps the base fixed tab bar; the canvas draws the tab bar in flow under the list (rd-tabbar--static) with extra bottom space. Pages: `ledger/upcoming--phone`, `overlays/paid-by--phone`, `overlays/row-menu--upcoming-phone`, `overlays/row-menu--upcoming-phone-linked`, `plan/rules--phone`.
4. The canvas draws this piece on a pieces board (dashed up-anno labels, up-board and up-piece layout, neighbouring pieces); the package draws it as a real page with the piece open on its screen, so the board only matches in size and chrome. Pages: `ledger/upcoming--empty`, `ledger/upcoming--no-match`, `ledger/upcoming--phone-link`, `overlays/delete-account--blocked-planned-rules`, `overlays/delete-rule`, `overlays/paid-by`, `overlays/paid-by--empty`, `overlays/paid-by--error`, `overlays/paid-by--phone`, `overlays/paid-by--search`, `overlays/period-picker--range`, `overlays/row-menu--rule`, `overlays/row-menu--upcoming-linked-planned`, `overlays/row-menu--upcoming-linked-recurring`, `overlays/row-menu--upcoming-phone`, `overlays/row-menu--upcoming-phone-linked`, `overlays/row-menu--upcoming-planned`, `overlays/row-menu--upcoming-promoted`, `overlays/row-menu--upcoming-recurring`, `overlays/row-menu--upcoming-skipped`, `overlays/toasts--upcoming`, `overlays/upcoming-type-filter`, `plan/rules--empty`.
5. No phone board for Rules: the page is derived from ledger/upcoming--phone (rows with the state in the sub line, the row menu opens the action sheet). Pages: `plan/rules--phone`.
6. plan/rules--expanded has the Taxes formula rule open and Salary collapsed; the PlanRules board draws both open. Pages: `plan/rules--expanded`.
7. overlays/delete-rule (delete confirmation of a rule, D2) has no board; it follows the delete-account confirm dialog on the Rules page and is mapped to the PlanRules board for the backdrop. Pages: `overlays/delete-rule`.
8. Pages are drawn at 1440 (and 375 for phone) like the canvas; 1024 is held by the base layout rules (rd-table-scroll, phone rows) and has no board.

Also recorded here: `up-menu-anchor` is not shipped (deviation 2). The scaffolding classes `up-anno`, `up-board`, `up-piece` and `up-bar` are not shipped (spec). `rd-menu--static` and `rd-dialog--static` stay canvas-only; open states are their own pages.
The open menus of `ledger/upcoming--linked` and of the `row-menu--upcoming-skipped`, `-linked-recurring`, `-linked-planned` and `-phone-linked` pages sit below the 900 px viewport that `check_handoff.py` clicks in, so they carry `data-handoff-inert` ("open menu sits below the 900 px check viewport; its links are real"); the same links are wired and clicked on the pages whose menus open near the top. Overlay pages with a modal (`delete-account--blocked-planned-rules`) mark the page behind the dialog inert in the same way, and an already-picked radio is marked inert.
The parity ratios in `handoff.toml` are the measured differences of each page against its artboard, rounded up; pages without a ratio match within the default 0.1 %.

## Not in this package
- The base package pages, scripts, fonts and icons: used from `../rising-dough-frontend/`.
- Boards of the three overlays edited in the base package (`override--occurrence`, `edit-category`, `delete-account--blocked-planned`), see What changed.
- Application code: the screens are built from this package in later tasks (issue #481).
