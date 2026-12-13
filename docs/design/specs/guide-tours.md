# Guide: page tours and step changes — handoff spec

- Canvas: https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3 (`Rising Dough · Guide page tours and changes`; pages steps, tours, overlays, entry, parts)
- Base canvas: https://claude.ai/artifact/KU63LRxEj9i8APcWTh6Cmb (the 12-step guide; read only). This spec covers only what the new canvas adds or changes; `docs/design/specs/guide.md` (T-UG03 #322) covers the base canvas and points here from its § Changes.
- Design system: Rising Dough — Sourdough (docs/design/system/)
- Package: docs/design/guide/ (kind: extension, base: rising-dough-frontend), built by T-UG04a..f
- Issue: #323 (boards), #322 (spec of the base canvas) · Requirements: docs/requirements.md guide section (T-UG01 #320) · Change request: docs/design/requests/2026-12-11-guide-tours.md
- Agreed with the operator: 2026-12-11 ("Agreed, Guide section ok, continue with spec and issues")

## Screens and states

Every board has a light and a dark artboard at the same size: `<stem>-1440-{light,dark}.dc.html`, and `<stem>-390-{light,dark}.dc.html` where a phone board is drawn. One phone board is drawn per area; the other pages' phone layout follows their 1440 board with the shipped phone chrome (tab bar, bottom sheet for the card). That is deviation D1 below.

