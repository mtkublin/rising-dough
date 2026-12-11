# Feedback — handoff spec

- Canvas: https://claude.ai/artifact/8tmqVtvajvHbXGPYaqy4zR ("Rising Dough · Feedback", version 27; board file names below are the canvas files, dark = `<name>.dc.html`, light = `<name>.light.dc.html`)
- Design system: Rising Dough — Sourdough (docs/design/system/)
- Package: docs/design/feedback/ (kind: extension, base: rising-dough-frontend)
- Issue: #224 (spec task #241) · Requirements: docs/requirements.md §17 "User feedback" · change request docs/design/requests/2026-12-10-feedback.md · ADR-0182 (feedback to GitHub issues)
- Agreed with the operator: 2026-12-10

The canvas wins where this spec and the canvas disagree; the builder records a deviation ([ADR-0155](../../adr/0155-designer-skill-handoff-builder-and-package-template.md) §2). The canvas uses older variable names; section Tokens maps each to the shipped `--color-*` token.

## Screens and states

Every board is drawn in dark and light. `p390` and `p320` are phone boards (width 390 and 320); a board without a suffix is 1440. A state with no 320 board uses the 390 board and must not scroll horizontally at 320.

### Entry: help menu

| Page (package path) | Artboards (dark, light) | Viewports | Notes |
|---|---|---|---|
| `feedback/entry` (help menu, desktop) | `Main.dc.html`, `Main.light.dc.html` | 1440 | `?` (`rd-help`) with the menu open under it: keyboard shortcuts, send feedback, your reports. Header otherwise unchanged. |
| `feedback/entry-phone` | `Main.p390.dc.html`, `Main.p390.light.dc.html`; `Main.p320.dc.html`, `Main.p320.light.dc.html` | 390, 320 | The phone `?` (same round button) opens the help sheet, not the feedback dialog (href `help-menu.p390` / `help-menu.p320`). At 390 the header links use 6 px side padding; at 320 the brand takes its own line. |
| `feedback/help-sheet-phone` | `help-menu.p390.dc.html`, `help-menu.p390.light.dc.html`; `help-menu.p320.dc.html`, `help-menu.p320.light.dc.html` | 390, 320 | Bottom sheet `rd-help-sheet` with rows keyboard shortcuts, send feedback, your reports, and the muted "guide rows go here later" annotation (`rd-help-sheet__later`). The `?` shows `is-open`. |

### Feedback dialog (dialog on desktop, sheet below 768 px)

| Page (package path) | Artboards (dark, light) | Viewports | Notes |
|---|---|---|---|
| `feedback/bug-empty` | `feedback-bug.dc.html`, `feedback-bug.light.dc.html`; `feedback-bug.p390.*`; `feedback-bug.p320.*` | 1440, 390, 320 | Type = bug report, empty form, attach unticked, hint and public notice shown. |
| `feedback/bug-filled` | `feedback-bug-filled.dc.html` (+ `.light`); `.p390`; `.p320` | 1440, 390, 320 | Filled, attach ticked. |
| `feedback/feature` | `feedback-feature.dc.html` (+ `.light`); `.p390` | 1440, 390 | Type = feature request, opened from Today (where pre-filled `today`). Placeholders and toast text change, nothing else. |
| `feedback/where-open` | `feedback-location-open.dc.html` (+ `.light`); `.p390`; `.p320` | 1440, 390, 320 | The where combobox open and filtering; on phone it opens as a sheet over the form. |
| `feedback/errors` | `feedback-errors.dc.html` (+ `.light`); `.p390` | 1440, 390 | Missing title and description: `▲` messages under the fields, focus on the first. |
| `feedback/sending` | `feedback-sending.dc.html` (+ `.light`); `.p390` | 1440, 390 | `[ sending ··· ]`, the whole form disabled, attach ticked. |
| `feedback/sent` | `feedback-sent.dc.html` (+ `.light`); `.p390` | 1440, 390 | Dialog closed; toast `● Sent. Thanks for the report.` with `view` on the page the user came from. |
| `feedback/send-failed` | `feedback-send-failed.dc.html` (+ `.light`); `.p390` | 1440, 390 | "Couldn't send. Your report is still here." with `retry`, above the buttons. Attach ticked. |
| `feedback/discard` | `feedback-discard.dc.html` (+ `.light`); `.p390` | 1440, 390 | The existing confirm dialog over the form: "Discard this report?". |
| `feedback/snapshot` | `feedback-snapshot.dc.html` (+ `.light`); `.p390` | 1440, 390 | The attach-this-page state, box ticked, hint under it. |

