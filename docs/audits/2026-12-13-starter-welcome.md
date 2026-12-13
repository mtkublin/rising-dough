# Visual audit: Today welcome dialog "Meet Levi" (T-GS17b, #297)

Skill frontend-visual-audit at 58b07e5c. Scratch copy of demo.sqlite (migrated, login user set, no `starter_welcomed` preference), uvicorn on a free port per run, Chromium via Playwright, run under the heavy lock. 8 runs, each on a fresh DB copy: 1440, 1024, 375 x light, dark, plus 1440 and 375 light with `prefers-reduced-motion: reduce`.

Routes: `/today` first visit with the dialog open, after Esc and reload, failing saves, after [ say hi ], reload without dialog; `GET /starter/welcome` standalone (browser navigation and HX request); regression `/ledger`, `/settings`.

| Route / state | 1440 | 1024 | 375 |
|---------------|------|------|-----|
| /today, dialog open (light, dark) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today, failing save (422), forced 500 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today after [ say hi ], reload | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| GET /starter/welcome | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /ledger, /settings | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light, dark and reduced motion. Duplicate ids were measured after every swap. The provoked failures (the real 422 plus forced 404/409/500) each log Chrome "Failed to load resource" lines (5 per run), excluded as provoked; unprovoked consoleErrors = 0 and requestFailures = 0 in all 8 runs.

Step 3b:
- `#modal-root`, `#starter-welcome`, `#starter-welcome-title` each match exactly 1 element, also after the failing swaps. The only `hx-target` is `#modal-root` (innerHTML); the loader uses `hx-swap="none"`. No `HX-Trigger` is emitted by the dialog.
- Dialog opens as a modal (`:modal`) on first visit, text "Meet Levi.", "[ say hi ]", "hide it". Esc closes it and leaves the marker unset; reload reopens it.
- Failing saves: with a DB trigger aborting the `starter_welcomed` write, the real server answers 422 and the dialog stays open with exactly one visible "▲ Couldn't save that. Try again." for both [ say hi ] and "hide it"; marker stays unset. Forced 404/409/500 on POST /starter/welcome leave the dialog open (not looking saved) and show the global flash ("Something went wrong on our side." on 500, 375 light screenshot).
- [ say hi ]: dialog gone, marker stored as "true", after reload no dialog and no loader.
- GET /starter/welcome standalone: 200, renders the dialog markup (a fragment, so a bare navigation shows it unopened, as designed); HX request 200.
- Reduced motion: dialog animation is `rd-welcome-fade` (fade only), no running art animations in the dialog.
- No `float`, `/ 100`, `* 100`, `set` in `welcome.html` or `pages/today/index.html` (rg). No money on the dialog. The name comes from the service (`Levi`).

Stylesheet transfer on /today (Lighthouse budget 51200 bytes, gzip level 6, the dev server sends uncompressed):
- Not shown: app.bundle.css 197814 raw / 37220 gzip, overrides.css 9297 / 3553, starter-motion.css 10867 / 2363. Total 217978 raw, 43136 gzip (8064 under the budget).
- Shown: adds starter-welcome.css 1311 / 628. Total 219289 raw, 43764 gzip (7436 under the budget). starter-motion.css is already on /today.

## Design deviations
Against `docs/design/goals-starter/pages/today/today--welcome.html` (pages/starter/welcome.html does not exist):
- The app's `rd-dialog` shell (slim band, `rd-dialog--md`) instead of the handoff's `rd-goverlay`/`rd-gdialog`: the issue ACs name `rd-dialog`, and `rd-gdialog` is not in the bundle.
- The close button, Esc and the backdrop close without setting the marker (the handoff close link goes to plain Today): dismissing is not acknowledging, so the dialog returns on the next visit.

Findings:
- None. No layout, overflow, duplicate-id, console or request findings. The failing-save line is inside the dialog; the 404/409/500 flash appears above it.

Screenshots (viewed: 1440 dark dialog open, 375 light forced 500): scratchpad T-GS17b/out, 80 PNGs. The dialog is centred and legible in both themes; at 375 the actions stack with the primary last; the loaf art is crisp.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/today/today--welcome.html
CHECK-UI: FAIL lengths: src/budget_planner/web/static/rd/css/components/starter-welcome.css:29 letter-spacing: 04em
ROUTES: /today[welcome open, Tab order, failing save 422] x 1440/1024/375 x light/dark; handoff today--welcome rendered at 1440/375 light/dark for comparison
FINDINGS:
  - RETURN design-system /today[welcome open] @ all widths, both themes: literal `letter-spacing: -0.04em` on the title; the token exists. Fix: `letter-spacing: var(--letter-spacing-display);` (src/budget_planner/web/static/rd/css/components/starter-welcome.css:29)
  - RETURN UX/handoff /today[welcome open, failing save] @ 375 light+dark: `[ say hi ]` renders 327x22 px (measured; the 1440/1024 button is 48 px tall), a squashed primary below the 44 px touch target and unlike the handoff's full-width lg button. Cause: dialog.css:322 gives `.rd-dialog__body .rd-dialog__actions .rd-btn--primary` `flex: 1` on phones, which collapses its height once starter-welcome.css:42 switches the row to `column-reverse`. Fix in the welcome sheet's mobile block: `.rd-dialog__body .rd-welcome__actions .rd-btn { flex: none; }` (same layer, same specificity, loads later). (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev/out/375-light-open.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev/out/375-dark-error.png; src/budget_planner/web/static/rd/css/components/starter-welcome.css:40-45)
  - RETURN handoff /today[welcome open] @ all: the record's "## Design deviations" says "None found", but the build differs from today--welcome.html in two ways the brief names: (1) app `rd-dialog` shell (slim band, rd-dialog--md, light-theme pale band) instead of rd-goverlay/rd-gdialog; (2) ✕/Esc/backdrop close without the marker, so the dialog returns next visit (handoff ✕ links to plain Today). Both keep the intent (issue #297 AC names rd-dialog; dismiss is not acknowledge) and are accepted on content, but list them with reasons under `## Design deviations` in the record and the PR body.
SUGGESTIONS:
  - Initial focus lands on ✕ (all widths); `autofocus` on `[ say hi ]` would make Enter acknowledge, matching the single primary action.
  - MOTION-SPEC welcome row asks for "one fed flash" after the fade; the card's `.rd-starter--fed` flash exists in starter-motion.css but the dialog art does not get it.
  - Two h2 in one dialog and `aria-labelledby` names the band ("something new in the jar"); labelling by "Meet Levi." (or the band as a p) reads better to screen readers.
  - Dark-theme backdrop leaves the orange hero bright behind the dialog at 1440 (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev/out/1440-dark-open.png); base rd-dialog behaviour, the handoff dims harder. Designer note, not this item.
VERDICT: RETURN
