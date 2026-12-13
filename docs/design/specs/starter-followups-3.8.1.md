# Starter follow-ups 3.8.1 — handoff spec

- Canvas: https://claude.ai/artifact/4NmhwLcuHAJJUmKH21sd3U (pages: Header, Toast, Check-in button, Empty drawer; option D on Header, option A elsewhere)
- Design system: Rising Dough — Sourdough (docs/design/system/)
- Package: docs/design/starter-followups/ (kind: extension, base: rising-dough-frontend, with goals-starter for the starter parts)
- Issues: #682 (header, also the phone overlap), #683 (toast), #699 (empty drawer), #705 (check-in button, T-MT93) · Change request: docs/design/requests/2026-12-13-one-header-menu.md
- Agreed with the operator: 2026-12-13 (3.8.1 prework)

The canvas draws each fix next to what ships today ("now" boards) and the options the operator did not pick. Only the agreed option below is built; the others stay on the canvas as a record.

## Screens and states

| Page (package path) | Artboards (light, dark) | Viewports | Notes |
|---|---|---|---|
| `pages/header/header.html` | `Header--D-1024-{light,dark}` | 1024 (1440 derived) | One row: brand, nav, Levi badge, `[ new entry ]`, ⋮ |
| `pages/header/header--menu.html` | `Header--D-1024-open-{light,dark}` | 1024 | ⋮ menu open |
| `pages/header/header--phone.html` | `Header--D-390-{light,dark}` | 390 (375 derived) | One row: brand, badge, ⋮; brand never covered |
| `pages/header/header--sheet.html` | `Header--D-390-sheet-{light,dark}` | 390 | ⋮ opens the menu as a bottom sheet |
| `pages/toast/milestone.html` | `Toast--A-390-{light,dark}`, `Toast--A-1440-{light,dark}` | 390, 1440 | Milestone toast with the Levi icon cell |
| `pages/today/levi-card--phone.html` | `Checkin--A-390-{light,dark}` | 390 (375 derived) | Check-in row under jar and text |
| `pages/starter/drawer--dormant-empty.html` | `Drawer--A-390-{light,dark}` | 390, 1440 derived | Dormant, no feeds |

## Components

- **Header menu (⋮)**, replaces the `?` button, the `settings` link and the `sign out` button in `.rd-topbar__actions`. Button: `rd-btn rd-btn--icon rd-topbar__help` with the sprite's `icon-more`, `aria-label="Menu"`, `aria-haspopup="menu"`. Desktop: the existing `.rd-help__menu` popover (same position rules, incl. `.rd-help__menu--start` 768–1023). Phone: the existing help sheet (`.rd-help-sheet`), caption `MENU`. Rows, in order: the help rows (`keyboard shortcuts ?`, `send feedback f`, `your reports`; the 3.9.0 guide adds its rows above these), `hr.rd-menu__sep`, `settings g s` (link), `sign out` (POST form button, same CSRF form as today). No new component, icon or token.
- **Toast icon cell**: optional `.rd-toast__icon` (44 px circle, `color-ground` fill) before the text; the milestone toast puts the Levi badge art (`rd-starter--badge`, current state) in it; `.rd-toast--icon` trims the start padding to `space-1-5`. Other toasts unchanged.
- **Toast action**: `.rd-toast__action` is `size-control` (44 px) tall at every width (was `size-control-sm`).
- **Levi card, below md**: `.rd-levi` becomes a two-column grid (art | text); the art spans the head and the line; `.rd-levi__check` spans both columns under them. Check-in buttons never wrap (`white-space: nowrap`, height `size-control`). The `nothing on <day>?` link wraps under the button when it does not fit. From md up nothing changes.
- **Drawer feeds, empty**: when `page.feeds` is empty, `RECENT FEEDS` stays and the list is replaced by `p.rd-feeds__empty` (muted, top hairline `color-rule`) with the text and an `rd-link`.

The canvas CSS for all of the above is `project/kit/css/proposal.css` on the canvas (classes without the `pv-` prefix are the change).

## Behaviour (wiring)

- ⋮ (desktop): toggles the menu like the `?` button does today (`help-menu.js`: `aria-expanded`, Escape closes, focus returns to ⋮, click outside closes). Phone: opens the sheet (`data-js="help-sheet"` behaviour). The `?` key still opens the keyboard-shortcuts sheet and `f` still opens feedback (`shortcuts.js`); the `g s` shortcut still goes to settings.
- `settings` row: link to `/settings`, `aria-current="page"` styling when on settings is dropped (the row lives in a menu).
- `sign out` row: the existing POST `/auth/logout` form with `_csrf_token`, rendered as a menu item button.
- Milestone toast `milestones` action: opens the starter drawer as today; when that drawer (or any dialog opened from a toast) closes, focus moves to the header Levi badge (`.rd-badge-btn`), falling back to `#main` when there is no badge.
- Drawer empty line `log something →`: the same target as the dormant card's `[ log something ]` (new-entry dialog).

## Copy

- Header sheet caption: `MENU`. Menu rows unchanged from today's help rows plus `settings`, `sign out`.
- Drawer empty line: `Nothing fed lately.` + link `log something →`.
- Check-in button label unchanged: `[ nothing to log today ]`.

## Motion

None new. Menu and sheet reuse their current open and close; the toast keeps `rd-pop-in`.

## Tokens

None new.

## Data the app must provide

None new (`page.feeds` empty already reaches the drawer; the badge state is already in the header).

## Open questions

None. Undrawn states follow the charter rule (reuse an existing pattern, list under `## Design deviations`).