### Your reports (Settings › feedback)

| Page (package path) | Artboards (dark, light) | Viewports | Notes |
|---|---|---|---|
| `feedback/reports` | `settings-feedback.dc.html` (+ `.light`); `.p390`; `.p320` | 1440, 390, 320 | List, newest first. Desktop columns type, title and where, sent, status, arrow; phone rows stack. |
| `feedback/reports-detail` | `settings-feedback-detail.dc.html` (+ `.light`); `.p390` | 1440, 390 | One report in the usual dialog (sheet on phone), read-only: status first, then title, where, sent, page attached, details. Shows "▣ page attached", never the page. |
| `feedback/reports-empty` | `settings-feedback-empty.dc.html` (+ `.light`); `.p390` | 1440, 390 | "Nothing reported yet." and `[ send feedback ]`. |
| `feedback/reports-unreachable` | `settings-feedback-unreachable.dc.html` (+ `.light`); `settings-feedback-unreachable.p390.*` | 1440, 390 | Replaces the list with the can't-reach line and `try again`; `[ send feedback ]` stays. |

### Reference boards (not package pages)

`Ref-copy`, `Ref-contract`, `Ref-components`, `Ref-masking` (each `.dc.html` and `.light.dc.html`, 1440). Their content is copied into this spec (Copy, Behaviour, Components, Masking) and the package ships them as reference pages `feedback/ref-copy`, `feedback/ref-contract`, `feedback/ref-components`, `feedback/ref-masking`.

## Components

All new classes live in `@layer components`. The ledger's `rd-check`, the existing dialog and sheet, the confirm dialog, the toast with an action, the `rd-alert` (save-failed), the combobox from Allocate, `rd-menu` (row-menu look), `rd-box`, `rd-tabs`, `rd-title` and `rd-caption` are reused as they are.

| Class | What it is |
|---|---|
| `rd-help` | Wrapper of the header `?` button; `position: relative`, anchors the menu. |
| `rd-help__menu` | The desktop menu, absolute under the `?` (top 52 px, right 0, z-index 30). |
| `rd-menu--sheet` | The same `rd-menu` items without chrome (no width, border or shadow), inside the phone sheet; items 56 px tall, 14 px. |
| `rd-help-sheet`, `rd-help-sheet__body`, `rd-help-sheet__head`, `rd-help-sheet__later` | The phone help sheet: panel body with grip, a head with the `HELP` caption and close, and the muted later line. |
| `rd-fb-type`, `rd-fb-type__opt` (`is-on`) | The type radio group drawn as two pills (44 px, pill radius); one tab stop, arrows switch; on = ink fill. |
| `rd-fb-where__tag`, `rd-fb-where__caret` | The where field's trailing tag and caret on the existing combobox. |
| `rd-fb-attach`, `rd-fb-attach__opt` (`is-disabled` while sending) | "attach this page" row, 44 px tall, using `rd-check`. |
| `rd-check` | Reused: the ledger's checkbox (18 px, `accent-color: var(--color-ink)`). |
| `rd-fb-hint` | 12 px muted masking hint under the tick; linked with `aria-describedby`. |
| `rd-fb-public` | 12 px muted public notice under details; no border, no icon. |
| `rd-fb-attached` | "▣ page attached" in a report. |
| `rd-fb-sending`, `rd-fb-dots` | The `[ sending ··· ]` button content. |
| `rd-sheet-form`, `rd-sheet-form__fields`, `rd-sheet-form__foot` | Form layout of the dialog and sheet: scrolling fields area and a foot with the single button. |
| `rd-reports__head`, `rd-reports__count`, `rd-reports__cols`, `rd-reports__list`, `rd-reports__down` | Your reports header, count, desktop column header, list and the unreachable stack. |
| `rd-report` (`rd-report--phone`) and `__type`, `__title`, `__where`, `__date`, `__status`, `__note`, `__go`, `__top`, `__meta` | One report row; the whole row is one link. Desktop grid `120px 1fr 96px 260px 24px`; phone stacks title, type and where, then status and date. |
| `rd-detail`, `rd-detail__status`, `rd-detail__status-main`, `rd-detail__title`, `rd-detail__dl`, `rd-detail__text` | The read-only report dialog body. |
| `rd-status` (`--done`, `--closed`) | Glyph plus word, never colour alone: `○ received · ◇ planned · ◐ in progress · ● done` (medium weight), `✕ won't do` (muted). |
| `rd-empty-box` | Left-aligned `rd-box` with more padding for the empty and unreachable states. |

