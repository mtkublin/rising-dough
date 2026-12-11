# Rising Dough · Feedback (handoff package)

Extension of the `rising-dough-frontend` package: the help menu, the feedback dialog and its states (T-FB05a) and Your reports, Settings › feedback (T-FB05b). Open `index.html` from disk; no build step.

## Source
- Canvas: https://claude.ai/artifact/8tmqVtvajvHbXGPYaqy4zR ("Rising Dough · Feedback", version 27).
- Spec: `docs/design/specs/feedback.md` (change request `docs/design/requests/2026-12-10-feedback.md`, ADR-0182).
- Design system: Rising Dough, Sourdough (`docs/design/system/`); base package `../rising-dough-frontend/` (css, js, fonts, icons linked, never copied).
- Delivered 2026-12-10. Tasks T-FB05a (#242) and T-FB05b (#243).

## What changed
- **Help menu.** The header `?` is a menu button: desktop menu (keyboard shortcuts, send feedback, your reports; arrows, Home/End, Esc, outside click), phone help sheet (`HELP`, same rows, the muted "guide rows go here later" annotation). The `?` key still opens the shortcut sheet, which gains the row `f · Send feedback`; `f` opens feedback.
- **Feedback dialog** (a dialog from 768 px, a sheet below): type pills (a radio group), title, where (combobox over the fixed key list; a sheet on phone), details, the always-visible public notice, "attach this page" with its masking hint, `[ send ]`. Pages for bug empty, filled, feature (from Today), where open, errors, sending, sent (toast with `view`), could not send (retry), discard, attach ticked.
- **Wiring.** Esc and the x close an untouched dialog; with anything typed they open "Discard this report?". Send validates (messages after `▲`, focus on the first), then shows `[ sending ··· ]` and goes to the sent page. Switching type keeps the text and swaps placeholders and the no-details line. Ticking "attach this page" only toggles the box: nothing is captured until send (spec); the hint is the banner and is always shown.
- **CSS and JS.** `static/css/feedback.css` (feature classes only, tokens only, no new tokens) and `static/js/feedback.js` (a static stand-in for the server: delete it when the templates are wired). New classes are listed on `components.html`: `rd-help`, `rd-help__menu`, `rd-menu--sheet`, `rd-help-sheet*`, `rd-fb-*`, `rd-sheet-form*`, `rd-listbox`, `rd-option`, `rd-fb-alert`, `rd-toast--action`.
- **Reused from the base:** `rd-dialog` band and body, `rd-field`, `rd-input`, `rd-textarea`, `rd-btn*`, `rd-flash--error` (the could-not-send alert), `rd-toast`, `rd-kbd`, `rd-menu__item`, `rd-hero`, `rd-panel`, `rd-tabs`, the ledger table and the phone tab bar. `rd-listbox`/`rd-option` (the Allocate combobox look) and the toast link action are not in the base package and are defined in `feedback.css`.
- **Your reports** (Settings › feedback, `reports*.html`): the settings page with a new last tab `feedback`; a bordered box with the count and "newest first", a column header, and one row per report (type, title with where, sent date, status with its note, an arrow). Status glyphs: `○ received`, `◐ in progress`, `◇ planned`, `● done`, `✕ won't do`. On phone a row is three lines (title and arrow, type and where, status and date) and the tabs scroll to the active one. A row opens the report: a read-only dialog (a sheet on phone) with the status box, title, where, sent, "page attached" and details (`reports--detail.html`); Esc, the x or a click outside returns to the list. Empty (`reports--empty.html`) shows "Nothing reported yet." and `[ send feedback ]`; unreachable (`reports--unreachable.html`) shows the alert with `try again` (back to the list) and `[ send feedback ]`. `[ send feedback ]` opens the feedback dialog page.
- **Wired.** The help menu row, the help sheet row and the toast `view` now go to `reports.html` (T-FB05a left them inert). Only the done report opens a detail page; the other rows are inert samples (`data-handoff-inert`).
- **New classes** (all in `feedback.css`): `rd-box`, `rd-reports*`, `rd-report*`, `rd-rep-status*`, `rd-rep-detail*`, `rd-hero--title`, `rd-panel--reports`; listed on `components.html`. The canvas names `rd-status` and `rd-detail` collide with base classes, so they are `rd-rep-status` and `rd-rep-detail` here.
- Pages are drawn at the canvas size: the page behind a dialog is one screen high (`fb-board`) and dimmed to 35 % while a dialog is open. States with no 320 board use the 390 page, which does not scroll sideways at 320.

## Deviations
Numbered like the `[[deviation]]` rows in `handoff.toml`. Every page has one row with the measured ratio (rounded up) and cluster; a ratio over 0.05 is explained by 1 and 2. `reports--detail` is the scrim (1) over the list; the other `reports*` pages are the header (5).
1. **Scrim.** The canvas dims the page with its own overlay (`--backdrop`: #050504 / #3a3530 at 80 % on desktop, black at 62 % on phone). The spec maps it to the shipped `--color-scrim` (open question 2, no new token), so every pixel under the scrim differs by a level or more; the dialog and sheet themselves differ by about 1 to 2 % of their pixels (text edges). Pages: all dialog and sheet pages.
2. **Backdrop page.** The page behind the dialog uses the base ledger and Today classes; the canvas draws a simplified copy, so rows, column headers and chips sit 1 to 4 px apart. Pages: all.
3. **Annotation colour.** `--rule-strong` becomes `--color-annotation` (light #d9d2c8 instead of #d9cfc3), spec open question 1. Page: `help-sheet-phone`.
4. **Discard.** The canvas draws the confirm alone over the page; live, it opens over the form. The static page follows the canvas. Page: `discard`.
5. **Header buttons.** The canvas gives `[ new entry ]`, `settings` and `sign out` 20 px side padding and 14 px text; the base header uses 18 px and 13 px, so they are 2 to 4 px narrower (1 to 2 px on phone). The extension does not change the base header. Pages: `reports`, `reports--empty`, `reports--unreachable`, `reports--detail` (ratio 0.004 to 0.012, cluster the header buttons).
6. **Reference boards.** `Ref-copy`, `Ref-contract`, `Ref-components` and `Ref-masking` are documents (copy deck, backend contract, component and masking tables), not screens, so no page draws them and no `[[board]]` row maps them; the template does not ask for it. Their content is in the spec; the new classes are on `components.html`. Row on `reports.html`.

Also recorded: the `?` keeps the accessible name "Help" on phone (spec open question 3, as `help-menu.p390`); static pages open their dialogs without a focus ring except the empty dialog (title focused), as drawn; the where list on phone opens as its own sheet only from the field (the `where-open` page draws it open).

## Not in this package
- The reference boards `Ref-copy`, `Ref-contract`, `Ref-components`, `Ref-masking` (deviation 6; their content is in the spec).
- Detail pages for the five other sample reports, a longer list (paging) and the 320 px boards of the detail, empty and unreachable states (not drawn; the 390 pages do not scroll sideways at 320).
- The snapshot capture and masking, the 2 MB "too big" line (no board; browser behaviour in the app, spec Contract and Masking), the 413, 429 and 502/503 response lines, the offline line and the private-repo copy variants (`FEEDBACK_REPO_PUBLIC=false`): copy and behaviour are in the spec.
- Application code: the dialog is built from this package in later tasks (T-FB06 on).
