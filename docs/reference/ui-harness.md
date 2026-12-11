# UI harness: from designer handoff to tested app page

How a new designer handoff page becomes a tested app page. Facts only; each has a pointer. Decisions: docs-diet D2, D3 ([plan, deleted](https://github.com/mtkublin/rising-dough/blob/c87d14ae/docs/plans/docs-diet/README.md)), [ADR-0106](../adr/0106-ui-behaviour-test-harness.md) (frozen), [ADR-0147](../adr/0147-handoff-parity-ci-rendered-references-and-data-overlay.md), [ADR-0154](../adr/0154-accepted-ui-screenshots-replace-the-handoff-references.md) (frozen).

## Behaviour harness rules (ADR-0106)

- Behaviour is pinned independently of markup, in four layers: HTTP and HTMX contract tests, the UI map, the generated crawler, journeys (ADR-0106 Decision).
- Every route in `app.routes` has a contract test asserting status, redirect target, `HX-*` headers, CSRF, auth, and the effect on the database and `audit_log`. `tests/contract/test_route_coverage.py` fails on a route without one; exclusions sit in `tests/contract/route_allowlist.py`, one reason each (ADR-0106 §1).
- Contract tests assert no markup beyond documented hook ids; bodies are checked through the UI map (ADR-0106 §1).
- `tests/ui_map/` holds one module per surface with semantic names mapped to locators. Locator order: ARIA role and accessible name, `<label>`, documented `id`, `data-testid` only where those are ambiguous; CSS class selectors are not allowed. Playwright and the server-side HTML adapter (`tests/ui_map/_html.py`) share it (ADR-0106 §2).
- Migrating a surface means changing its UI-map module to the new markup first (red), then the templates (green); no test body changes (ADR-0106 §2).
- `tests/e2e/test_crawl.py` visits every page route on a seeded scratch DB, activates every link, button, `hx-get`, `hx-post`, menu item and dialog trigger (destructive ones only on a per-test fresh DB copy), and asserts: no 4xx/5xx, no console errors, no failed requests, no duplicate ids, no horizontal scroll at 375 and 1440, and that the control did something. The discovered inventory is committed as `tests/e2e/crawl_inventory.json`; a diff there is reviewed as a UI change (ADR-0106 §3).
- Journeys use only UI-map names and run on Chromium in CI; Firefox and WebKit run in `just test-e2e-browsers` and the required `e2e-browsers` job (in `pr-gate`'s `needs`, frontend PRs). The harness never touches `data/budget.sqlite` (ADR-0106 §4, consequences).
- A handoff feature with no app counterpart, and an app feature with no handoff page, are open decisions listed in the parity inventory, each needing a requirement first (ADR-0106 §5).
- An unknown route answers 404 with the HTML error page when `Accept` contains `text/html` and the request is not HTMX; every other caller, and every explicit `detail`, gets the JSON `{"detail": "Not Found"}` (`handle_http_exception` in `web/errors.py`; ADR-0106 amendment 2026-11-25, Q12).
- Visual parity (amendment 2026-11-22) is superseded: the regression reference is the accepted app UI (below, ADR-0154); the handoff data parity, strict tolerance and same-renderer rules live on in "Handoff comparison rules".

## Where handoffs live

- `docs/design/rising-dough-frontend/` is the app UI handoff: `index.html`, `components.html`, `charts/`, `pages/**` (about 90 static pages, overlays under `pages/overlays/`), `static/` (CSS, JS, fonts), `README.md`, `CHANGES-edit-user.md`. Integrity hash: `docs/design/rising-dough-frontend.sha256`.
- `docs/design/rising-dough-goals-starter/` is the goals and starter handoff (copy deck, motion spec, components). Docs-only, no code yet (D3).
- Both are kept as the design source for new work (D2, D3). `.rgignore` hides their `html`, `css`, `js`, `woff2` files from ripgrep; use `rg --no-ignore` to search them. Markdown stays searchable.
- The pre-sourdough handoff (`docs/application_redesign_handoff/`) is deleted; ADR-0107 superseded it.

## Map a handoff page to a route

1. Add `tests/ui_map/mockup/<surface>.py` exposing the same names as `tests/ui_map/<surface>.py`, resolved against the handoff markup. The handoff has fixed sample rows and no row ids, so id-parameterised builders return the sample row (`tests/ui_map/README.md`, "Mockup variants").
2. Add a unit test like `tests/ui_map/test_mockup_today.py`: each name resolves over the static page.
3. Map each app route to its primary handoff page in `tests/ui_map/mockup_routes.py` (`handoff_page`). Paths are relative to `docs/design/rising-dough-frontend/`; extension packages (`../goals-starter/`, `../feedback/`) are the second root, split by `handoff_target`; `{param}` placeholders stay, values are ignored; state-selecting query strings (`?tab=`, `?view=`) are part of the key.
4. Page-to-route mapping used by the visual tests lives in `tests/visual/reference_map.py` (single source; `tests/visual/snapshot_routes.py` imports it).
5. A feature the handoff draws but the app lacks needs a requirement first; one the handoff does not draw goes back to the designer as a change request, not to the operator (ADR-0134, ADR-0106 section 5).

Locators come from `tests/ui_map/locator.py` (no CSS classes). New assertions use the UI map, never raw markup substrings (`tests/architecture/test_no_markup_assertions.py`, allowlist only shrinks).

## E2e journeys: `--target=mockup` vs `--target=app`

- Plugin `tests/e2e/mockup_target.py` adds `--target={app,mockup}` (default `app`), loaded from `tests/e2e/conftest.py`.
- `mockup` serves the handoff on 127.0.0.1 with `stand-in.js` active. `journey.goto("/today")` maps the route to its handoff page through `mockup_routes.py`.
- Journeys call `journey.ui("today")` (or `tests.ui_map.target.surface(name, target)`), so `today.<name>` resolves on either target.
- Run: `uv run pytest --target=mockup tests/e2e/test_today_journey.py` against the handoff, the same file without the flag against the app. Handoff-only flows (for example the promote overlay) skip on `--target=app` with a reason.
- When the redesign lands, the app module takes the mockup definitions and the variant under `tests/ui_map/mockup/` is deleted.
- E2e runs on GitHub (`.github/workflows/e2e.yml`, pinned Playwright container) inside `pr.yml` on every PR (item branches get no runs); local runs are optional (CLAUDE.md).

## Visual baselines

- Since ADR-0154 (done in T-UR65) the regression reference is the accepted app UI, not the handoff: `tests/visual/__snapshots__/<case>.<width>.<theme>.png`, 30 cases (`tests/visual/snapshot_routes.py`) x 1440/1024/375 x light/dark.
- Data: the handoff base seed (`tests/visual/handoff_seed.py`) on the frozen-clock server (`tests/visual/frozen_server.py`, 2026-10-31).
- Baselines are made only by `visual.yml` `workflow_dispatch` with `update_baselines=true` on a work branch (an agent or the orchestrator may dispatch it, [ADR-0179](../adr/0179-fewer-operator-stops-handoffs-baselines-releases.md) §3), in the pinned container, Linux only (ADR-0027). The run uploads the `visual-baselines` artifact and never commits; an agent downloads it and commits the PNGs in a normal PR. No local-host baselines. `just visual` compares in docker; `just visual-update` regenerates.
- The per-PR `visual` job compares each case (tolerance `MAX_DIFF_PIXEL_RATIO = 0.001` in `tests/visual/test_snapshots.py`); `visual-gate` is the required check. Run locally with `-m visual` (default addopts deselect it).
- The handoff-vs-app comparison is retired. Kept as a manual tool for a new designer delivery: `just visual-reference [surface]` renders the overlaid handoff (`tests/visual/handoff.py`, `handoff_overlay.toml`, `overlay.py`) for side-by-side review.
- Baselines become the app's own screenshots only on operator acceptance of the UI, recorded in the operator decisions; before that ADR-0147 stands (ADR-0154 §1, done).
- One per-PR visual job: `visual` (path-filtered by `changes`); no second required visual check is added (ADR-0154 §3, §6). The six-shard `reference` job and the `xfail` table of intended differences are gone (ADR-0154 §4).
- The accepted baselines root `tests/visual/__snapshots__/` is an allowed new root for the old-frontend removal guard (`tests/architecture/test_old_frontend_removed.py`); the `deleted` ledger rows still fail if an old file reappears (ADR-0154 amendment 2026-11-28).
- A deliberate visual change needs a baseline update and the baseline commit in the same PR, so reviewers see the image diff (ADR-0154 consequences).
- Details and history: `tests/visual/README.md`.

## Handoff comparison rules (ADR-0147, frozen; current rules)

Apply to the manual `just visual-reference` render (ADR-0154 retired the per-PR handoff comparison).

- References are rendered in the pinned Playwright container, never on the host; `tests/visual/reference/` is gitignored and a guard fails on a committed PNG (`test_no_committed_reference_png.py`) (ADR-0147 §1).
- Tolerance is two limits: `MAX_DIFF_PIXEL_RATIO = 0.001` and a cluster cap `MAX_DIFF_CLUSTER_PX = 52` (largest 8-connected differing region); a comparison fails on either (`tests/visual/handoff.py`). Changing the cap needs an ADR-0147 amendment; a per-surface exception needs a `derived.md` "Tolerance exceptions" row with the reason and operator sign-off (ADR-0147 §2).
- Handoff values the seed cannot produce are corrected on the handoff side only, as one reasoned row each in `tests/visual/handoff_overlay.toml`; the app's logic is never bent. The vendored handoff stays byte-identical (`docs/design/rising-dough-frontend.sha256`); an overlay row whose `old` value no longer matches fails `test_handoff_overlay.py`. The only structural overlay op is `insert_row` (same parent, text and allowed attributes only) (ADR-0147 §3, amendment 2026-11-26).
- State variants (`--empty`, `--no-matches`, `--long`, `--over-limit`, error states) are named modifiers of the one base seed at 2026-10-31, not separate datasets (ADR-0147 §3).
- Today's keyboard shortcut is `g t` (markup `aria-keyshortcuts`); bulk select ships as delivered (ADR-0147 §5).

## Contract tests

- ADR-0106 and ADR-0152: contract tests under `tests/contract/` pin behaviour (status, headers, body or DB state), not the dialog transport. `tests/contract/routes.md` is regenerated with `uv run python -m tests.contract.routes_md` when routes change.
- Routes or controls changed: also update `tests/e2e/crawl_inventory.json` and `NOT_PAGES` in `tests/e2e/test_crawl.py` (`.claude/skills/orchestrator-mode/brief-common.md`, pre-push checklist).

## Frontend visual audit

Any change to templates, CSS, breakpoints or HTMX swap targets is checked with the `frontend-visual-audit` skill (`.claude/skills/frontend-visual-audit/SKILL.md`) at 1440, 1024 and 375, including the behaviour contract and template-logic step. The record is committed as `docs/audits/<date>-<slug>.md`; guard G31 (`tests/architecture/test_frontend_audit_record.py`) fails a templates/CSS change without it. In an orchestrated run the orchestrator sends a `visual-auditor` into the item worktree (ADR-0150).

## New handoff, in order

1. Drop the handoff under `docs/design/<name>/` with a `.sha256` (new packages follow `docs/design/handoff-template.md`, ADR-0155).
2. Write the requirement and any ADR (CLAUDE.md change policy).
3. Mockup variant, mockup route map, journey on `--target=mockup`.
4. Build the app page; run the same journey on `--target=app`.
5. Visual audit; dispatch `visual.yml` with `update_baselines=true` on the work branch; commit the artifact.
