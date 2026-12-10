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

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/feedback/
CHECK-UI: PASS (colours, lengths, tokens; HINTs new-component x14 in feedback-report.css and new-template feedback.html are covered by the Design-Ref handoff, no ESCALATE)
ROUTES: /today, /ledger, /settings [dialog closed and opened by showModal()] x 1440/1024/375 x light/dark (visual-auditor captures in /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb21a/shots, viewed: dark 1440 today open, light 375 today open; compared with package pages bug-empty/bug-filled and package feedback.css)
FINDINGS:
  - RETURN handoff /today[dialog open] @ 1440 dark (all widths, both themes): details textarea differs from the package: resize grip shown, padding 12/16 instead of 14/20 (the "4px smaller inset"), radius --radius-menu instead of --radius-period. One root cause: main.css:18-19 imports components/feedback-report.css BEFORE components/field.css in the same layer, so field.css:182 `.rd-textarea` (padding, border-radius, resize: vertical) beats `.rd-fb-textarea` (feedback-report.css:101-110) at equal specificity. Fix: import feedback-report.css after field.css in rd/css/main.css (then run `just css`), or raise the selector to `.rd-fb-dialog .rd-fb-textarea`. Same check for `.rd-fb-dialog .rd-input__control`. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb21a/shots/dark_1440_today_open_dialog.png, src/budget_planner/web/static/rd/css/main.css:18)
SUGGESTIONS:
  - Initial focus on the close button (double ring) is the wiring items' job (T-FB22/23: focus title on open). Not blocking here.
  - Title placeholder is cut at 375 ("... doesn't move af"); package is drawn at 390 and the phone 320/390 pages are the reference. Consider a shorter placeholder or let it be.
  - Deviations judged acceptable: no name on the where combobox (hidden location field), details field name, :has()/aria-invalid state classes instead of .is-*, literal lengths replaced by tokens, phone where-sheet deferred to T-FB23. None changes intent (focal point, primary action, flow).
  - States errors, sending, send-failed, discard, where-open need wiring and are not reachable in this item; re-review them in T-FB22/23.

### Re-review at 88086886
check-ui PASS. main.css now imports feedback-report.css after field.css. Computed style of the details textarea in an
open (showModal) dialog with the app bundle, light and dark, 1440 and 375: resize none, padding 14px 20px, border-radius
24px, height 140px (1440) / 132px (375). All equal the package feedback.css (.rd-fb-textarea, narrow override 132px).
The earlier RETURN finding (grip, inset, radius) is fixed. Remaining items are suggestions only.
VERDICT: PASS