| Canvas page | Board stem | What it shows | Widths | Package page |
|---|---|---|---|---|
| steps | `step01-make-it-yours` | Step 1 on Settings › preferences: theme ring, Starter section (show, name), Workspace. Tasks: pick a theme, name Levi (optional). No password task; passkey hint as optional copy | 1440 | `pages/steps/01-make-it-yours` |
| steps | `step04-categories--do` | Step 4 on Settings › categories: system categories only (reconciliation, transit), ring on `+ new category` | 1440 | `pages/steps/04-categories--do` |
| steps | `step05-salary--done-anchor-offer` | Step 5 done on `/ledger?view=upcoming`: Salary row, offer "use Salary to start your periods" | 1440 | `pages/steps/05-salary--done-anchor` |
| steps | `step07-ledger--tour` | Step 7 tour on the current Ledger (`actual · upcoming` tabs, period stepper, export); pins actual tab, row, ⋮ | 1440 | `pages/steps/07-ledger--tour` |
| steps | `step08-upcoming--do` | Step 8 on `/ledger?view=upcoming`, empty state, ring on `[ new entry ]` (phone: tab bar `+`) | 1440, 390 | `pages/steps/08-upcoming--do` |
| steps | `step08-upcoming--dialog` | New entry dialog, kind `planned` ringed: Birthday dinner −180.00, 28/11/2026 | 1440 | `pages/steps/08-upcoming--dialog` |
| steps | `step08-upcoming--done` | Planned row; pins promote, ⋮ (paid by existing, edit, delete) | 1440 | `pages/steps/08-upcoming--done` |
| steps | `step09-rules--do` | Step 9 on `/plan/rules` (Salary rule listed), ring on `+ new rule` | 1440 | `pages/steps/09-rules--do` |
| steps | `step09-rules--dialog` | New entry dialog, kind `repeats`: Rent −2,400.00 monthly on the 1st from 01/12/2026 | 1440 | `pages/steps/09-rules--dialog` |
| steps | `step09-rules--tour` | Rules tour: per-month hero, next column, ▸ overrides, ⋮. Also the `/plan/rules` page tour | 1440, 390 | `pages/steps/09-rules--tour` |
| steps | `step12-today--tour` | Today tour, 6 pins: per day, period bar, can I afford it, Levi card with check-in (starter only), goals card, upcoming | 1440, 390 | `pages/steps/12-today--tour` |
| tours | `tour-accounts` | Accounts: balance, set aside · free, over flag, reconcile, ⋮, net worth | 1440 | `pages/tours/accounts` |
| tours | `tour-ledger-upcoming` | `/ledger?view=upcoming`: period stepper, overdue group, promote, ⋮ menu open (paid by existing…, override, skip, edit rule, open in rules →), ƒ/↻ tags, type filter | 1440, 390 | `pages/tours/ledger-upcoming` |
| tours | `tour-ledger-recently-deleted` | `/ledger/recently-deleted`: 30 days, days left, restore | 1440 | `pages/tours/ledger-recently-deleted` |
| tours | `tour-plan-year` | `/plan?tab=year`: year stepper, a month cell, marks legend, categories without budget | 1440 | `pages/tours/plan-year` |
| tours | `tour-plan-analytics` | `/plan?tab=analytics`: range, by category, in vs out, largest items | 1440 | `pages/tours/plan-analytics` |
| tours | `tour-plan-goals` | `/plan?tab=goals`: + new goal, a goal, ⋮ menu open, bakery shelf, archived | 1440, 390 | `pages/tours/plan-goals` |
| tours | `tour-goal-detail` | `/goals/{id}`: how far, held in, pace, history, allocate/release/⋮ | 1440 | `pages/tours/goal-detail` |
| tours | `tour-settings-prefs` | `/settings?tab=prefs`: theme, Starter, Guide section, Workspace | 1440 | `pages/tours/settings-prefs` |
| tours | `tour-settings-fx` | `/settings?tab=fx`: rates, as of, refresh | 1440 | `pages/tours/settings-fx` |
| tours | `tour-settings-security` | `/settings/security`: password, passkeys, sessions | 1440 | `pages/tours/settings-security` |
| tours | `tour-settings-users--admin` | `/settings/users` (admin): + add user, + invite by email, role, ⋮ | 1440, 390 | `pages/tours/settings-users` |
| tours | `tour-settings-users--member` | Settings for a member: no users tab, no users tour | 1440 | `pages/tours/settings-member` |
| tours | `tour-settings-feedback` | `/settings/feedback`: send feedback, a report, status | 1440 | `pages/tours/settings-feedback` |
| overlays | `tour-starter-drawer` | Levi's drawer (`GET /starter`): mood, recent feeds, getting set up, milestones | 1440, 390 | `pages/tours/starter-drawer` |
| overlays | `tour-paid-by` | Paid by existing dialog: find, candidates, promote instead | 1440 | `pages/tours/paid-by` |
| overlays | `tour-new-entry` | New entry dialog: kind, direction, add and new, amount | 1440 | `pages/tours/new-entry` |
| overlays | `tour-feedback-dialog` | Send feedback dialog: type, where, attach this page | 1440 | `pages/tours/feedback-dialog` |
| entry | `today-reoffer` | Today notice when the step catalogue changed | 1440, 390 | `pages/entry/today-reoffer` |
| entry | `help-menu-guide` | header ⋮ menu (the `?` menu until 3.8.1, [request](../requests/2026-12-13-one-header-menu.md)) with `tour this page` and `take the guide` above the shipped rows | 1440, 390 | `pages/entry/help-menu-guide` |

The parts page holds `PartHeader` (the header with `ring` = none, new-entry or help). Pages that reuse a step tour as their page tour (sticky note on the tours page): `/today` (step 12), `/ledger` actual (step 7), `/accounts` (`tour-accounts`, replacing the step 3 pins of the base canvas), `/plan?tab=budget` and `?tab=forecast` (steps 6, 10, 11 of the base canvas), `/settings?tab=categories` (step 4), `/plan/rules` (step 9).

## Components

No new component. Every board uses the base canvas pieces: card (`g-card`, `g-card--left`), ring (`g-spot`, `g-spot--filled`), pins (`g-pin`, `g-pinned`, `g-pins`), pill (`g-pill`), fed line (`g-fed`), notice (`g-notice`), plus shipped `rd-*` components. Canvas-only helpers in `theme/tours.css` (`t-menu`, `t-drawer`, `t-sheet`, `t-cand`, `t-kv`, `t-section`) draw shipped app surfaces (row menus, the starter drawer, the paid-by list); the package uses the app's real components for them, not these classes.

