# Frontend audit 2026-12-11: T-FB34 page snapshots keep the app stylesheets

Item T-FB34 (#585), branch `wi/fix/snapshot-css/T-FB34`, audited at tip 6d8e50dc (base `fix/snapshot-css` = main 9842dff1).
Change: `static/rd/js/feedback-snapshot.js` turns same-origin absolute URLs (as `url_for` renders them, `http://host/static/...?v=...`) into paths
before the keep check, so the stored snapshot keeps the app's `<link rel="stylesheet">` tags; `scripts/feedback/view.py` adds the two app
stylesheets to snapshots filed before the fix. No template or CSS change; the page itself renders the same.

## Method
Scratch copy of `data/demo.sqlite` (migrated, user 1 given a password), uvicorn on a free port with `BUDGET_FEEDBACK_ENABLED=true` and the
test `FileSink` (`tests/feedback_sink.py`) swapped in as `app.state.feedback_sink`, the same way `tests/e2e/conftest.py` does. Chromium via
Playwright, the skill's DIAGNOSTIC (overflow check skips scroll containers), theme by `rd-theme` in localStorage plus `color_scheme`.
Per route x width x theme: page idle, feedback dialog open (filled, "attach this page" ticked), then `[ send ]` (201) and the toast.
The diagnostics below are the sum over those three states.

## Audit result
| route | width | theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures | send |
|-------|-------|-------|---|---|---|---|---|-----|
| /today | 1440 | light | 0 | 0 | 0 | 0 | 0 | 201 |
| /ledger | 1440 | light | 0 | 0 | 0 | 0 | 0 | 201 |
| /today | 1024 | light | 0 | 0 | 0 | 0 | 0 | 201 |
| /ledger | 1024 | light | 0 | 0 | 0 | 0 | 0 | 201 |
| /today | 375 | light | 0 | 0 | 0 | 0 | 0 | 201 |
| /ledger | 375 | light | 0 | 0 | 0 | 0 | 0 | 201 |
| /today | 1440 | dark | 0 | 0 | 0 | 0 | 0 | 201 |
| /ledger | 1440 | dark | 0 | 0 | 0 | 0 | 0 | 201 |
| /today | 1024 | dark | 0 | 0 | 0 | 0 | 0 | 201 |
| /ledger | 1024 | dark | 0 | 0 | 0 | 0 | 0 | 201 |
| /today | 375 | dark | 0 | 0 | 0 | 0 | 0 | 201 |
| /ledger | 375 | dark | 0 | 0 | 0 | 0 | 0 | 201 |

Broken images 0 everywhere. The page's stylesheet hrefs are absolute (`http://127.0.0.1:<port>/static/rd/css/app.bundle.css?v=dev`,
`.../static/rd/app/overrides.css?v=dev`), the case the fix targets.
Note: a first pass sent 12 reports in under a minute; the dark half answered 429 (the 5 per minute per-user limit, ADR-0182) with its console
line. Expected behaviour, not a finding; the dark half was re-run after clearing the scratch DB's `feedback:` rate rows.

## Behaviour check (stored snapshots)
All 12 snapshots joined from the sink's comments with `view.join_parts` (digest checked): each holds exactly
`<link rel="stylesheet" href="/static/rd/css/app.bundle.css">` and `<link rel="stylesheet" href="/static/rd/app/overrides.css">`, no `<link>`
outside `/static/`, no `127.0.0.1` anywhere in the page, and `view.with_stylesheets` leaves them unchanged (they already carry links).
Titles, names and amounts are masked (`xxxxx · xxxxxx xxxxx`, `000.00`, `−00.00 xxx`).

