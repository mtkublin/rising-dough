# Frontend toolchain

Current rules. Why and history: [ADR-0027](../adr/0027-frontend-toolchain-hardening.md) (frozen). Its Tailwind rules (§1) are superseded by ADR-0107 §4: there is no Tailwind, no Node build step for CSS, no `tailwind.css`. Visual regression and handoff comparison: [ui-harness.md](ui-harness.md). The audit skill: `.claude/skills/frontend-visual-audit/SKILL.md` (CLAUDE.md "Frontend validation").

## CSS and Node

- CSS is plain `@layer` CSS bundled by `just css` (`scripts/build_css_bundle.py`) into `static/rd/css/app.bundle.css`; the hook `css-bundle-check` fails a stale bundle (ADR-0107 §4; ADR-0027 §1 superseded).
- `stylelint` lints the rd CSS with `static/rd/.stylelintrc.json` (`stylelint-config-standard` plus project overrides), hook `stylelint-rd`, run as `npx --no-install stylelint` (no remote fetch); the generated bundle is excluded (ADR-0027 §2).
- Node is dev-only and minimal: `package.json` pins exactly `stylelint`, `stylelint-config-standard`, `pixelmatch`, `pngjs`; `package-lock.json` is committed; npm is the package manager. `just install` runs `uv sync` and `npm ci`; `ci.yml` runs `actions/setup-node` and `npm ci`. Playwright comes from the Python `pytest-playwright` package, not npm (ADR-0027 §5).
- Non-goals stand: no JS framework or bundler, no TypeScript, no component framework; HTMX plus Jinja stay the shell; scripts are plain `<script>` tags (ADR-0027 non-goals).

## Templates

- Repeated markup is extracted into one shared template instead of copied per page. Today these are the Jinja files under `templates/fragments/` (dialogs, fields, forms, menus, nav, ...), not the `_partials/` directory ADR-0027 §3 named (the redesign, ADR-0107, replaced it). `djlint` lints them (ADR-0027 §3).
- A template refactor changes no service, router or layering (ADR-0027 §3).

## Visual regression

- The suite is `tests/visual/`, run by `visual.yml` in the digest-pinned Playwright container, Linux only; baselines are regenerated only there (`workflow_dispatch` with `update_baselines`, or `just visual-update`), never on a laptop host. A missing baseline fails in CI. Baseline rules, tolerance (`MAX_DIFF_PIXEL_RATIO = 0.001` in `tests/visual/test_snapshots.py`) and the required `visual-gate`: [ui-harness.md](ui-harness.md) "Visual baselines" (ADR-0027 amendment 2026-11-22).
- `visual.yml` runs on pull requests (path-filtered by a `changes` job), weekly (Mondays) and on dispatch. The always-run `visual-gate` job auto-satisfies when no template, CSS, static JS or visual file changed; it is the required context (ADR-0027 amendment 2026-11-22).
- The container image pin is one value in `visual.yml`, the justfile and `uv.lock` (Playwright version equals the image tag); `tests/architecture/test_visual_image_pin.py` keeps them equal. `scripts/ci/visual_in_container.sh` is the single entry for CI, `just visual` and `just visual-update` (docker required, also on macOS).
- The `visual` marker is excluded from default pytest (`-m "not visual"`).
- `frontend-visual-audit` stays the primary frontend verification; visual regression is a secondary net (ADR-0027 §6).

## Accessibility and performance (advisory)

Workflow `a11y-perf.yml`; both jobs are advisory, never a required check; existing violations become triage tasks and no rule is loosened (ADR-0027 amendment 2026-11-23, T-Q300).

- axe-core sweep: `tests/e2e/test_axe_sweep.py` over every route of the crawl inventory (`test_crawl.PAGES` + `VIEWS`, no second list) at 1440, colour contrast included. `serious` and `critical` fail; `moderate` and `minor` print. axe-core 4.10.3 is vendored at `tests/e2e/vendor/axe.min.js` (no CDN at test time; upgrades are explicit commits); it runs through `page.evaluate` because the app CSP rejects injected inline scripts.
- Lighthouse budgets live in one file, `tests/perf/lighthouserc.json` (median of 3, desktop preset): LCP < 2.5 s, CLS < 0.1, TBT < 200 ms, JS < 300 kB, CSS < 56 kB (transfer size; 57344 B). CSS was raised from 50 kB on 2026-12-14 (#733) and to 56 kB on 2026-12-16 (#338, guide CSS): Caddy's default zstd sends the /today sheets as 53416 B (measured at 1f8336ab) where the gzip bundle is about 39 kB, so `docs/requirements.md` (CSS ≤ 50 kB gzipped) still holds; trim CSS before raising it again. `@lhci/cli` is pinned at 0.15.1 via `npx`; the login reuses the e2e `live_server` fixtures and passes the session cookie.
- The perf job measures through a Caddy front with prod's `encode zstd gzip` (`tests/perf/Caddyfile`); the binary is extracted by `tests/perf/fetch_caddy.sh` from the same digest-pinned image as prod (read from `docker-compose.yml.tpl`, no second pin). Without `PERF_CADDY_BIN` the app is measured bare. The app has no compression middleware: Caddy owns it (ADR-0027 amendment 2026-11-24, T-Q322).
- Redirect-only routes are detected by an un-followed GET (`tests/e2e/redirect_routes.py`, shared) and skipped by name in both checks.
- Both test files skip unless `A11Y_SWEEP=1` / `PERF_LHCI=1` (`A11Y_SWEEP` set on the e2e shards).
- `tests/e2e/vendor/` is excluded from the whitespace and EOF fixers, detect-secrets and (axe only) the size check.
