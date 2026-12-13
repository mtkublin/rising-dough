# Rising Dough · Starter follow-ups 3.8.1 (extension package)

Static HTML, CSS and JS for four small fixes to the shipped Starter (Levi) release: one header menu (also the phone
header overlap), the milestone toast, the check-in row of the Levi card and the empty starter drawer. It extends the
base package `../rising-dough-frontend/` and links its `static/` by relative path; it copies none of it. Open
**`index.html`** from disk (theme switch: system, light, dark); **`components.html`** shows the new pieces.

Only the options the operator agreed are built; the canvas also holds the shipped ("now") boards and the options that were not chosen, and they have no page here.

## Source
- Canvas: https://claude.ai/artifact/4NmhwLcuHAJJUmKH21sd3U (*Rising Dough · Starter follow-ups 3.8.1*, version `1797182052-3c5c`; header option D, option A elsewhere; agreed with the operator 2026-12-13).
- Spec: `docs/design/specs/starter-followups-3.8.1.md`; change request `docs/design/requests/2026-12-13-one-header-menu.md`; issues #682 (header), #683 (toast), #705 (check-in row), #699 (empty drawer).
- Design system: Rising Dough · Sourdough (`docs/design/system/`). Delivered 2026-12-13.

## What changed
- **Header (#682), 4 pages:** `header/header` (1024 px), `header--menu` (menu open), `header--phone` (390 px), `header--sheet` (sheet open). One 44 px ⋮ button (`rd-btn rd-btn--icon rd-topbar__help`, sprite icon-more, `aria-label="Menu"`, `aria-haspopup="menu"`) replaces the `?` button, the `settings` link and the `sign out` button. From 768 px it opens the `.rd-help__menu` popover (incl. `--start` for 768 to 1023 px); below 768 px it opens the help sheet (`.rd-help-sheet`, caption MENU). Rows: keyboard shortcuts `?`, send feedback `f`, your reports, a line (`hr.rd-menu__sep`), settings `g s` (link), sign out (the POST form button with the CSRF field). At 390 px the header is one row (brand, badge, ⋮) and the brand is never covered. No new component, icon or token. The 3.9.0 guide adds its rows above the help rows.
- **Milestone toast (#683), `toast/milestone` (390 and 1440 px):** optional `.rd-toast__icon` (44 px circle, `color-ground`) before the text, holding the Levi badge; `.rd-toast--icon` trims the start padding to `space-1-5`. `.rd-toast__action` is `size-control` (44 px) tall at every width. Other toasts are unchanged.
- **Levi card check-in row (#705), `today/levi-card--phone` (390 px):** below 768 px `.rd-levi` is a two-column grid (art | text); the art spans the head and the line, `.rd-levi__check` spans both columns under them. The check-in button never wraps (44 px high); `nothing on <day>?` wraps under it. From 768 px nothing changes.
- **Empty drawer (#699), `starter/drawer--dormant-empty` (390 px):** with no feeds `RECENT FEEDS` stays and the list becomes `p.rd-feeds__empty` (muted, top hairline, `Nothing fed lately.` and the link `log something →`, the same target as the dormant card's `[ log something ]`).
- **Wiring.** ⋮ toggles the menu (`static/js/app-menu.js`: `aria-expanded`, arrows, Home, End, Esc and a click outside close it, focus returns to ⋮); below 768 px it opens the sheet, whose close goes back to `header--phone`. keyboard shortcuts opens the base shortcuts dialog (the `?` key still does); settings is a link to the base settings page; sign out is the base stand-in form to sign in. The badge, `milestones` and `open →` lead to the drawer page; the drawer's close goes back to the card page; `log something →` goes to the base new-entry dialog. `[ nothing to log today ]` and `nothing on saturday?` show the covered line with `undo` (`static/js/levi-checkin.js`, a stand-in for the server).
- **New CSS** in `static/css/starter-followups.css` (header menu and sheet, toast icon cell and action, `rd-levi` grid, drawer, empty line; the change of this round is marked NEW), **tokens** in `static/css/tokens.css` (the `--starter-*` Levi colours and `--starter-*-w` sizes, repeated from the goals-starter package, deviation 2; no base token redefined, no new colour).
- **Focus after a toast dialog.** When the drawer (or any dialog opened from a toast) closes, focus moves to the header Levi badge (`.rd-badge-btn`), falling back to `#main`. This is behaviour only and has no board; the static drawer page goes back to the card page instead.

## Deviations
Numbered like the `[[deviation]]` rows in `handoff.toml`. None widens a parity tolerance: every board passes the strict 0.1 % and 52 px.

1. **The drawer page is compared by pieces** (`starter/drawer--dormant-empty`). The `Drawer--A-390` board draws Levi 300 px wide and the sheet without a shadow, because `starter-motion.css` (which sets the card to 200 px) is not linked on the board and the sheet is a non-modal div. The package keeps the shipped 200 px card and the modal's shadow, so the whole board cannot match. The five `[[board]]` rows per theme crop the pieces this change carries: the title, the close button, the state line, the RECENT FEEDS block and the GETTING SET UP block (all pixel-equal). Question for the designer: the board's 300 px jar; the package says 200 px.
2. **Repeated, not linked.** An extension may link only the base package, so the Levi art colours (`--starter-*` tokens, the `c-*` cell classes, the art sizes) and the header menu, sheet, card and drawer rules are repeated here from the goals-starter and feedback packages and the shipped app (same values; the feedback package's `?` menu is the earlier version of this one). The canvas's `bubbly` art is the goals-starter's `rising` cells (the same inline SVG with token classes).
3. **Stand-in page, one screen.** The page behind the header, the toast and the card is the canvas's stand-in (`left to spend per day 121.87`), not Today's hero. Every page is one screen high like its artboard (`sf-board`), and the toast root, modal and backdrop are positioned in that screen instead of fixed to the viewport (the same place on screen; Chromium rasterises the shadow of a fixed layer narrower than the canvas).
4. **Toast and tab bar.** The toast root sits level with the phone tab bar (z-index) so the bar is drawn over the toast's shadow, like the canvas; the shipped toast root is above the bar. The toast does not leave after 8 s here (`toast.js` is not loaded) so the state stays on screen.
5. **Inert rows.** `send feedback` and `your reports` carry `data-handoff-inert`: the feedback dialog and the reports pages are the feedback package's. Everything else in the menu works.
6. **Check-in stand-in.** The check-in buttons are a static stand-in (the covered Today page is the goals-starter package's); the badge, `open →` and `milestones` lead to this package's drawer page and its close goes back to the card page.
7. **Levi is a still.** The idle loops and one-shot flashes (`starter-motion`) are not in this package; the art is the goals-starter package's layered inline SVG, its hidden layers stay hidden.

## Not in this package
- The shipped ("now") boards and the options not chosen (Header A, B, C; Toast B; Check-in B, C; Drawer B): they stay on the canvas as a record.
- Header 1440 px, header 375 px, check-in 375 px and drawer 1440 px are derived from the pages (no board).
- The 3.9.0 guide rows at the top of the menu (`tour this page`, `take the guide`): delivered with the guide.
- The feedback dialog, your reports, the keyboard shortcuts content and Today's page behind: the feedback, base and goals-starter packages.
- Levi motion (idle loops, fed and waking flashes): `docs/design/goals-starter/MOTION-SPEC.md`.