Viewer render: snapshots 1, 2 (light /today, /ledger) and 7, 8 (dark) written with `with_stylesheets`, static extracted with
`view.extract_static("HEAD")`, served by `view.make_server` (its CSP), screenshotted at 1440 and 375. Both stylesheets load, body font stack
is the app's Geist Mono stack, background is the captured theme (light `rgb(255,255,255)`, dark `rgb(13,13,11)` from the kept `data-theme`), no
horizontal scroll. Layout, hero, cards, chips, pills, bottom nav match the app screenshot of the same route; every amount and name is masked.
Requests the viewer blocks (not from this change): the two woff2 fonts and `icons/sprite.svg` (the CSP `sandbox` gives the page an opaque
origin, so font CORS loads and external `<use>` fail; console "Unsafe attempt to load URL ...sprite.svg"). Fidelity gaps: see Suggestions.

## Step 3b
No template change; no arithmetic, money or HTMX target touched. The only state-changing form is the feedback send: its 201 path shows the
"Sent. Thanks for the report." toast at every width and theme; its 429 path showed the console status above (the failure outcomes of the
dialog are covered by the existing e2e journeys). Scratch data only; `data/budget.sqlite` untouched.

## Screenshots
/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb34/shots/
(`<theme>_<width>_<route>_{idle,dialog-attach,sent}.png`, viewer `viewer_<n>_<theme>_<width>.png`). Viewed: light 1440 /today idle,
light 1024 /today dialog with attach ticked, dark 375 /ledger dialog and sent toast, viewer 1 light 1440 and viewer 8 dark 375.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS (base fix/snapshot-css, tip 6d8e50dc; colours, lengths, tokens PASS; no HINT lines)
ROUTES: /today[idle, feedback dialog + attach, sent], /ledger[idle, feedback dialog + attach, sent] x 1440/1024/375 x light/dark; viewer render of 4 stored snapshots x 1440 light / 375 dark
EVIDENCE: 36 captures, all five diagnostics 0; 12/12 stored snapshots keep both app stylesheets as `/static/` paths and no other link; the viewer shows the snapshot in the app's styles and theme with amounts and names masked (viewer_1_light_1440.png, viewer_8_dark_375.png). The app pages and the dialog render as on the base (JS-only change in the capture path, no visible new design, no handoff needed).
FINDINGS:
  - none
SUGGESTIONS:
  - Viewer fidelity (operator tool, pre-existing, now visible because styles load): `domain/snapshot.py:81` BOOLEAN_ATTRS lacks `popover`, so every row menu (`upcoming-row.html:48`) renders inline and covers the amount column and promote buttons (viewer_1_light_1440.png); `aria-pressed`/`aria-checked` are not in VERBATIM_ATTRS (`snapshot.py:101`), so the active segmented option is lost ("30 days" not filled); `data-color` is masked like other `data-*`, so category chips lose their colour. Candidate follow-up item.
  - Viewer CSP `sandbox` (`scripts/feedback/view.py:34`) blocks the self-hosted fonts and the icon sprite; adding `allow-same-origin` to the sandbox (scripts stay blocked by `script-src 'none'`) or an `Access-Control-Allow-Origin` header would restore them.
VERDICT: PASS

## T-FB35 addendum

Snapshot-only change (sanitizer + viewer CSP); no full UI audit per the operator. The two SUGGESTIONS above are fixed: `popover`, `aria-pressed`, `aria-checked` and allow-listed `data-color` survive `sanitize`/`mask` (mirrored in `feedback-snapshot.js`), and the viewer CSP ends `sandbox allow-same-origin` (scripts stay off: no `allow-scripts`, `script-src 'none'`).

- Real snapshot `KOPuiuqIIJnnb5wq` (#584, v3.6.3, captured before the fix) through `view.prepare` + `view.make_server`, Playwright at 1440: app fonts `Unbounded` and `Geist Mono` load, 12 `<use>` icons, 0 failed requests, 0 console errors. Menus are still open there because the attributes were stripped at capture: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/T-FB35/old-584.png`.
- Fresh markup through `mask()`: popover closed (0 open of 1), selected segmented option filled, `coral`/`teal` chips coloured, an off-list `c-ff00ff` colour dropped, 0 failed requests: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/T-FB35/fresh-1440.png`.
- Tests: `tests/unit/domain/test_snapshot.py`, `tests/unit/scripts/test_feedback_view.py` (exact CSP string): 122 passed.
