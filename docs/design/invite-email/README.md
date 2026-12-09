# Rising Dough · Invite email (extension package)

Web rendition of the invite email (subject chip, card, CTA, fallback link, expiry, footer). It extends the base package
`../rising-dough-frontend/` and links its `static/` by relative path; it copies none of it. Open **`index.html`** from disk
(theme switch: system, light, dark); **`components.html`** shows the pieces.

## Source
- Canvas: https://claude.ai/artifact/MKcXcvQK9CjMbiS7LMLFpt (*Rising Dough · Invite email*, boards `Main.dc.html` light and `InviteEmailDark.dc.html` dark, 680 x 780).
- Spec: `docs/design/specs/invite-email.md`; copy from `docs/requirements.md` section 6.2 "Invite email content"; feature #91, task T-IE11 (#229).
- Design system: Rising Dough · Sourdough (`docs/design/system/`). Delivered 2026-12-09.

## What changed
- **New page:** `email/invite` (one markup, both themes from tokens) and the state `email/invite--long-content` (254-character inviter email and a long link, wraps at 375 px).
- **One feature stylesheet:** `static/css/invite.css` (tokens only). No new tokens: every canvas colour maps to a base token (page `--color-panel`, card `--color-ground`, CTA `--color-now-fill` with `--color-ink-deep` text and `--color-now-edge` edge).
- The email itself (T-IE15) uses inline hex values and system font stacks (IE3), a text wordmark (IE4) and a fluid card up to 600 px (IE5); this package is the web-style rendition (T-IE08 section 7).

## Deviations
Numbered like the `[[deviation]]` rows in `handoff.toml`.

1. Fonts: the canvas loads Unbounded and Geist Mono from Google Fonts; the package uses the base package's vendored fonts. Page: `email/invite`.
2. The dashed subject and from chip is canvas annotation; the package draws it as annotation (aria-hidden, dashed, `--color-annotation`). It is never part of the email body. Page: `email/invite`.
3. The card is fluid, `width: 100%; max-width: 600px` (IE5), instead of a fixed 600 px table; at the 680 px board it is the same 600 px. Page: `email/invite`.
4. The CTA and the raw link point to the in-page anchor `#invite`: the check `outside-urls` forbids an https href, so the sample invite URL `https://budget.rising-dough.eu/invite/<token>` is shown as text only. In the email both are that one URL. Page: `email/invite`.
5. The canvas chip shows the subject `You're invited to Rising Dough`; `docs/requirements.md` section 6.2 says `<inviter> invited you to Rising Dough`. `email/invite` keeps the canvas text for parity (the chip is annotation, not email body); `email/invite--long-content` uses the requirement subject. Open question for the designer.
6. `email/invite--long-content` has no board row (`no_board`): the canvas draws no long-content state; the page is derived from `email/invite` (spec states long-inviter and long-link, combined in one page).
7. The CTA edge: the package draws a 1 px inset box-shadow; email clients drop box-shadow, so the email draws the edge as a 1 px padding ring in the edge colour. The pill corners anti-alias a few pixels differently (a 144 px region, 0.05 % of the page); the page's cluster cap is 150 px instead of 52. Page: `email/invite`.

## Not in this package
- The email template, plain-text part and sending (T-IE14, T-IE15, T-IE16); the preview check (T-IE18).
- The base package pages, scripts and fonts: used from `../rising-dough-frontend/`.
- The accept-invite page the CTA leads to: part of the existing app.