Also on the canvas but existing in the app: `rd-header__on` (current Settings button), `rd-toast--action` and `rd-toast__action` (the 2026-12-09 toast link action, request `docs/design/requests/2026-12-09-toast-link-action.md`), `rd-bake--title`, `rd-bake__title`, `rd-box`, `rd-tabs--scroll`.

Specifics:

- Attach this page is unticked each time the dialog opens. Nothing is captured until send.
- Switching the type keeps title, details and the attach tick; only the placeholders and the toast text change.
- The where field is pre-filled from the page the dialog opened over. No tag shows whether it changed; the server works that out.
- The where combobox groups follow the app's areas, matching letters are underlined, and an empty match shows the "where, no match" line.
- Field errors use the over colour on the border and the line, plus `▲`, so colour is never the only signal.
- The public notice is not a warning; no border, no icon.

## Behaviour (wiring)

One row per control. Hooks are those of Ref-contract.

| Control | What it does |
|---|---|
| `?` button `[data-js="help-menu"]`, desktop | Menu button pattern: click or Enter/Space opens `rd-help__menu` under it (`aria-haspopup="menu"`, `aria-expanded`, `is-open`); focus moves to the first item. Down/Up arrows move through the items (wrapping), Home/End jump, Esc or an outside click closes and returns focus to `?`. Items: keyboard shortcuts (with `?`), send feedback (with `f`), your reports. |
| `?` key | Opens the shortcut sheet directly (unchanged). |
| Help menu: keyboard shortcuts | Closes the menu, opens the existing shortcuts dialog (`dialog.shortcuts`); its list gets the row `f · Send feedback`. |
| Help menu: send feedback `[data-js="feedback-open"]` | Closes the menu and opens `#feedback`; focus returns to the opener on close. |
| Help menu: your reports | Navigates to `/settings/feedback`. |
| Phone `?` (below 768 px) | Opens the help sheet (`rd-help-sheet`, `role="dialog"`, title `HELP`), not the feedback dialog; the button's accessible name stays "Help" as drawn. The sheet closes with its ✕, a backdrop tap or Esc. Rows, in order: keyboard shortcuts (`#shortcuts`), send feedback (`[data-js="feedback-open"]`, opens `#feedback` as a sheet), your reports (`/settings/feedback`). The muted `guide rows go here later` line is a canvas annotation (`rd-anno`, `aria-hidden`): the package draws it as annotation, the app does not render it. |
| `f` | Opens feedback. Ignored while focus is in an input, textarea, select or contenteditable element, and while a dialog is open (like `n`). Not bound to any existing shortcut. |
| Type radio group `rd-fb-type` | A radio group: one tab stop, arrow keys switch and select; click selects; `is-on` follows the checked input. Default `bug`. Switching keeps title, details and attach; swaps placeholders, the no-details error line and the toast text. |
| Title | Text, required, 3–120 characters, trimmed. Empty shows "Add a short title.", short shows "Title needs at least 3 characters." |
| Where combobox | The Allocate combobox over the fixed key list (Ref-contract): pre-filled from `<html data-view>`; typing filters and underlines matches; arrows move, Enter picks, Esc closes the list only. No match shows the "where, no match" line. On phone it opens as a sheet over the form (search label "where in the app"). Required, must be a known key. |
| Details | Textarea, required, 10–4,000 characters, line breaks kept. Empty shows the type's "no details" line, short shows "A few more words, please." |
| Attach this page `#fb-attach` | Checkbox (`rd-check`), unticked each time the dialog opens. The masking hint is always shown under it (`aria-describedby`). Ticking captures nothing; the snapshot is taken on send, of the page under the dialog. Over 2 MB before gzip, the browser shows the "too big" line under the tick, sends nothing, and the box stays ticked until the user unticks it. |
| `[ send ]` | The only button; same for both types. Validates; with errors it keeps the dialog open, shows each message under its field after `▲` and focuses the first. Valid: POST `/feedback` (urlencoded, CSRF token), the button shows `[ sending ··· ]` and the whole form is disabled. 201 closes, returns focus to the opener and shows the sent toast. Other responses per the Responses table below. |
| ⌘/Ctrl Enter | Same as `[ send ]`, from any field. |
| Esc and ✕ | With nothing typed: close, focus back to the opener. With anything typed (title, details, or a changed type, where or tick): open the discard dialog first. Esc inside the open where list closes the list only. |
| Discard dialog | "Discard this report?" / "What you wrote will be lost." `keep writing` (default focus) returns to the form; `discard` closes it and drops the draft. The draft lives in memory only while the dialog is open. |
| `retry` (could-not-send alert, offline alert) | Sends again with the same draft. |
| Toast `view` | Opens `/settings/feedback`. The toast is the existing toast with an action and lives on the page the user came from. |
| Report row `rd-report` | The whole row is one link; opens the read-only report dialog (sheet on phone): status first, then title, where, sent, page attached, details. ✕ and Esc close it; nothing to edit. |
| `older →` | Pages the list, 50 a page, like Ledger. |
| `try again` (unreachable state) | Re-requests `/settings/feedback` (same page); the list returns when GitHub answers. `[ send feedback ]` is still offered and opens the dialog. |
| `[ send feedback ]` (empty and unreachable states) | Opens `#feedback`. |
| Settings tab `feedback` | After `users`; opens `/settings/feedback`. |

