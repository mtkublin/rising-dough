# What's new 3.10.0 — handoff spec

- Canvas: https://claude.ai/artifact/LxiU3hkd6EnF4rqv248PTM (page `A+C · Final (on real Today)`; pages A, B, C are the options record: A and C live on as A+C, B dropped)
- Design system: Rising Dough — Sourdough (docs/design/system/)
- Package: docs/design/whats-new/ (kind: extension, base: rising-dough-frontend, with starter-followups for the 3.8.1 ⋮ header)
- Issues: Feature #385, T-WN03 #709 (this design), T-WN04 #710 (package) · Requirements: docs/requirements.md §18 (W1.1–W1.10) · ADR: docs/adr/NNNN-whats-new-release-notes.md
- Agreed with the operator: 2026-12-13

The operator chose A+C: a banner under the header first, the release-notes dialog only when asked for, `✕` on the banner counts as seen, a `what's new` row in the ⋮ menu, no opt-out. Option B (a Levi-styled pager) was dropped because Levi on release notes suggests every feature is about Levi.

**Every final board is drawn on the real Today page** (captured from the running app on demo data, with the agreed 3.8.1 ⋮ header), not a stand-in. The package pages reproduce that page as the artboards show it, so the later parity tests compare the shipped Today with the package one to one. Only the banner, the dialog, the ⋮ row and the phone sheet row are new.

## Screens and states

| Page (package path) | Artboards (light, dark) | Viewports | Notes |
|---|---|---|---|
| `pages/today/banner.html` | `WhatsNew--AC-1440-{light,dark}` | 1440 (1024 derived) | Banner in `#flash-region`: 4 changes, 2 with a tour |
| `pages/today/dialog.html` | `WhatsNew--AC-1440-open-{light,dark}` | 1440 | Dialog opened from the banner; 3 pending releases tagged NEW |
| `pages/today/menu.html` | `WhatsNew--AC-1440-menu-{light,dark}` | 1440 | ⋮ open, `what's new` row first with the running version; no banner (seen) |
| `pages/today/dialog--from-menu.html` | `WhatsNew--AC-1440-menu-open-{light,dark}` | 1440 | Dialog from ⋮ with nothing pending: no NEW tags |
| `pages/today/dialog--long.html` | `WhatsNew--AC-1440-long-{light,dark}` | 1440 | 6 pending releases, 8 changes: list scrolls inside the dialog |
| `pages/today/banner--phone.html` | `WhatsNew--AC-390-{light,dark}` | 390 (375 derived) | Banner, short copy and `see` |
| `pages/today/sheet--phone.html` | `WhatsNew--AC-390-open-{light,dark}` | 390 | The dialog as a bottom sheet, above the tab bar |
| `pages/today/menu--phone.html` | `WhatsNew--AC-390-menu-{light,dark}` | 390 | ⋮ menu sheet with the `what's new` row first |
| `pages/today/sheet--single.html` | `WhatsNew--AC-390-single-{light,dark}` | 390 | One release seen by a member: the entry whose tour is admin-only has no `show me` |

## Components

- **What's-new banner**: the app's existing flash, `div.rd-flash.wn-banner[role=status]` inside `#flash-region`: `<span>● {text}</span>`, `a.rd-flash__action` (`see what's new`; `see` below md), `rd-btn rd-btn--icon rd-flash__close` with the sprite's `icon-close`, `aria-label="Dismiss"`. Same look as the success flash; no new token.
- **Release-notes dialog**: the shared dialog shell, `rd-dialog rd-dialog--md` with the slim band (`rd-dialog__band--slim`, title `what's new`, `rd-dialog__close`), body, `rd-dialog__actions` with `[ got it ]` (`rd-btn--lg rd-btn--primary`). Below md it is the bottom-sheet form of the same dialog, like every app dialog.
- **Notes list** (new, `wn-`): `.wn-list` of `section.wn-release` (heading `h3.wn-release__head.rd-caption`: version, then `span.wn-latest` `· NEW` in `color-now` for a pending release) with `ul.wn-notes` of `li.wn-note`: `p.wn-note__title` (heading size, medium), `p.wn-note__body.rd-body` (muted), optional `a.rd-btn.wn-note__tour` `show me →`. From md the button sits right of title and body (two-column grid); below md it stacks under the body, left-aligned. Rows are divided by a `color-rule` hairline. `.wn-list--scroll` caps the list at 32rem with its own scroll from md; below md the sheet scrolls.
- **⋮ row**: `a.rd-menu__item.wn-menu-row` first in `.rd-help__menu` and in the phone `.rd-menu--sheet`, label `what's new`, right side `span.rd-caption.wn-menu-row__ver` with the running version (muted). The 3.9.0 guide rows, when present, sit after it; the rest of the 3.8.1 menu is unchanged.

The canvas CSS is `project/kit/css/proposal.css` on the canvas (`wn-` classes are the change; `pv-` classes are canvas scaffolding). The ⋮ header CSS is the 3.8.1 package's (`starter-followups.css`, header section).

## Behaviour (wiring)

- Banner shown on a full-page load while versions are pending (W1.1); never added or removed by an HTMX swap.
- `see what's new` / `see`: opens the dialog in `#modal-root` (`GET /whats-new`) and marks the pending versions seen; the banner stays on this page until it is reloaded or dismissed, then it is gone.
- Banner `✕`: removes the banner and marks the pending versions seen (`POST /whats-new/seen`); no dialog.
- Dialog `[ got it ]`, band `✕`, Esc, scrim click: close the dialog; focus returns to the control that opened it.
- `show me →`: marks seen, closes the dialog and opens that page's tour (`/guide/tour?page=<route>`, guide 3.9.0). Not rendered when the user cannot open the tour (W1.6).
- ⋮ `what's new` row (desktop menu and phone sheet): closes the menu and opens the same dialog; hidden when the app version is not a release version (W1.9).
- Package: the banner action, the ⋮ row and the menu-sheet row link to the dialog pages; `✕`/`got it` link to `menu.html` (seen state); `show me` is `data-handoff-inert` (the tour is delivered by the guide package).

## Copy

- Banner (from md): `● {N} changes since you last looked, {M} with a tour.`; without tours: `● {N} changes since you last looked.`; N = 1: `● 1 change since you last looked.` Below md always the short form. Action `see what's new` (below md `see`).
- Dialog title `what's new`; release heading `X.Y.Z`, pending `X.Y.Z · NEW`; tour button `show me →`; action `[ got it ]`.
- ⋮ row `what's new`, version caption `X.Y.Z`.
- Entry titles and bodies come from `release_notes.toml`; the canvas texts are samples.

## Motion

None new. The banner appears with the page (no entrance motion); the dialog and sheet reuse the shared dialog open and close; reduced motion shows them instantly.

## Tokens

None new.

## Data the app must provide

- Running version (`settings.app_version`, release versions only), the user's `seen_version` (`whats_new_state`), the parsed notes (ADR §1–§3).
- Banner counts: pending entries N and those with a tour this user can open M.
- Per entry, whether `show me` is offered (the guide catalogue's role and starter conditions) and its tour URL.

## Open questions

None.
