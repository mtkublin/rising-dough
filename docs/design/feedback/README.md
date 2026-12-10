# Rising Dough · Feedback (handoff package, part 1)

Extension of the `rising-dough-frontend` package: the help menu, the feedback dialog and its states. Open `index.html` from disk; no build step. Your reports (Settings › feedback) is part 2 (T-FB05b).

## Source
- Canvas: https://claude.ai/artifact/8tmqVtvajvHbXGPYaqy4zR ("Rising Dough · Feedback", version 27).
- Spec: `docs/design/specs/feedback.md` (change request `docs/design/requests/2026-12-10-feedback.md`, ADR-0182).
- Design system: Rising Dough, Sourdough (`docs/design/system/`); base package `../rising-dough-frontend/` (css, js, fonts, icons linked, never copied).
- Delivered 2026-12-10. Task T-FB05a (#242).

## What changed
- **Help menu.** The header `?` is a menu button: desktop menu (keyboard shortcuts, send feedback, your reports; arrows, Home/End, Esc, outside click), phone help sheet (`HELP`, same rows, the muted "guide rows go here later" annotation). The `?` key still opens the shortcut sheet, which gains the row `f · Send feedback`; `f` opens feedback.
- **Feedback dialog** (a dialog from 768 px, a sheet below): type pills (a radio group), title, where (combobox over the fixed key list; a sheet on phone), details, the always-visible public notice, "attach this page" with its masking hint, `[ send ]`. Pages for bug empty, filled, feature (from Today), where open, errors, sending, sent (toast with `view`), could not send (retry), discard, attach ticked.
- **Wiring.** Esc and the x close an untouched dialog; with anything typed they open "Discard this report?". Send validates (messages after `▲`, focus on the first), then shows `[ sending ··· ]` and goes to the sent page. Switching type keeps the text and swaps placeholders and the no-details line. Ticking "attach this page" only toggles the box: nothing is captured until send (spec); the hint is the banner and is always shown.
- **CSS and JS.** `static/css/feedback.css` (feature classes only, tokens only, no new tokens) and `static/js/feedback.js` (a static stand-in for the server: delete it when the templates are wired). New classes are listed on `components.html`: `rd-help`, `rd-help__menu`, `rd-menu--sheet`, `rd-help-sheet*`, `rd-fb-*`, `rd-sheet-form*`, `rd-listbox`, `rd-option`, `rd-fb-alert`, `rd-toast--action`.
- **Reused from the base:** `rd-dialog` band and body, `rd-field`, `rd-input`, `rd-textarea`, `rd-btn*`, `rd-flash--error` (the could-not-send alert), `rd-toast`, `rd-kbd`, `rd-menu__item`, `rd-hero`, `rd-panel`, `rd-tabs`, the ledger table and the phone tab bar. `rd-listbox`/`rd-option` (the Allocate combobox look) and the toast link action are not in the base package and are defined in `feedback.css`.
- Pages are drawn at the canvas size: the page behind a dialog is one screen high (`fb-board`) and dimmed to 35 % while a dialog is open. States with no 320 board use the 390 page, which does not scroll sideways at 320.

## Deviations
Numbered like the `[[deviation]]` rows in `handoff.toml`. Every page has one row with the measured ratio (rounded up) and cluster; a ratio over 0.05 is explained by 1 and 2.
1. **Scrim.** The canvas dims the page with its own overlay (`--backdrop`: #050504 / #3a3530 at 80 % on desktop, black at 62 % on phone). The spec maps it to the shipped `--color-scrim` (open question 2, no new token), so every pixel under the scrim differs by a level or more; the dialog and sheet themselves differ by about 1 to 2 % of their pixels (text edges). Pages: all dialog and sheet pages.
2. **Backdrop page.** The page behind the dialog uses the base ledger and Today classes; the canvas draws a simplified copy, so rows, column headers and chips sit 1 to 4 px apart. Pages: all.
3. **Annotation colour.** `--rule-strong` becomes `--color-annotation` (light #d9d2c8 instead of #d9cfc3), spec open question 1. Page: `help-sheet-phone`.
4. **Discard.** The canvas draws the confirm alone over the page; live, it opens over the form. The static page follows the canvas. Page: `discard`.
5. **Your reports is inert.** The menu row, the sheet row and the toast `view` carry `data-handoff-inert` until T-FB05b delivers the page. Pages: `entry`, `entry-phone`, `help-sheet-phone`, `sent`.

Also recorded: the `?` keeps the accessible name "Help" on phone (spec open question 3, as `help-menu.p390`); static pages open their dialogs without a focus ring except the empty dialog (title focused), as drawn; the where list on phone opens as its own sheet only from the field (the `where-open` page draws it open).

## Not in this package
- Your reports: list, report dialog, empty and unreachable states, and the reference boards `Ref-copy`, `Ref-contract`, `Ref-components`, `Ref-masking` (T-FB05b; their content is in the spec).
- The snapshot capture and masking, the 2 MB "too big" line (no board; browser behaviour in the app, spec Contract and Masking), the 413, 429 and 502/503 response lines, the offline line and the private-repo copy variants (`FEEDBACK_REPO_PUBLIC=false`): copy and behaviour are in the spec.
- Application code: the dialog is built from this package in later tasks (T-FB06 on).
