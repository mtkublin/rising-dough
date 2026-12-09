# Audit: invite email preview and visual check (T-IE18, issue #236)

Date 2026-12-09. Branch wi/feat/invite-email/T-IE18, base 97b43d41. Tool: `just mail-preview --check` (`scripts/mail_preview.py`). Renderer under test: `adapters/mail/render.py` with `invite.html.jinja`. Reference: `docs/design/invite-email/pages/email/invite.html` (accepted in `2026-12-09-invite-email-handoff.md`).

Verdict on the preview tool: works; **parity FAIL** on the 680 px boards, light and dark, because of the template's 32 px side padding (see Findings). Everything else passes.

## Method

- Sample: inviter `owner@example.test`, link `https://rising-dough.example.test/invite/k3Td9xQ2mV7rLw8p`, expiry 3 DEC 2026, 7 days (the package page sample).
- Chromium (Playwright, check_handoff raster flags), device scale 1, reduced motion. The email file is opened as `file://`; the package page the same.
- The package page gets a preview-only style: font-family of the email's system stacks, the canvas annotation chip hidden, `html, body` background = `--color-panel`, `min-height` 0. Nothing is injected into the email.
- Comparison: `tests/visual/handoff.py` via `scripts/ci/check_handoff.py` (`parity_problem`): at most 0.10 % of pixels differ (no `ratio` deviation is set for this page) and the largest differing region at most 52 px.

## Results

| Check | Width | Theme | Result |
|---|---|---|---|
| Parity vs package | 680 | light | FAIL, 3.9217 % differs (limit 0.10 %) |
| Parity vs package | 680 | dark | FAIL, 3.9015 % differs (limit 0.10 %) |
| Network requests / console errors | 680 | light, dark | PASS, none (no external resource loaded) |
| Horizontal scroll | 375 | light, dark | PASS, overflow 0 px |
| Horizontal scroll | 600 | light, dark | PASS, overflow 0 px |
| No-`<style>` variant (head styles stripped) | 375 | light | PASS, CTA text `[ accept invite ]` and the raw link visible |

Screenshots (not committed; written to `build/mail-preview/`): `email.<theme>.png`, `package.<theme>.png`.

## Findings

1. **Side padding.** The template cells use `padding: ... 32px`; the package card uses 40 px, 20 px below 680 px (`invite.css`). The text column starts 8 px further left in the email, which re-wraps the body paragraph (3 lines either way, other breaks) and shifts every row: 3.9 % of the pixels. Not within tolerance. The package is the accepted design; the template needs 40 px side padding on a 600 px card (and 20 px under 680 px, which an email needs a media query or a fluid card for; the `<style>` block is stripped by some clients, so the narrow case has to degrade well, and it does: no horizontal scroll at 375 px, no-style variant intact).
2. **Residual after the padding.** A scratch run with the package's padding forced to 32 px (probe, not committed) gives 0.1822 % light and 0.1652 % dark: above the 0.10 % limit but about 20x smaller. What is left is the CTA (the email's 46 px line plus a 1 px border against the package's 48 px line height and inset shadow) and sub-pixel text position. A `[[deviation]]` ratio of 0.25 % would cover it, or the template's CTA metrics can be matched; the orchestrator decides.
3. Dark mode: the email's `prefers-color-scheme` block restyles page, card, text, rule and CTA; `email.dark.png` matches the package colours (page #161613, card #0d0d0b, CTA #d7ff5c).

## Not covered

Real inboxes (Gmail, Outlook, WP.pl, Onet.pl, Interia.pl, client dark-mode inversion): operator steps of T-IE06, see the runbook "Preview" section.

## Update T-IE21 (issue #553): template matched to the package

Date 2026-12-10. The template now uses the package's 40 px side padding (inline; 20 px under 680 px via the `<style>` media block, class `ie-px`) and builds the CTA as a 1 px padding ring in the edge colour around a 46 px-line fill pill (side padding 27 px plus the ring), so the box is as high and as wide as the package's. Box-shadow is not used.

`just mail-preview --check` rc=0 at 680 px:

| Check | Theme | Result |
|---|---|---|
| Parity vs package | light | PASS, 0.0462 % differs (limit 0.10 %), cluster 144 px |
| Parity vs package | dark | PASS, 0.0158 % differs (limit 0.10 %), cluster 13 px |
| Scroll 375 and 600, clean, no-style | both | PASS |

The pill corner anti-aliasing differs from the package's inset shadow in a 144 px region (light), above the 52 px default cap. That is package deviation 7 (`cluster = 150`); the ratio stays at the default 0.10 %. `just check-handoff docs/design/invite-email --render` rc=0, `.sha256` regenerated.