### Responses to POST /feedback

| Response | What the dialog does |
|---|---|
| 201 Created | Closes, returns focus to the button that opened it, shows the sent toast for that type. |
| 422 with `{"errors": {"title": "…", "description": "…"}}` | Keeps the dialog open, shows each message under its field after ▲, as written, moves focus to the first. |
| 413 | The page snapshot is too large. Untick "attach this page" and send again; shows the could-not-send line. The rest of the form stays. |
| 429 | Shows "Too many reports at once. Try again in a minute." above the send button. |
| 502 or 503 | GitHub is down or the token is bad or missing (502), or feedback is switched off (503). Shows the could-not-send line with retry; the draft stays in the browser. Nothing is stored on the host. |
| other 5xx, timeout or offline | Shows the could-not-send or offline line with retry. Nothing typed is lost. |

## Copy

Copied verbatim from `Ref-copy.dc.html`. `{curly}` parts are filled in. Screen-reader labels are sentence case ("Send feedback"); on-screen labels, menu items and dialog titles are lowercase. No dough words.

### Entry

| Where | String | Note |
|---|---|---|
| help button label | Help | desktop `?`, read by screen readers |
| help menu | keyboard shortcuts · send feedback · your reports | with `?` and `f` on the right |
| phone `?` label | Send feedback | read by screen readers |
| shortcut sheet row | f · Send feedback | added to the existing list |

### Dialog