A page tour card differs from a step card only in its top row and actions: top `tour · <page>` with `close`; actions `take the guide` (link) and `got it` (outline). No step counter, no back/skip.

## Behaviour (wiring)

| Control | Behaviour |
|---|---|
| Tour card `got it` | Marks the tour seen for this user (per tour id) and closes the card. |
| Tour card `close` | Closes without marking seen; the tour opens again on the next visit while page tours on first visit is on. |
| Tour card `take the guide` | Starts or resumes the setup guide at the first open step. |
| Page tour auto-open | On the first visit to a page or tab that has a tour, when Settings › preferences › page tours on first visit = on and no guide step is running. |
| ⋮ menu `tour this page` | Opens the tour for the current page and tab or view. Hidden when the page has no tour. |
| ⋮ menu `take the guide` | Starts or resumes the guide; shows `· n of 12`; after finishing reads `take the guide again`. |
| Settings › Guide `take it again` | Restarts the guide from step 1 (data stays). |
| Settings › Guide `page tours on first visit` | on/off for auto-open. |
| Settings › Guide `reset tours` | Clears seen tours; `tours seen · n of N` counts the catalogue. |
| Today re-offer `show me what's new` | Runs only the steps whose catalogue entry changed since the version the user finished. |
| Today re-offer `not now` | Hides the notice until the catalogue version changes again. |
| Step 5 `use Salary to start your periods` | Sets the period anchor to the Salary rule's day (7th); the done card then reads `7 nov → 7 dec, 17 days left`. `not now` leaves calendar months. |
| Step 8 ring | `[ new entry ]` (desktop header) or the tab bar `+` (phone) opens new entry; step 8 asks for kind `planned`. |
| Step 9 ring | `+ new rule` on `/plan/rules` opens new entry with kind `repeats` preselected (the shipped `/add?when=repeats`). |
| Members | Never offered the users tour; no step or pin points at the users tab. |
| Starter hidden | Pins and lines marked `data-starter-only` (Levi card pin on Today, the drawer tour, the Starter section line) are dropped and the rest renumbered. |

## Copy

The card lines on each board are the copy. Points fixed in this round:

- Step 1: no password task. Hint: "Signing in on your phone too? A passkey in Settings › security saves typing the password. Optional, any time."
- Step 4: "Categories are what you spend on and earn from. The app keeps two of its own for moving money; add the ones you actually think in. Three to five is plenty. We'll use Groceries, Rent, Eating out and Salary from here on." (no "starts with Other and Salary").
- Step 5 done: "Salary repeats on the 7th, so it's in Upcoming now. Your periods still run by calendar month. Start them on payday instead? Then the first is 7 nov → 7 dec, 17 days left."
- Step 9 tour has no fed line (On repeat is fed at step 5).
- Today re-offer: "The guide has three new stops since you took it: upcoming, rules and goals. About three minutes." The list of stops comes from the changed catalogue entries.
- Feedback dialog types are `bug` and `feature`; the attach line follows the shipped hint (amounts, names and notes masked).
- Help rows: `tour this page`, `take the guide · n of 12`, `take the guide again`.

## Motion

None new; the base canvas Ref-motion applies to the card, ring and pins.

## Tokens

None new. `--ring`, `--gap-c`, `--guide-card-w` come from the base spec.

## Data the app must provide

- Tour catalogue: tour id per page, tab or view and overlay, its pins (target selector, text) and a version; seen-tour ids per user.
- Step catalogue version (`GUIDE_VERSION`) and the version the user finished, for the re-offer and for "what's new".
- Preferences: page tours on first visit (bool).
- `n of 12` progress for the help row and the Settings › Guide line.

## Deviations

- D1: phone boards are drawn once per area (steps 8, 9, 12; ledger upcoming; plan goals; settings users; starter drawer; re-offer; help menu). Other phone layouts follow the 1440 board on the shipped phone chrome; the builder renders them and records them as derived, not drawn.

## Open questions

None.
