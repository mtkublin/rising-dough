# Frontend audit 2026-12-10: T-FB21 feedback dialog markup and CSS

Item T-FB21 (issue #261), branch `wi/feat/feedback/T-FB21`, audited at `62b748a5`.
Change: `layouts/base.html` includes `fragments/dialogs/feedback.html` (hidden `<dialog id="feedback">`) on every page;
new CSS `rd/css/components/feedback-report.css`. Opening and wiring JS is not part of this item, so the dialog was
opened by script (`document.getElementById('feedback').showModal()`).
Design-Ref: docs/design/feedback/ (bug-empty, bug-filled), docs/design/specs/feedback.md.

Run: `frontend-visual-audit` skill (Playwright Chromium, overflow predicate and duplicate-id check of
`scripts/audit_frontend.py`), under the heavy lock, on a migrated scratch copy of `data/demo.sqlite` (never
`data/budget.sqlite`), logged in as a scratch admin. Themes light and dark (localStorage `rd-theme`). 36 captures
(3 routes x 3 viewports x 2 themes x dialog closed/open), all pages HTTP 200, zero 4xx/5xx responses.
Screenshots: `<scratchpad>/fb21a/shots/<theme>_<width>_<route>_<closed|open>[_dialog].png`. Viewed: light and dark 1440
`/today` open, light 375 `/today` open, light 1440 `/ledger` closed (renders as before), package bug-empty 1440.

## Routes x viewports (1440, 1024, 375 each; light and dark; closed and open)

| Route | hScroll | overflowing | dupIds | consoleErrors | requestFailures |
|-------|---------|-------------|--------|---------------|-----------------|
| /today | 0 | 0 | 0 | 0 | 0 |
| /ledger | 0 | 0 | 0 | 0 | 0 |
| /settings | 0 | 0 | 0 | 0 | 0 |

Identical in all 12 combinations per route. Dialog geometry: 560 px wide at 1440 and 1024 (scrollWidth = clientWidth),
full-width sheet at 375 (375 x 745, bottom-anchored, [ send ] pinned in the foot). Broken images 0. Exactly one `#feedback`
per page.

## Step 3b

- Template logic: rg of `fragments/dialogs/feedback.html` and the `base.html` diff for `float`, `/ 100`, `* 100`,
  `set`: no match. Values come from the view model (`fb.where_key`, `fb.where_label`, `fb.title_max`, `fb.groups`). Ok.
- Swap targets: every `hx-target` on the 9 page loads matches exactly one element (0 bad). The dialog adds none. Ok.
- Failing saves: the form posts to `/feedback` but has no client wiring in this item (T-FB22 / T-FB23), so no save
  can be triggered; not applicable here. No numbers are printed by the dialog.

## Comparison with package pages bug-empty / bug-filled

Same structure, copy, order of fields, radio pills, hint, public notice, attach box, [ send ] position, colours in
both themes, 560 px dialog and bottom sheet. Differences:

1. Initial focus: ours lands on the close button (browser default, double ring visible in the 1440 and 375 captures);
   the package shows focus on the title input. Expected to be fixed by the wiring item (focus title on open).
2. The details textarea shows a resize grip in ours (dark 1440); the package shows none.
3. Textarea text inset is about 4 px smaller than the title input text (481 vs 485 px at 1440 dark).
4. At 375 the title placeholder is cut ("e.g. Budget bar doesn't move af"); the package is drawn at 390.
5. bug-filled (typed text, ticked attach) not reproduced: no input wiring needed, native inputs; filled state not captured.

## Findings

None blocking. Items 1 to 4 are polish for the wiring item or a CSS follow-up.
