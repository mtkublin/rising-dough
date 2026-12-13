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
CHECK-UI: PASS (re-run at dc52107c; HINT new-component .rd-welcome, new-template welcome.html, both covered by the handoff)
ROUTES: /today[welcome open, Tab order, failing save 422] x 1440/1024/375 x light/dark; handoff today--welcome rendered at 1440/375 light/dark for comparison
FINDINGS:
  - closed (dc52107c): title letter-spacing now var(--letter-spacing-display), computed -1.28px at 32px (starter-welcome.css:29).
  - closed (dc52107c): [ say hi ] at 375 is 327x48 light and dark (was 327x22), full width, primary above "hide it" as in the handoff; 1440/1024 unchanged at 142x48 (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev2/out/375-light-open.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev2/out/375-dark-open.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev2/out/375-light-error.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev2/out/1440-light-open.png).
  - closed (dc52107c): "## Design deviations" lists the rd-dialog shell and the close-without-marker behaviour, each with a reason; both keep the handoff's intent and are accepted.
  - Earlier suggestions applied: focus opens on [ say hi ] (autofocus, all widths), aria-labelledby points at "Meet Levi.". Tab order: Close, hide it, [ say hi ], focus stays in the dialog. The 422 error line is visible in the error colour in both themes.
SUGGESTIONS:
  - MOTION-SPEC welcome row asks for "one fed flash" after the fade; the card's `.rd-starter--fed` flash exists in starter-motion.css but the dialog art does not get it.
  - The band title is still an h2 next to the "Meet Levi." h2; a p for the band would give the dialog one heading.
  - Dark-theme backdrop leaves the orange hero bright behind the dialog at 1440 (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev2/out/1440-dark-open.png); base rd-dialog behaviour, the handoff dims harder. Designer note, not this item.
VERDICT: PASS