| Where | String | Note |
|---|---|---|
| title | send feedback | in the band |
| type | bug report · feature request | |
| labels | title · where · details · attach this page | nouns, the same for both types |
| title placeholder · bug | e.g. Budget bar doesn’t move after an edit | phone (below 768 px): e.g. Budget bar is stuck (the long copy is cut at 375 and 320) |
| title placeholder · feature | e.g. Split one payment across two categories | phone: e.g. Split one payment |
| where search label | where in the app | phone sheet |
| where, no match | Nothing matches “{q}”. Pick “not sure · somewhere else”. | |
| details placeholder · bug | What you did, what you expected, and what happened instead. | |
| details placeholder · feature | What you are trying to do, and what gets in the way today. | |
| send | [ send ] | same for both types; the only button. ✕ and Esc close. |
| sending | [ sending ··· ] | |

### Attach this page

| Where | String | Note |
|---|---|---|
| public notice | Title and details are posted as a public GitHub issue. Your e-mail and name are not. | under details, always |
| checkbox | attach this page | unticked by default |
| hint | Amounts, names and notes are masked. The page layout goes public with your report. | under the tick, always shown; `FEEDBACK_REPO_PUBLIC=true` |
| too big | This page is too big to attach. Untick it to send. | under the tick; over 2 MB before gzip, checked in the browser; fallback, no page reaches it today |
| hint · private repo | Amounts, names and notes are masked. The page layout goes to the developers with your report. | `FEEDBACK_REPO_PUBLIC=false` |
| public notice · private repo | Title and details go to the developers as a GitHub issue. Your e-mail and name are not sent. | `FEEDBACK_REPO_PUBLIC=false` |

### Errors and outcomes

| Where | String | Note |
|---|---|---|
| no title | Add a short title. | |
| title too short | Title needs at least 3 characters. | |
| no details · bug | Tell us what happened. | |
| no details · feature | Tell us what would help. | |
| details too short | A few more words, please. | |
| could not send | Couldn’t send. Your report is still here. · retry | 5xx, 502 or 503 from POST /feedback, timeout |
| page not attached | Sent without the page. It could not be attached. | line in the issue body when the snapshot commit fails; not shown in the app |
| offline | You’re offline. Your report is still here. · retry | |
| too many reports | Too many reports at once. Try again in a minute. | |
| sent · bug | ● Sent. Thanks for the report. · view | toast; view opens your reports |
| sent · feature | ● Sent. Thanks for the idea. · view | toast |
| discard title | Discard this report? | |
| discard body | What you wrote will be lost. | |
| discard buttons | keep writing · discard | |

### Your reports

| Where | String | Note |
|---|---|---|
| settings tab | feedback | after users |
| page title | Feedback | in the band |
| box title | Your reports | |
| count | {n} · newest first | |
| columns | TYPE · TITLE · WHERE · SENT · STATUS | desktop |
| type | bug report · feature request | |
| statuses | ○ received · ◇ planned · ◐ in progress · ● done · ✕ won’t do | |
| note | one sentence from the developers, e.g. “Fixed in 2.15.0.” | optional |
| report title | {type} · {date} | in the band, e.g. bug report · 20 nov |
| report labels | where · sent · page · details | |
| updated | updated {date} | after the note |
| empty | Nothing reported yet. · [ send feedback ] | |
| github down | Can’t reach GitHub right now, so your reports can’t be shown. · try again | list replaced; send feedback still offered |
| page | ▣ page attached | in the report, when a snapshot was sent |

## Contract (from Ref-contract)

What the dialog sends and expects. The screens rely on these names, limits and responses.

### What the user fills in

| Field | Type | Required | Rules | Default |
|---|---|---|---|---|
| type | bug · feature | yes | one of the two | bug |
| title | text | yes | 3–120 characters, trimmed | none |
| location | key from the list below | yes | must be a known key | the key of the page it opened over |
| description | text | yes | 10–4,000 characters, line breaks kept | none |
| snapshot | text, gzip + base64 | no | sent only when "attach this page" is ticked. The browser clones the page, removes scripts, CSRF tokens, nonces, event handlers and password and hidden values, masks every text node and the value, placeholder, title, aria-label, alt and data-* attributes outside the keep list (letters → x, digits → 0, punctuation and spaces kept; Reference · masking), and gzips it; ≤ 2 MB before gzip (the largest page today, Ledger at 500 rows, is about 1 MB raw and 41 KB gzipped); over that the browser shows the too-big line and sends nothing. The server sanitizes, masks with the same rule and bounds it again; it never trusts the browser's copy. The POST /feedback body limit is 600 KiB | none (unticked) |

