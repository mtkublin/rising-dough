# Design handoffs

Designer deliveries, vendored **byte-identical** so tests and agents can reference them at a fixed revision (ADR-0106 §5, ADR-0107 §1). Do not edit files in a handoff folder; record deviations in the issue or PR that consumes it. Since ADR-0154 the accepted app UI, not the handoff, is the visual reference for the shipped redesign. A new delivery replaces the folder in its own commit, with a new checksum manifest.

Packages made from the repo ([ADR-0155](../adr/0155-designer-skill-handoff-builder-and-package-template.md)) follow [`handoff-template.md`](handoff-template.md), are built by the `handoff-builder` agent from a canvas and a spec (`specs/`), and are regenerated whole, never hand-edited: byte-identical to the builder's last passing `just check-handoff` run, with a new checksum manifest. The two packages below predate the template and stay as delivered. The design system is [`system/`](system/README.md); scope proposals are change requests in [`requests/`](requests/README.md).

Pre-commit fixers (`trailing-whitespace`, `end-of-file-fixer`, `mixed-line-ending`) and `djlint` exclude `docs/design/`. `detect-secrets` still scans it.

## `rising-dough-frontend/`

| Field | Value |
|---|---|
| What | "Rising Dough · Sourdough redesign" static frontend: every page, overlay and state, components, chart examples, CSS, JS, fonts, icons |
| Source canvases | *Rising Dough · Sourdough redesign* (dark page + light page); *Rising Dough Frontend Handoff Spec* |
| Delivered | 2026-11-21 (updated package answering change request T-UT06; first delivery 2026-11-14); same day a delta package for ST17, Edit user (`CHANGES-edit-user.md`) |
| Vendored | 2026-11-16, T-UT01, copied unchanged from the untracked `data/rising-dough-frontend/`; re-vendored 2026-11-21 (T-UT06-HANDOFF) unchanged from `data/rising-dough-frontend.zip`, which answers change request T-UT06 (see its README, "What changed in this update") |
| Contents | 173 files, 114 HTML, about 3.4 MB (re-vendor: 15 files added, 85 changed, 1 removed: `pages/overlays/edit-user.html`; edit-user delta: `pages/overlays/edit-user.html` and `CHANGES-edit-user.md` added, 13 files changed) |
| Checksums | [`rising-dough-frontend.sha256`](rising-dough-frontend.sha256), verify with `cd docs/design/rising-dough-frontend && shasum -a 256 -c ../rising-dough-frontend.sha256` |
| Entry point | `rising-dough-frontend/index.html` (opens from disk, no server); handoff notes in `rising-dough-frontend/README.md` |
| Consumed by | the shipped app UI (`src/budget_planner/web/static/rd/`), the mockup target of the UI harness and the manual `just visual-reference` render ([ui-harness.md](../reference/ui-harness.md)), the design system (`just design-system`) |

Check at vendoring: Playwright Chromium opened all 99 HTML files from `file://` with 0 console errors, 0 failed requests and 0 requests outside the folder.

**Operator:** after this is merged, delete the untracked copy `data/rising-dough-frontend/` from the main checkout. This folder is the only copy to use from now on.

## `goals-starter/`

