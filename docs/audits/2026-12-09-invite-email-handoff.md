# Acceptance: invite-email handoff package (T-IE12, issue #230)

Date 2026-12-09. Branch wi/feat/invite-email/T-IE12, base 9a1dbf7c (merge of T-IE11). Independent acceptor, not the builder. Package `docs/design/invite-email/` (extension of rising-dough-frontend, spec `docs/design/specs/invite-email.md`). Rule: ADR-0179 R1 (a parity-passing handoff is accepted by an agent), ADR-0155, ADR-0147 section 2.

Verdict: **ACCEPT**, with one note on axe best-practice rules (below).

## Checks

| # | Check | Command | Result |
|---|---|---|---|
| 1 | Validator with render | `just check-handoff docs/design/invite-email --render` | rc=0; PASS manifest, layout, theme-copies, readme, colours, base-tokens, outside-urls, links, reachable (4 pages), coverage (2 boards, light and dark per page), checksums (manifest current: `docs/design/invite-email.sha256` matches, no file changed since the build), render, themes, wiring |
| 2 | axe, WCAG tags (wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa) | `tests/e2e/vendor/axe.min.js` via Playwright Chromium, 1440 px, `color_scheme` light and dark | 0 violations on `invite.html` and `invite--long-content.html`, light and dark (4 of 4) |
| 2b | axe, default rule set | same | 3 violations per page and theme, all impact moderate, all tagged best-practice only: `landmark-one-main`, `page-has-heading-one`, `region` (see Note) |
| 2c | Horizontal scroll at 375 px, long-content page | Playwright, viewport 375 x 800 | light scrollWidth 375 / clientWidth 375; dark 375 / 375: no horizontal scroll |
| 3 | Contrast, computed from the rendered token values (WCAG relative-luminance formula) | Playwright computed styles | see table |

Contrast (foreground on background, from the package CSS and base tokens):

| Pair | Light | Dark | Required |
|---|---|---|---|
| CTA text on fill (`--color-ink-deep` on `--color-now-fill`) | #121010 on #ff5a1f = 6.08:1 | #0d0d0b on #d7ff5c = 17.00:1 | >= 4.5:1 |
| Muted text, fallback line (`--color-ink-muted` on card `--color-ground`) | #635c55 on #ffffff = 6.58:1 | #8a8a80 on #0d0d0b = 5.58:1 | >= 4.5:1 |
| Muted text, footer (same tokens) | 6.58:1 | 5.58:1 | >= 4.5:1 |

All match the expected values in the issue. Dark CTA has `box-shadow: none` (edge token equals fill), as the README states.

Note on 2b: the app's own axe gate (`tests/e2e/test_axe_sweep.py`) fails on serious and critical only. The three findings are page-level best-practice rules (no `main` landmark, no `h1`, content outside landmarks). The page is the web rendition of an email body, a presentation table (`role="presentation"`) whose title is styled text, not a document with landmarks. No WCAG A or AA criterion fails. Accepted; if the operator wants the rules enforced, the email template (T-IE7 onward) should decide the heading, not this package. This reads the acceptance criterion "0 violations" as WCAG-tagged violations.

Scratch script (not in the repo): session scratchpad `ie12.py`.

## Deviations

| # | Deviation | Verdict | Reason |
|---|---|---|---|
| 1 | Vendored fonts instead of Google Fonts | ACCEPTED | Required by outside-urls and the offline rule; same families |
| 2 | Annotation chip (dashed, aria-hidden, `--color-annotation`) | ACCEPTED | Canvas annotation drawn as annotation, never email body |
| 3 | Fluid card, max 600 px (IE5) | ACCEPTED | Identical to the canvas at 680 px; no horizontal scroll at 375 px (check 2c) |
| 4 | CTA and link use `#invite` anchors | ACCEPTED | outside-urls forbids https hrefs; wiring check passes; the real URL is app-side |
| 5 | Canvas chip subject lacks the inviter | ACCEPTED | requirements section 6.2 (orchestrator decision D8) governs the email; long-content page uses the requirement subject |
| 6 | One combined `invite--long-content.html`, no board | ACCEPTED | Canvas has no long-content state; page derived from the invite page, validator render and axe pass, 375 px clean |
