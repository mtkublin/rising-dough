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

## `rising-dough-goals-starter/`

| Field | Value |
|---|---|
| What | "Rising Dough · goals & starter handoff": savings goals (release 1) and Levi the starter + bakery shelf (release 2). 31 pages × dark and light, components, motion, copy deck, starter and loaf SVGs, tokens, CSS |
| Source canvas | *Rising Dough · Goals & Starter* |
| Brief | [`gamification-brief.md`](gamification-brief.md) |
| Delivered | 2026-11-19 (one drop for both releases, ADR-0129) |
| Vendored | 2026-11-19, copied unchanged from the untracked `data/rising-dough-goals-starter/docs/design/rising-dough-frontend/` (`.DS_Store` dropped) |
| Contents | 95 files, 70 HTML, about 3.1 MB |
| Checksums | [`rising-dough-goals-starter.sha256`](rising-dough-goals-starter.sha256), verify with `cd docs/design/rising-dough-goals-starter && shasum -a 256 -c ../rising-dough-goals-starter.sha256` |
| Entry point | `rising-dough-goals-starter/index.html` (opens from disk, no server); handoff notes are in that page; `MOTION-SPEC.md`, `COPY-DECK.md` |
| Status | Delivered, **not yet accepted**: validator + axe run at T-GS00 (goals pages) and T-GS16 (starter pages) |
| Consumed by | savings goals and starter work (requirements §12, GitHub issues); not built yet |

A standalone site, not an overlay on `rising-dough-frontend/` (ADR-0129): its `css/base.css` mirrors the app chrome so pages stand alone, and the redesign handoff wins where they overlap. `css/guide.css`, the guide pages and `js/app.js` are reference only. Pages link Google Fonts; the app keeps its vendored fonts (ADR-0113).

Check at vendoring: Playwright Chromium opened all 70 HTML files from `file://` with 0 console errors and 0 failed requests; the only requests outside the folder are to `fonts.googleapis.com` / `fonts.gstatic.com`.

**Operator:** after this is merged, delete the untracked copy `data/rising-dough-goals-starter/` from the main checkout.

## `feedback/`

| Field | Value |
|---|---|
| What | Feedback extension of `rising-dough-frontend/`: feedback dialog (bug, feature, where combobox, attach, send states), help menu and phone help sheet, "your reports" list, detail, empty and unreachable states. 19 pages, 74 boards, light and dark |
| Spec | [`specs/feedback.md`](specs/feedback.md) |
| Delivered | 2026-12-10 (T-FB05a, T-FB05b) |
| Checksums | [`feedback.sha256`](feedback.sha256), verify with `cd docs/design/feedback && shasum -a 256 -c ../feedback.sha256` (23 files OK) |
| Status | **Accepted 2026-12-10** (T-FB06), with the findings below |
| Consumed by | feedback dialog and "your reports" (`/settings/feedback`); UI-map mockup names `tests/ui_map/mockup/feedback.py`, checked by `tests/ui_map/test_mockup_feedback.py`; route map `tests/ui_map/mockup_routes.py` |

Acceptance checks, 2026-12-10:

- `just check-handoff docs/design/feedback --render`: 14 of 14 checks PASS (manifest, layout, theme-copies, readme, colours, base-tokens, outside-urls, links, reachable 19 pages, coverage 74 boards, checksums, render, themes, wiring). This is the HTML validator.
- axe-core 4.10.3 (`tests/e2e/vendor/axe.min.js`, Playwright Chromium, reduced motion, 1.2 s settle), all 19 HTML files, light and dark, 1440 and 390 px (76 page runs), WCAG tags wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa: 0 violations on the other 18 files (index and 17 pages). `components.html` has 3 `aria-required-parent` nodes (`li[role=option]` specimens in a `role=presentation` list, inert specimen sheet, not shipped markup), the same in both themes. Default rule set adds `landmark-unique` (moderate, best-practice) on `reports.html`, `reports--empty.html`, `reports--unreachable.html`: the `aria-label="Feedback"` panel repeats the hero's landmark name. Both go to the consuming issues; the package is not edited.
- Without waiting out the dialog open animation, axe reports `color-contrast` on the dialog labels mid-fade; with it settled there are none.