### What we collect without asking

Added to every report. Not shown in the dialog.

| Field | Where it comes from | Example |
|---|---|---|
| reporter marker | server: HMAC of the user id with `FEEDBACK_MARKER_KEY`. The issue never holds the e-mail or the user id. | `rd-reporter:9f2c…` |
| submitted_at | server clock, UTC | 2026-11-20T14:03:12Z |
| view | hidden field from `<html data-view>`: the page's key | ledger.actual |
| path | hidden field: path (no query or hash) when the dialog opened | /ledger |
| location_changed | server: location ≠ view | false |
| app_version | server, rendered into the page | 2.14.0 |
| theme | hidden field: the theme in use, after "system" is resolved | dark |
| viewport | hidden field: window width × height and pixel ratio | 1440x900@2 |
| user_agent | server, request header. Parse it on the server for triage. | Firefox/132 (Macintosh…) |
| locale, time_zone | hidden fields from the browser | en-GB, Europe/Warsaw |

### Where in the app: the fixed list

Label as shown in the dialog, then the key stored. Page-level keys double as `data-view` values.

| Group | Label | Key |
|---|---|---|
| TODAY | today · whole page | `today` |
| TODAY | today · left to spend | `today.hero` |
| TODAY | today · period bar | `today.period` |
| TODAY | today · can i afford it? | `today.afford` |
| TODAY | today · net worth | `today.net_worth` |
| TODAY | today · upcoming | `today.upcoming` |
| TODAY | today · goals card | `today.goals` |
| TODAY | today · levi | `today.starter` |
| LEDGER | ledger · actual | `ledger.actual` |
| LEDGER | ledger · planned | `ledger.planned` |
| LEDGER | ledger · recurring | `ledger.recurring` |
| LEDGER | ledger · filters and search | `ledger.filters` |
| LEDGER | ledger · recently deleted | `ledger.recently_deleted` |
| PLAN | plan · budget | `plan.budget` |
| PLAN | plan · year | `plan.year` |
| PLAN | plan · forecast | `plan.forecast` |
| PLAN | plan · analytics | `plan.analytics` |
| PLAN | plan · goals | `plan.goals` |
| PLAN | plan · goal detail | `plan.goal_detail` |
| ACCOUNTS | accounts · list | `accounts.list` |
| ACCOUNTS | accounts · reconcile | `accounts.reconcile` |
| SETTINGS | settings · categories | `settings.categories` |
| SETTINGS | settings · currency and fx | `settings.currency_fx` |
| SETTINGS | settings · preferences | `settings.preferences` |
| SETTINGS | settings · security | `settings.security` |
| SETTINGS | settings · users | `settings.users` |
| SETTINGS | settings · feedback | `settings.feedback` |
| DIALOGS AND MENUS | new or edit entry | `dialog.entry` |
| DIALOGS AND MENUS | recurring rule | `dialog.recurring_rule` |
| DIALOGS AND MENUS | category picker | `dialog.category_picker` |
| DIALOGS AND MENUS | new or edit account | `dialog.account` |
| DIALOGS AND MENUS | goal dialogs | `dialog.goal` |
| DIALOGS AND MENUS | keyboard shortcuts | `dialog.shortcuts` |
| DIALOGS AND MENUS | row menu | `menu.row` |
| EVERYWHERE | header and navigation | `app.header` |
| EVERYWHERE | sign-in and invites | `app.auth` |
| EVERYWHERE | levi drawer | `app.starter_drawer` |
| EVERYWHERE | not sure · somewhere else | `app.other` |

### Hooks