| Field | Value |
|---|---|
| What | Goals and starter extension of `rising-dough-frontend/`: Plan > goals (list, detail, dialogs, menus), accounts with allocations, Today with Levi and the goals card, starter drawer, welcome, milestone toast, Preferences, bakery shelf. 41 pages, 172 boards, light and dark, plus `components.html`, `COPY-DECK.md`, `MOTION-SPEC.md` |
| Source canvas | *Rising Dough · Goals & Starter*, https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg, accepted version `1797018415-8412` |
| Spec | [`specs/goals-starter.md`](specs/goals-starter.md), brief [`gamification-brief.md`](gamification-brief.md) |
| Delivered | 2026-12-11 (T-GS32 to T-GS34), references 2026-12-12 (T-GS35) |
| Contents | `handoff.toml`, `README.md` (what changed, deviations), `index.html`, `components.html`, `COPY-DECK.md`, `MOTION-SPEC.md`, `pages/`, `static/` |
| Checksums | [`goals-starter.sha256`](goals-starter.sha256), verify with `cd docs/design/goals-starter && shasum -a 256 -c ../goals-starter.sha256` |
| Acceptance | **Accepted (goals release) 2026-12-12** (T-GS00a): `just check-handoff docs/design/goals-starter --render --parity <refs> --canvas <canvas>` 16 PASS / 0 FAIL, 172 boards within parity tolerance (this is the HTML validator); axe-core 4.10.3 (`tests/e2e/vendor/axe.min.js`, Playwright Chromium) over the 31 goals-release pages (goals, accounts, `today--afford-goals`, `today--no-goals`, `today--starter-hidden`) at 1440 and 390 px, light and dark: 124 scans. Findings: `label` on `#e-kind` and `scrollable-region-focusable` on `.rd-scroll` were fixed in the package by T-GS35 (attribute only, parity unchanged); `color-contrast` of the dark `rd-muted` unit in the selected option of `goals/allocate` stays as drawn, the app must meet AA ([request](requests/2026-12-12-goals-acceptance.md)) |
| Deviations | (1) The goals release ships without Levi: its Today layout is `today--starter-hidden`. (2) The afford-warning figure and copy follow G1.10 (ADR-0129 section 6): X in `it would dip into X set aside for goals.` is the amount minus the total free balance of asset accounts in base currency, not the handoff's cash-after-planned-payments figure; shipped in the afford output on Today (T-GS08b), with `This is more than your free balance:` in place of `Over the budget by …, and` when the amount still fits the budget. (3) The allocation-history edit dialog is drawn in slice 2 (`goals/allocation-edit`, `goals/allocation-edit--error`; T-GS30, request 2026-12-11), so nothing is missing there. (4) `show_starter` is rendered by the server, not a client setting: the package's `preferences.js` stand-in toggles the switch for the mockup only, and the app renders `today--starter-hidden` versus the starter layouts from the stored preference. (5) The check-in undo pages are named `checkin-undo` and `checkin-undo--earlier` (not `today--...`), per #594 (T-GS37); the starter pages of `settings/` are `preferences` and `preferences--starter-off`, the drawer is `starter/drawer` |
| Acceptance (starter) | **Accepted (starter release) 2026-12-12** (T-GS16): `just check-handoff docs/design/goals-starter --render --parity <refs> --canvas <canvas>` (canvas version `1797066752-e0bc`, run under reduced motion) 16 PASS / 0 FAIL, 180 boards within the strict 0.1 % parity, no widened-tolerance `[[deviation]]` row (this is the HTML validator, `components.html` included); axe-core 4.10.3 (`tests/e2e/vendor/axe.min.js`, Playwright Chromium, `file://` with `?theme=`, WCAG 2.0 to 2.2 A/AA plus best-practice rules) over the 10 `today/` pages, `starter/drawer`, both `settings/` pages and `components.html` (14 files) at 1440 and 390 px, light and dark, with and without `prefers-reduced-motion: reduce`: 112 scans, 0 serious or critical on any starter page other than the listed `target-size` finding. Findings, none changed in the package (acceptance only): `target-size` (serious, WCAG 2.2 SC 2.5.8) on the inline link `all 4 →` of the Today goals card, drawn by the canvas, the app gives it a 24 px target; `aria-allowed-role` (minor) on `aside role=dialog` of `starter/drawer`, the app uses a `dialog` or `div`; `components.html` specimens (inert, `data-handoff-inert="specimen"`): `aria-dialog-name`, `aria-valid-attr-value`, `label`, `label-title-only`, `select-name`, `color-contrast` (dark `rd-muted` in the selected option, as accepted for the goals release) and `scrollable-region-focusable`, the app templates label every control and name every dialog |
| Consumed by | goals and starter UI (requirements §12, issue #163); UI-map route map `tests/ui_map/mockup_routes.py` (`GOALS_ROOT`) |

Replaces the standalone drop of 2026-11-19 (ADR-0129), deleted in T-GS35.

## `feedback/`

| Field | Value |
|---|---|
| What | Feedback extension of `rising-dough-frontend/`: feedback dialog (bug, feature, where combobox, attach, send states), help menu and phone help sheet, "your reports" list, detail, empty and unreachable states. 19 pages, 74 boards, light and dark |
| Spec | [`specs/feedback.md`](specs/feedback.md) |
| Delivered | 2026-12-10 (T-FB05a, T-FB05b) |
| Checksums | [`feedback.sha256`](feedback.sha256), verify with `cd docs/design/feedback && shasum -a 256 -c ../feedback.sha256` (23 files OK) |
| Status | **Accepted 2026-12-10** (T-FB06) |
| Consumed by | feedback dialog and "your reports" (`/settings/feedback`); UI-map mockup names `tests/ui_map/mockup/feedback.py`, checked by `tests/ui_map/test_mockup_feedback.py`; route map `tests/ui_map/mockup_routes.py` |

Acceptance checks, 2026-12-10:

- `just check-handoff docs/design/feedback --render`: 14 of 14 checks PASS (manifest, layout, theme-copies, readme, colours, base-tokens, outside-urls, links, reachable 19 pages, coverage 74 boards, checksums, render, themes, wiring). This is the HTML validator.
- axe-core 4.10.3 (`tests/e2e/vendor/axe.min.js`, Playwright Chromium, reduced motion, 1.2 s settle), all 19 HTML files, light and dark, 1440 and 390 px (76 page runs): 0 violations with the WCAG tags (wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa) and 0 with the default rule set.

## `guide/`

| Field | Value |
|---|---|
| What | Guide extension of `rising-dough-frontend/` and `goals-starter/`: the 12-step guided setup (steps 1 to 12 with their do, dialog and done states), welcome and Levi entry points, spotlight and state boards, error and variant states, page tours (accounts, Ledger, Plan, goals, Today), the Today re-offer notice and the help menu rows. 83 HTML files (81 pages, `index.html`, `components.html`), 264 boards, light and dark, plus `CONTRACT.md`, `COPY-DECK.md`, `MOTION-SPEC.md` |
| Source canvases | *Rising Dough · Guide*, https://claude.ai/artifact/KU63LRxEj9i8APcWTh6Cmb (base boards); the tours and changes canvas, https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3 (steps 1, 3, 4, 5, 7, 8, 9, 12 and the page tours) |
| Spec | [`specs/guide.md`](specs/guide.md), tours and changes [`specs/guide-tours.md`](specs/guide-tours.md) |
| Delivered | 2026-12-14 to 2026-12-16 (T-UG04a to T-UG04f, #324 to #329, parity #739 to #743) |
| Contents | `handoff.toml`, `README.md` (what changed, deviations), `index.html`, `components.html`, `CONTRACT.md`, `COPY-DECK.md`, `MOTION-SPEC.md`, `pages/`, `static/` |
| Checksums | [`guide.sha256`](guide.sha256), verify with `cd docs/design/guide && shasum -a 256 -c ../guide.sha256` |
| Status | **Accepted 2026-12-16** (T-UG05, #330, run 390): `just check-handoff docs/design/guide --render --parity <refs> --canvas <canvas>` exit 0, every check PASS, 264 boards within the strict 0.1 % parity (no `ratio`, `cluster` or tolerance row; refs rendered offline from the two canvases above); HTML validator = the same check on every page and `components.html` (precedent T-FB06, T-GS16); axe-core 4.10.3 (`tests/e2e/vendor/axe.min.js`, Playwright Chromium, reduced motion, `file://` with `?theme=`, WCAG 2.0 to 2.2 A/AA plus best-practice rules) over all 83 HTML files at 1440 and 375 px, light and dark: 332 scans, 0 serious or critical (fixed in the package at acceptance, parity unchanged: `target-size` of the inline `all N →` links and of two table buttons under the tour card, `aria-allowed-attr` on the Levi option links of step 1, `aria-prohibited-attr` on the shelf loaves, `scrollable-region-focusable` on the narrow budget tables) |
| Deviations | 17 numbered in [`guide/README.md`](guide/README.md), none widens a tolerance: the boards `guide-01-done` (four boards) and the pages `12-finish`, `12-finish-plain` draw the password task that UG2 retired, so they have no board (#744); `Main`, `PartHeader` and the replaced base boards have no page; `help-menu-guide--menu` follows 3.8.1 header D; `10-forecast-tour` keeps the board's simplified chart line; `tour-starter-drawer` keeps the board's empty Levi box; the goals-starter dialogs a tour points at stay in that package |
| Consumed by | `plan:guide` (requirements §10.2, issue #225); the shipped guide UI and its tour boards (G37/G38) |
