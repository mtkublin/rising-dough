# Ledger › Upcoming and Plan › Rules — handoff spec

- Canvas: https://claude.ai/artifact/JAjAyWFFX1mg8ZEwpjMWNA ("Rising Dough · Ledger upcoming + Plan rules"; page 1 dark, page 2 light; every comment thread resolved)
- Design system: Rising Dough — Sourdough (docs/design/system/)
- Package: docs/design/rising-dough-frontend/ (kind: in-place change to the base package; no extension package)
- Issue: #479 · feature #474 (decisions D0–D10) · change request docs/design/requests/2026-12-08-upcoming-paid-by.md · Requirements: docs/requirements.md F3.2 / F3.6, F4.6e (7), SH13, L11, L18 (changed by T-LU01)
- Agreed with the operator: 2026-12-08

The canvas wins where this spec and the canvas disagree; the builder records a deviation ([ADR-0155](../../adr/0155-designer-skill-handoff-builder-and-package-template.md) §2). The builder (T-LU04, #480) changes the base package in place: it adds the pages below, edits the overlays named under "Components", removes the retired pages and keeps the sha256 manifest current.

## Screens and states

Artboard files are in the canvas project: `<Name>.dc.html` is dark, `<Name>.light.dc.html` is light. The two themes of one artboard are the same package page (one markup, colours from tokens). Page names follow the package pattern `<area>/<page>--<state>.html`; overlays and fragments live under `overlays/`.

| Page (package path) | Artboards (dark, light) | Viewports | Notes |
|---|---|---|---|
| `ledger/upcoming` | `Main`, `Main.light` | 1440, 1024 | This period: "oct · 07 oct – 06 nov", overdue group pinned on top, today's day group marked, promoted rows muted, row-state examples (to come, due today, overdue, promoted, ƒ and ↻ tags, ⇄ transfer). Hero +13,846.73 PLN net. |
| `ledger/upcoming--next` | `UpcomingNext`, `UpcomingNext.light` | 1440, 1024 | Next period "nov · 07 nov – 06 dec", Taxes formula row open (derivation card, see Copy), one skipped row with `undo`, "↺ this period" shown. |
| `ledger/upcoming--all` | `UpcomingAll`, `UpcomingAll.light` | 1440, 1024 | Range cleared: "all · until 31 oct 2027", type filter on `planned`, arrows disabled, pagination shows "3 planned items · recurring hidden by the type filter" and no next-period button. |
| `ledger/upcoming--empty` | `UpcomingEmpty`, `UpcomingEmpty.light` (piece "ledger › upcoming · nothing in the period") | 1440, 1024 | Tabs `upcoming 0`, loaf, "Nothing planned or repeating in oct.", `[ new entry ]` and `show all →`. |
| `ledger/upcoming--no-match` | `UpcomingPieces`, `UpcomingPieces.light` (piece "search with no match in the range") | 1440, 1024 | The Upcoming page with a search that matches nothing: "No matches for “car insurance” in oct · 07 oct – 06 nov.", `search all →`, "next: fri 15 jan 2027". The builder draws it as a full page around the piece. |
| `ledger/upcoming--phone` | `UpcomingPhone`, `UpcomingPhone.light` | 375 | Hero (`rd-hero__figure--wide`), fill tabs, period stepper, search + `filters` button, rows with state in the sub line (no status column), bottom tab bar, `nov →` pagination. |
| `ledger/upcoming--linked` | `UpcomingLinked`, `UpcomingLinked.light` | 1440, 1024 | Rent paid by a linked transaction ("✓ linked · view", sub line "paid by BLIK · landlord, fri 16 oct · planned −1,900.00") with its ⋮ menu open; skipped future row (thu 05 nov) with its ⋮ menu open. Hero +13,920.02. Menus are `up-menu-anchor` popovers. |
| `ledger/upcoming--phone-link` | `UpcomingPhoneLink`, `UpcomingPhoneLink.light` | 375 | Phone paid-by flow: action sheet of an overdue recurring row (promote first), the full-width paid-by dialog (compact candidates), action sheet of a row promoted by link. The builder splits it into the overlay pages below and keeps this page as the index of the three states. |
| `plan/rules` | `PlanRules`, `PlanRules.light` | 1440, 1024 | Hero "recurring · per month" −13,755.41 PLN out, grouped MONTHLY / QUARTERLY / YEARLY, columns day · description · category · amount · next · overrides, Salary expanded to its override history in the canvas, ended-rules disclosure. |
| `plan/rules--expanded` | `PlanRules`, `PlanRules.light` (the two open rows) | 1440, 1024 | A page with the Taxes formula rule open (RULE / FORMULA card, OVERRIDES · 1 with `+ override` and ✕, link `see it in upcoming · nov →`). The Salary override-history row is also open on `plan/rules`. |
| `plan/rules--empty` | `UpcomingEmpty`, `UpcomingEmpty.light` (piece "plan › rules · no rules") | 1440, 1024 | Tabs `rules 0`, loaf, "No recurring rules.", `[ new entry ]`. |
| `plan/rules--phone` | none | 375 | Not drawn. The builder derives it from `ledger/upcoming--phone` (rows with state in the sub line, ⋮ opens the action sheet) and records one deviation "no phone board for Rules". |
| pieces: range picker | `UpcomingPieces`, `UpcomingPieces.light` (piece "range label ▾") | 1440 | `overlays/period-picker--range`: year stepper, 12 month cells, note "oct = 07 oct → 06 nov (salary day)", custom `from` / `to` fields, `clear · show all`, `apply range`. Extends the existing `overlays/period-picker`. |
| pieces: type filter | `UpcomingPieces` (piece "type filter") | 1440 | `overlays/upcoming-type-filter`: listbox all types · planned · recurring · overridden only. Phone `filters` opens the base ledger filter sheet with these five fields (not separately drawn). |
| pieces: override dialog | `UpcomingPieces` (piece "override this month") | 1440 | `overlays/override--occurrence` (exists, changed in place): month stepper, "formula gives 3,080.65 for nov", `[ save ]`. |
| pieces: row menus | `UpcomingPieces`, `UpcomingPaidBy` (menus) | 1440 | Pages `overlays/row-menu--upcoming-recurring`, `-planned`, `-promoted`, `-skipped`, `-linked-recurring`, `-linked-planned` and `overlays/row-menu--rule` (Rules). Replaces `row-menu--upcoming`, `row-menu--planned` and `row-menu--recurring`. |
| pieces: toasts | `UpcomingPieces`, `UpcomingPaidBy` (toasts) | 1440 | `overlays/toasts--upcoming`: saved planned, saved repeats, promoted (undo), skipped (undo), linked (undo), unlinked (undo). Bottom-left, 8 s. |
| pieces: new entry opening tab | `UpcomingPieces` (piece "new entry · opening tab") | 1440 | The existing `new-entry--happened`, `--planned`, `--repeats-*` pages; the opening tab depends on origin (see Behaviour). No new page. |
| paid-by dialog: candidates | `UpcomingPaidBy`, `UpcomingPaidBy.light` (piece "closest amount first, one picked") | 1440 | `overlays/paid-by`: band with amount and "due sun 18 oct · Checking · repeats monthly · ▲ overdue 13 days", search, `up-ctx` line, five candidates, one picked. |
| paid-by dialog: search | `UpcomingPaidBy` (piece "search narrows the window") | 1440 | `overlays/paid-by--search`: "1 of 5 in the window match “rent” …". |
| paid-by dialog: empty | `UpcomingPaidBy` (piece "nothing to link") | 1440 | `overlays/paid-by--empty`: "No transaction within 15 days." and `promote instead`. |
| paid-by dialog: error | `UpcomingPaidBy` (piece "save failed, list refreshed") | 1440 | `overlays/paid-by--error`: `rd-alert` "… was linked to another item a moment ago. Pick another payment." and the refreshed list. |
| paid-by dialog: phone | `UpcomingPhoneLink` (piece "paid by existing · full-width") | 375 | `overlays/paid-by--phone`: `up-cands--compact`. |
| phone action sheets | `UpcomingPhone` (⋮), `UpcomingPhoneLink` | 375 | `overlays/row-menu--upcoming-phone` (promote, paid by existing…, override this month, skip this month, edit rule, open in rules →, cancel) and `overlays/row-menu--upcoming-phone-linked` (view transaction →, edit rule, unlink, cancel). Planned rows on phone: promote, edit, paid by existing…, delete, cancel. |
| category and account dialog links (D9) | `CategoryLinks`, `CategoryLinks.light` | 1440 | Changed in place: `overlays/edit-category` ("locked by 41 entries · 2 planned · 3 rules"), `overlays/delete-account--blocked-planned` (rules only, Investments D) keeps its name and gets the link `view recurring rules` to `plan/rules`; one new state `overlays/delete-account--blocked-planned-rules` (Checking EUR, blocked by planned items and rules, links `view planned items` and `view recurring rules`); `overlays/delete-account--blocked` (has transactions) is unchanged. |

Viewports: every `ledger/upcoming*` and `plan/rules*` page is drawn at 1440 and must hold at 1024 and 375 by the base layout rules (`rd-table-scroll`, phone rows). 375 has its own boards only for `UpcomingPhone` and `UpcomingPhoneLink`.

## Retired pages

The package no longer has a planned or recurring ledger view (D5: `/ledger?view=planned|recurring` answer 422, no redirect). The builder removes, and removes every link to:

- `pages/ledger/planned.html`, `pages/ledger/planned--empty.html` (replaced by `ledger/upcoming`, `ledger/upcoming--empty`)
- `pages/ledger/recurring.html`, `pages/ledger/recurring--empty.html` (replaced by `plan/rules`, `plan/rules--empty`)
- `pages/overlays/row-menu--planned.html`, `pages/overlays/row-menu--recurring.html`, `pages/overlays/row-menu--upcoming.html` once nothing links them (replaced by the row menus above)

Tab bars: the Ledger tab bar becomes `actual · upcoming` and the Plan tab bar becomes `budget · year · rules · forecast · analytics` (this order). In the package the tab bar is repeated inside each page (there is no `_tabs` file; the fragment names `ledger/_tabs` and `plan/_tabs` are the app-template names), so the builder edits it in every `ledger/*` and `plan/*` page, the page list in `index.html` and the Structure section of the package README. Keyboard `[` `]` cycling and `shortcuts.html` follow the new tab sets.

## Components

All canvas pieces use base `rd-*` components that already exist in the package (`rd-hero`, `rd-panel`, `rd-tabs`, `rd-ledger`, `rd-row--day`, `rd-chip`, `rd-tag`, `rd-amount`, `rd-menu` incl. grabber / head / cancel, `rd-dialog` incl. `--confirm`, `--sm`, `rd-toast`, `rd-period-pick`, `rd-stepper`, `rd-empty`, `rd-disclosure`, `rd-alert`, `rd-link`, `rd-locked`, `rd-pagination`, `rd-table-scroll`, `rd-tabbar`). The canvas stylesheet `theme/upcoming.css` adds the classes below. None of them exist in the design system (`docs/design/system/`) or in the package's `static/css`; each is a **design-system change** (a new component or variant in `docs/design/system/` and `static/css/components/upcoming.css`), not an invented token. They use only existing tokens.

| Class | What it is | Tokens used |
|---|---|---|
| `up-head` | Header row of the panel: tabs left, period controls and export right, wraps | `space-4` |
| `up-period`, `up-period__label` | Period stepper group: ← label ▾ → plus "↺ this period" and `export ▾`; the label carries a muted range | `space-1`, `space-2`, `font-size-data` |
| `up-filters` | Filter row: four selects and a wider search field, 5-column grid, `align-items:end` | `space-1`, `space-3`, `space-4` |
| `up-status` (and `up-src`) | Status cell text of a row: "in 5 days", "● due today", "▲ overdue 13 days", "✓ promoted · view", "– skipped · undo"; links underlined | `font-size-data`, `line-height-data`, `font-weight-regular`, `underline-offset` |
| `up-title-tags` | Inline group of `rd-tag` (ƒ formula, ↻ override) after a row title | `space-1`, `space-2` |
| `up-row--done` | Promoted or linked row: title, amount and currency muted | `color-ink-muted` |
| `up-row--skipped` | Skipped row: title and amount muted and struck through | `color-ink-muted` |
| `up-day--today` | The today day group: strong top border and day label in the "now" colour (the one current thing) | `border-width-strong`, `color-now`, `font-weight-medium` |
| `up-day--pinned` | The pinned OVERDUE group (no top margin) | none |
| `up-detail-row`, `up-detail` | Expanded row: a full-width detail area with a two-column grid of cards, max width 880px | `space-2`, `space-3`, `space-4` |
| `up-card`, `up-card__head`, `up-card__line`, `up-card__kv`, `up-card__rule` | Formula and rule cards in the expanded row: head with caption and action, operator line (± percent of category chips), key/value grid with tabular numbers, rule above the result | `color-raised`, `radius-menu`, `color-rule`, `border-width`, `space-1..5`, `font-size-body`, `line-height-body`, `size-control-sm` |
| `up-menu-anchor` | Wrapper that positions a row menu under its ⋮ button, right-aligned, min width 220px | `space-1` |
| `up-cands`, `up-cand`, `up-cand__date`, `up-cand__desc`, `up-cand__amt` | Paid-by candidate list: radio rows (date, description plus sub line, amount plus difference), hover and checked states, scrolls at 360px | `space-1..3`, `size-control`, `border-width`, `color-rule`, `radius-menu`, `color-raised`, `color-ink`, `color-ink-muted`, `font-size-data` |
| `up-cands--compact` | Phone variant of the candidate list: date joins the sub line, 3-column grid, text truncates | `space-2` |
| `up-ctx` | Muted context line above the candidate list ("Checking · expense · 03 oct – 02 nov (± 15 days) …") | `font-size-data`, `line-height-data`, `color-ink-muted` |

Raw values in `upcoming.css` that have no token: `220px` (row-menu min width), `360px` (candidate list max height), `880px` (detail grid max width), `92px` (candidate date column). They are listed here as design-system changes: either new layout tokens or documented component-local dimensions; the builder keeps them as the canvas has them and does not invent token names without the design-system owner.

Canvas scaffolding, not shipped: `up-anno` (dashed piece annotation, uses `color-annotation`), `up-board` and `up-piece` (layout of the pieces boards), and `up-bar` (unused in the boards). `rd-menu--static` and `rd-dialog--static` are canvas-only "drawn open" modifiers; the package draws open states as their own pages with the real components.

Changed existing components: `overlays/period-picker` (custom from / to, `clear · show all`, `apply range`); `overlays/override--occurrence` (month stepper, formula hint); `overlays/edit-category` and the delete-account blocked states (links, D9); the New entry pages (opening tab by origin, toast action).

## Behaviour (wiring)

The builder wires exactly this. "Page" means a package page or overlay from the table above. Routes are the feature issue's and the merged backend's (PR #506).

### Ledger › Upcoming (`ledger/upcoming*`)

| Control | Target |
|---|---|
| Tab `actual` | `ledger/actual` |
| Tab `upcoming` | `ledger/upcoming` (current period) |
| `←` previous period | Same page one period back (a range of several periods steps by that many; a custom range steps by its own length). In the package: `ledger/upcoming` → previous is not drawn, button inert; on `upcoming--next` it links to `ledger/upcoming`. |
| `→` next period | `ledger/upcoming` → `ledger/upcoming--next`. On `upcoming--all` both arrows are disabled. |
| Period label `oct 07 oct – 06 nov ▾` | opens `overlays/period-picker--range` (`aria-haspopup="dialog"`) |
| `↺ this period` (shown only off the current period) | `ledger/upcoming` |
| `export ▾` | opens the export menu fragment `ledger/export-menu`: export as csv, export as parquet; each is `GET /upcoming/export?format=csv|parquet` plus the current range and filter query (columns include type and state). In the package both items are inert downloads. |
| Filters: type, category, account, direction | Select changes reload the list through the query string (`filters.js`); type options: all types · planned · recurring · recurring, overridden only. |
| Search | Query string `q`, filters description as typed; no match shows `ledger/upcoming--no-match`. |
| Phone `filters` | opens the base ledger filter sheet (same five fields) |
| Hero | Display only: net for the range and filters; note lists in · out · still to come · counts. |
| Day group heads | Display only. `OVERDUE · n` is pinned first while the range includes today; the today group is marked. |
| `promote` (row button) | planned row: opens `overlays/promote--planned`; recurring row: `overlays/promote--recurring`. Both then show the "promoted · undo" toast and the row becomes `up-row--done`. |
| `✓ promoted · view` and `✓ linked · view` | the transaction in `ledger/actual` (the row's transaction, as in the base `view` links) |
| `– skipped · undo` | undo skip: row returns to its pre-skip state (toast "… skipped · undo" for the reverse action) |
| Formula expand `▸` / `▾` (rows with ƒ) | toggles the `up-detail-row` under the row (`expand.js`, `aria-expanded`); the open state is `ledger/upcoming--next` |
| Formula card link `1 override on this rule · open in rules →` | `plan/rules--expanded` (the rule's override history) |
| Row ⋮ menu, recurring not promoted | `override this month` → `overlays/override--occurrence` (set to the row's month); `skip this month` → skip, toast with undo; `paid by existing…` → `overlays/paid-by`; `edit rule` → `overlays/edit-recurring--*` (a change applies from now on); `open in rules →` → `plan/rules` filtered to the rule |
| Row ⋮ menu, planned not promoted | `edit` → `overlays/edit-planned`; `paid by existing…` → `overlays/paid-by`; `delete` (danger) → deletes the planned item with an undo toast |
| Row ⋮ menu, promoted | `view transaction →` → `ledger/actual`; `edit rule` → `overlays/edit-recurring--*` (planned rows have no `edit rule`) |
| Row ⋮ menu, promoted by link | `view transaction →`; `edit rule` (recurring only); `unlink` → row returns to pending, toast "Rent · unlinked · pending again" with undo |
| Row ⋮ menu, skipped | `undo skip`; `edit rule`; `open in rules →` → `plan/rules` filtered to the rule |
| Phone row ⋮ | opens the action sheet `overlays/row-menu--upcoming-phone` (promote first) or `-phone-linked`; `cancel` closes |
| Pagination button `nov · 07 nov – 06 dec →` | `ledger/upcoming--next`; absent on `upcoming--all` |
| Empty state `[ new entry ]` | `overlays/new-entry--planned` (opens on the planned tab: origin Upcoming) |
| Empty state `show all →` | `ledger/upcoming--all` |
| No-match `search all →` | `ledger/upcoming--all` with the same search; `next: fri 15 jan 2027` is text, the date of the next match |
| Topbar `[ new entry ]` and phone `+` | `overlays/new-entry--planned` from Upcoming; `overlays/new-entry--repeats-fixed` from Rules; `overlays/new-entry--happened` elsewhere |

### Range picker (`overlays/period-picker--range`)

| Control | Target |
|---|---|
| `←` / `→` year | previous / next year of month cells |
| Month cell (e.g. `Oct`) | closes and shows that pay period (`ledger/upcoming` for the current one) |
| `from` / `to` fields + `apply range` | custom range on `ledger/upcoming`; arrows then step by the range's length |
| `clear · show all` | `ledger/upcoming--all` (today to the 12-month forecast horizon) |
| Close, `Esc`, scrim | closes, focus returns to the period label |

### Paid-by dialog (`overlays/paid-by*`)

| Control | Target |
|---|---|
| Search `find the payment` | narrows candidates in the ±15-day window → `overlays/paid-by--search`; no match keeps the list empty text |
| Candidate radio | picks one transaction (closest amount first: same account, same direction, not linked, within ±15 days) |
| `[ link ]` | links the occurrence to the picked transaction (no transaction is created, the transaction's amount wins); closes; toast "Rent · linked to tue 20 oct · −1,900.00 PLN" with undo; row shows `✓ linked · view`. Disabled until one is picked. |
| `cancel`, `✕`, `Esc` | closes without change |
| `promote instead` (empty state) | `overlays/promote--recurring` / `overlays/promote--planned` |
| Save fails (item already linked elsewhere) | `overlays/paid-by--error`: `rd-alert role="alert"`, list refreshed, dialog stays open |

### Plan › Rules (`plan/rules*`)

| Control | Target |
|---|---|
| Tabs `budget`, `year`, `rules`, `forecast`, `analytics` | `plan/budget`, `plan/year`, `plan/rules`, `plan/forecast`, `plan/analytics` |
| `+ new rule` | `overlays/new-entry--repeats-fixed` (opens on the repeats tab: origin Rules) |
| Filters: cadence, category, account, direction, search | query string, as the Upcoming filters |
| Expand `▸` / `▾` | toggles the detail row: `plan/rules` (Salary open) and `plan/rules--expanded` (Taxes open) |
| Detail `+ override` | `overlays/override--occurrence` for that rule |
| Detail `✕` on an override row | `overlays/override--remove` (remove override) |
| Taxes detail `see it in upcoming · nov →` | `ledger/upcoming--next` |
| Row ⋮ menu `edit` | `overlays/edit-recurring--*` |
| Row ⋮ menu `view in upcoming →` | `ledger/upcoming` at the rule's period, filtered to the rule |
| Row ⋮ menu `delete` (danger) | delete confirmation of the rule; this is the only place a rule can be deleted (D2) |
| `ended rules · 3` disclosure | opens the closed section at the bottom (`rd-disclosure`) |
| Footer `see this period in upcoming →` | `ledger/upcoming` |
| Empty state `[ new entry ]` | `overlays/new-entry--repeats-fixed` |

### Links from elsewhere (D9, #474 Structure)

| Control | Target |
|---|---|
| Category dialog `2 planned` | `ledger/upcoming--all` filtered to the category |
| Category dialog `3 rules` | `plan/rules` filtered to the category |
| Account-delete `view planned items` | `ledger/upcoming--all` filtered to the account |
| Account-delete `view recurring rules` | `plan/rules` filtered to the account |
| Today's Upcoming footer | `ledger/upcoming` (D8) |

## Copy

Strings that are part of the design come from the canvas; they are listed here where the wiring or a check depends on them.

- Hero labels: "upcoming · oct · 07 oct – 06 nov", "upcoming · all · until oct 2027 · planned only", "recurring · per month".
- Hero notes: "in +20,649.66 · out −6,802.93 · still to come −1,504.09 · 12 items · 6 promoted · 2 overdue" (Main); "in +19,943.18 · out −7,396.29 · 9 items · 1 skipped · nothing promoted yet" (next); "in +23,253.18 · net +9,497.77 · 27 rules · quarterly and yearly rules spread per month" (Rules).
- Row states: "in 5 days", "● due today", "▲ overdue 13 days", "✓ promoted · view", "✓ linked · view", "– skipped · undo". Tags: "ƒ formula", "↻ override", "⇄" (transfer amount prefix). Nothing relies on colour alone.
- Formula derivation (example, expanded Taxes row for nov):
  `+ 19 % of Salary, Side Income` with `Salary · sat 07 nov 16,213.97` and `Side Income · no occurrences 0.00`; `− 19 % of Bank fees` with `Bank fees · no occurrences 0.00`; result line "19 % × 16,213.97 − 19 % × 0.00 = 3,080.65 PLN" (Taxes 3,080.65 for nov); then "no override for nov · 1 override on this rule · open in rules →". The figure 1,836.93 of the old Recurring board is not used (brief open decision 5).
- Override dialog: "override occurrence · Taxes", "formula gives 3,080.65 for nov".
- Pagination: "12 items · period ends fri 06 nov", "nov · 07 nov – 06 dec →".
- Empty: "Nothing planned or repeating in oct.", "No recurring rules.", "No transaction within 15 days." (sub: "Nothing on Checking, expense, between 03 oct and 02 nov that isn’t already linked. Record the payment with promote, or check the account.").
- Toasts: "planned · Tax refund saved for sat 31 oct", "repeats · Gym saved · first on mon 07 dec", "Rent · −1,900.00 PLN promoted", "Subscriptions · sat 05 dec skipped", "Rent · linked to tue 20 oct · −1,900.00 PLN", "Rent · unlinked · pending again".
- Category and account links: "locked by 41 entries · 2 planned · 3 rules"; "Can’t delete Checking EUR — It has no transactions, but 1 planned item and 2 recurring rules still use it. Move or delete them first."; "Can’t delete Investments D — … 2 recurring rules still use it. …".

Rule for example figures: **figures on package pages must be arithmetically consistent.** Day nets equal the sum of that day's rows excluding transfers (e.g. THU 12 NOV net −3,080.65 = Taxes only, Transit ⇄ 12,415.80 excluded); hero in, out and net equal the sums of the shown rows (Main: in 20,649.66 − out 6,802.93 = net 13,846.73; Linked: 20,649.66 − 6,729.64 = 13,920.02, with the 1,850.00 link replacing the 1,900.00 rent and the skipped 23.29 left out). The builder re-adds every page it draws and a mismatch is a bug in the package, not a deviation. Taxes is 3,080.65 for nov everywhere it appears (Upcoming, Rules next date, override dialog).

## Motion

None. The canvas shows no motion; row expand, menus, dialogs and toasts use the base package's existing behaviour and its reduced-motion handling (`expand.js`, `dialog.js`, `row-menu.js`, `toast.js`). Toasts stay 8 s as in the base.

## Tokens

No new tokens. Every `var(--…)` in `theme/upcoming.css` exists in `static/css/tokens.css` (checked: `color-now`, `color-annotation`, `color-raised`, `color-rule`, `color-ink`, `color-ink-muted`, `border-width`, `border-width-strong`, `radius-menu`, `radius-pill`, `size-control`, `size-control-sm`, `space-1..8`, `font-size-body|data|caption`, `line-height-body|data`, `letter-spacing-caption`, `font-weight-regular|medium`, `underline-offset`). The four raw dimensions (220px, 360px, 880px, 92px) are listed as design-system changes under Components. Base token changes are not allowed here.

## Data the app must provide

Compared with the merged backend (PR #506: `services/upcoming_ledger.py`, `occurrences.py`, `occurrence_link.py`, `upcoming_range.py`, `recurring_formula_breakdown.py`, `GET /upcoming/export`). The screens show these values that the backend contract does not return as such; they are view-model work for the UI tasks, not new data:

- A row "linked" flag and the linked transaction's description and date (for "✓ linked", "paid by BLIK · landlord, fri 16 oct · planned −1,900.00" and showing `unlink` only on rows promoted by link). `Occurrence` carries `txn_id` and `state="promoted"`; `occurrence_link` knows whether a transaction was created by promote, but does not expose it to the view.
- Candidate difference text ("same amount", "50.00 less") and the "1 of 5 in the window match" total: `occurrence_link.candidates` returns transactions only; the router derives the difference through `domain.money` and needs the unfiltered window count for the search line.
- Per rule: override count, the formula's next-period value and "next" date for the Rules columns; the existing recurring list already holds them.

Everything else on the screens (rows, day nets, hero in / out / still to come / counts, overdue pinning, next match date, formula breakdown, export) is returned by the merged services.

## Open questions

None. All decided with the operator on 2026-12-08: decisions D0–D10 and the five brief open decisions in the comments of #474 (one release, delete rules only in Rules, no date moves, calendar months without an anchor, formula arithmetic for the example figures), and the T-LU02 boards (paid-by picker, unlink, future skip, category links) agreed on 2026-12-08 (operator comment on #474; change request docs/design/requests/2026-12-08-upcoming-paid-by.md).