| Hook | Meaning |
|---|---|
| `[data-js="help-menu"]` | The `?` button in the header. Opens the help menu: a menu under the button on desktop (menu button pattern: arrows move, Esc closes), the same items as a bottom sheet below 768 px. The `?` key still opens the shortcut sheet directly. |
| `[data-js="feedback-open"]` | "send feedback" in the help menu (desktop and phone). Opens `#feedback`, a `<dialog>` on desktop and a sheet below 768 px. |
| `<html data-view="ledger.actual">` | Rendered by the server on every page; the dialog uses it to fill in where and the hidden view field. |
| `[data-js="feedback-snapshot"]` | Takes the page snapshot on send when "attach this page" is ticked: clones the page under the dialog, strips scripts, CSRF tokens, nonces, event handlers, password and hidden values, masks user data (Reference · masking), gzips it and sends it as `snapshot`. |
| `[data-snapshot-keep]` | Marks app chrome whose text stays readable in a snapshot. Everything without it, or outside the built-in keep list, is masked. |
| `f` | Opens feedback. No existing shortcut uses it (g o/l/p/a/s, n, /, [ ], ?, Esc). Like `n`, it is ignored while focus is in an input, textarea, select or contenteditable element, and while a dialog is open, so typing "f" in Ledger search never opens it. |
| ⌘/Ctrl Enter · Esc | Send · close. Esc or ✕ with anything typed opens the discard dialog first. |
| `#fb-attach` | "attach this page", unticked each time the dialog opens. The masking hint sits under it. The snapshot is taken on send, of the page under the dialog (not the dialog). While sending, the button shows `[ sending ··· ]`. |
| form | POST `/feedback`, `application/x-www-form-urlencoded`, with the CSRF token as in other forms. |
| draft | Kept in memory only while the dialog is open. Nothing is stored in the browser. |

### Your reports (Settings › feedback)

The ticketing integration owns the status; the app only shows it.

| Field | Meaning | Example |
|---|---|---|
| who | only issues carrying the signed-in user's reporter marker, also in a shared workspace; cached 3 minutes per reporter | none |
| order, paging | newest first, 50 a page with "older →" like Ledger | none |
| type, title, location | as sent; show the location's label | bug · … · ledger · actual |
| submitted_at | shown as the date in the list, date and time in the report | 20 NOV · 20 nov 2026, 14:03 |
| description | as sent, read-only, in the report | none |
| page attached | yes when a snapshot was committed; the report shows "▣ page attached", never the page itself | ▣ page attached |
| GitHub down | the list is replaced by the can't-reach line with try again; send feedback stays | none |
| status | one of received · planned · in_progress · done · wont_do, mapped from the ticket's state by the integration. A new report starts as received. | done |
| status_note | optional, one short sentence from the developers, shown as written | Fixed in 2.15.0. |
| status_updated_at | when the status or note last changed | updated 1 dec |
| without status sync | if the integration can't send status back, leave out the STATUS column and the status box in the report; everything else stays | none |
| links | "your reports" in the help menu, the toast's "view" and the Settings tab all open `/settings/feedback`; a row opens the report dialog | none |

## Masking (from Ref-masking)

`Ref-masking` shows the ledger as on screen next to the same page in the snapshot, and the rules. Examples: `5,014.55` becomes `0,000.00`; "Takeaway · Credit Card" becomes "xxxxxxxx · xxxxxx xxxx"; the tab "actual 616" becomes "actual 000".

| What | Rule |
|---|---|
| text | every text node: letters → x, digits → 0; spaces, punctuation, signs and line breaks kept, so the layout keeps its shape |
| attributes | value, placeholder, title, aria-label, alt and every data-*, by the same rule |
| kept readable | inside nav, button, label, `.rd-tab`, `.rd-unit`, `.rd-bake__label`, and any element with `data-snapshot-keep` (fixed copy only); digits are masked there too (tab counts, dates). Headings, paragraphs and `__title` / `__note` elements never inherit it, so headings are masked unless they carry `data-snapshot-keep`; `data-snapshot-mask` opts a keep-list element out when it renders user data. Digits in link paths are masked except `/static/` asset paths (no `..`); letter-like symbols (circled letters) are masked like letters |
| default | deny: a new element is masked unless it is on the keep list, so a forgotten mark never leaks |
| kept as is | classes and layout; never data. Inline styles and `<style>` are dropped (no template uses them) |
| who masks | the browser before send, then the server again with the same rule; the server's copy is what is committed |

## Motion

None of its own. The menu, dialog, sheet and toast keep their existing motion (and their reduced-motion behaviour). The `rd-fb-dots` in `[ sending ··· ]` are static characters.

## Tokens

No new tokens (no new tokens, no base token change). Every colour, radius and size comes from the shipped tokens in `src/budget_planner/web/static/rd/css/tokens.css`; the canvas's older names map as below (values are the same in light and dark).

| Canvas name | Shipped token | Usage |
|---|---|---|
| `--ground` | `--color-ground` | Page, text on ink fills |
| `--ink` | `--color-ink` | Text, `is-on` pill and open `?` fill, checkbox accent |
| `--ink-muted` | `--color-ink-muted` | Hint, public notice, captions, report meta |
| `--rule` | `--color-rule` | Borders, row dividers, menu item hover |
| `--raised` | `--color-raised` | Menu background, row hover |
| `--panel` | `--color-panel` | Sheet body, ref cells |
| `--bake` | `--color-bake` | Band background |
| `--crumb` | `--color-crumb` | Band detail |
| `--ink-deep` | `--color-ink-deep` | Text on the band |
| `--now`, `--now-fill`, `--now-edge` | `--color-now`, `--color-now-fill`, `--color-now-edge` | Primary button, links |
| `--over` | `--color-over` | Field errors, `▲` |
| `--rule-strong` (dark `#3a3a34`, light `#d9cfc3`) | `--color-annotation` (dark `#3a3a34`, light `#d9d2c8`) | Stronger borders where drawn; see open question 1 |
| `--backdrop` (dark `#050504`, light `#3a3530`) | `--color-scrim` | Dim behind the dialog and sheet (`rd-dialog::backdrop`, the existing one); see open question 2 |
| `--cat`, `--cat-tint`, `--cat-edge` | unchanged | Category chips in the page behind the dialog (existing `rd-cat`) |
| `--radius-lg`, `--radius-pill` | `--radius-lg`, `--radius-pill` | Boxes and pills |
| `--font-display`, `--font-mono` | as shipped | Band title, labels |

New pieces snap to these: the checkbox is the ledger's `rd-check`; the hint and the public notice are 12 px muted text, no box; the help menu and the error alert reuse the redesign's menu and save-failed alert unchanged.

## Data the app must provide

- `<html data-view="…">` on every page (key from the where list), plus the hidden fields view, path, theme, viewport, locale and time zone.
- `app_version` rendered into the page; the server records submitted_at, user agent and the reporter HMAC marker (`FEEDBACK_MARKER_KEY`).
- `FEEDBACK_REPO_PUBLIC` to choose the public or private-repo hint and notice copy.
- Per report for Your reports: type, title, location key and label, submitted_at, description, page attached flag, status, status_note, status_updated_at (from the ticketing integration; cached 3 minutes per reporter).
- A way to know GitHub is unreachable, to render `reports-unreachable`.

## Open questions

1. `--rule-strong` has no shipped token. The nearest is `--color-annotation`: identical in dark (`#3a3a34`), `#d9d2c8` against the canvas's `#d9cfc3` in light. The builder uses `--color-annotation` and records the small light difference as a deviation; if a distinct border token is wanted it is a base token change, not part of this package.
2. `--backdrop` has no shipped token. The shipped dialog backdrop (`--color-scrim`, translucent) is used; the canvas's opaque `#050504` / `#3a3530` is the page-behind colour of the board, not a token to ship.
3. Ref-components still says the phone `?` opens feedback directly and the phone `?` label in Ref-copy is "Send feedback"; the agreed change request (and `Main.p390`, `help-menu.p390`) make it open the help sheet. This spec follows the boards; the `?` accessible name stays "Help" (as in `help-menu.p390`) and Ref-copy's "Send feedback" label applies to the sheet row.
