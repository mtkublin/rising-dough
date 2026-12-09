# Invite email — handoff spec

- Canvas: https://claude.ai/artifact/MKcXcvQK9CjMbiS7LMLFpt ("Rising Dough · Invite email"; boards `Main.dc.html` light, `InviteEmailDark.dc.html` dark)
- Design system: Rising Dough — Sourdough (docs/design/system/; canvas https://claude.ai/artifact/Q9n5eDZg4KWdFKCb5WAYWy)
- Package: docs/design/invite-email/ (kind: extension, base: rising-dough-frontend)
- Issue: #228 · feature #91 (decisions IE1-IE5) · Requirements: docs/requirements.md §6.2 "Invite email content" (T-IE09), ADR-0171
- Agreed with the operator: 2026-11-26 (canvas), 2026-12-04 (decisions IE1-IE5)

The canvas wins where this spec and the canvas disagree; the builder records a deviation ([ADR-0155](../../adr/0155-designer-skill-handoff-builder-and-package-template.md) §2).

## Screens and states

| Page (package path) | Artboards (light, dark) | Viewports | Notes |
|---|---|---|---|
| `email/invite` | `Main.dc.html` (light, width 680), `InviteEmailDark.dc.html` (dark, width 680) | 680 board, 375 | One page, two themes (same markup, colours from tokens). A 600 px card on a 680 px board, the subject/from chip above it (annotation). |
| `email/invite--long-inviter` | none (not drawn) | 375 | The inviter is a 254-character email (no name). The subject and body wrap, no horizontal scroll at 375 px. |
| `email/invite--long-link` | none (not drawn) | 375 | The raw fallback link is long; it wraps with `word-break: break-all`, no horizontal scroll at 375 px. |

The package draws the two extra states in addition to the boards; both in light and dark.

## Components

- Wordmark: text `Rising Dough`, no logo image (IE4).
- Card: panel colour on a ground-colour page, rule-colour border.
- CTA: pill, label `[ accept invite ]`, fill `now-fill` with ink text in light, `now` in dark.
- Fallback line and raw link; expiry line; footer.
- Annotation chip: a dashed chip above the card with the subject and from lines. It is canvas annotation: the package page draws it as annotation (dashed, `--color-annotation`), and it is never part of the email body or markup the app renders.

Width is fluid with a maximum of 600 px (IE5; deviation from the canvas's fixed 600 px card). Long content wraps; nothing causes horizontal scroll at 375 px.

## Behaviour (wiring)

| Control | Action |
|---|---|
| CTA `[ accept invite ]` | Opens the sample invite URL `https://budget.rising-dough.eu/invite/<token>` |
| Raw link (fallback line) | Same sample invite URL, as text and link |

No other control. No tracking, no unsubscribe, no image.

## Copy

Copied verbatim from `docs/requirements.md` §6.2 "Invite email content" (T-IE09; operator decisions IE1, IE2). `<inviter>` is the inviting admin's name, or their email when the name is empty, in both subject and body.

- From display name: `Rising Dough` (address per ADR-0171)
- Subject: `<inviter> invited you to Rising Dough` (annotation chip only)
- HTML part, in order:
  1. wordmark `Rising Dough`
  2. heading `You're invited to Rising Dough`
  3. body: `<inviter> invited you to join Rising Dough, a private budgeting app. Accept the invite to choose your name and a password.`
  4. CTA label: `[ accept invite ]`
  5. fallback line: `or paste this link into your browser`, followed by the raw link
  6. expiry line: `This link expires on <D MON YYYY>, 7 days after it was sent.` (sample: `This link expires on 3 DEC 2026, 7 days after it was sent.`)
  7. footer: `Not meant for you? You can ignore this email.`
- The CTA and the fallback link are the same single URL `https://budget.rising-dough.eu/invite/<token>`.
- The expiry date is `expires_at` in `display_timezone`, formatted `%-d %b %Y` and upper-cased (e.g. `3 DEC 2026`); `7 days` comes from `INVITE_LIFETIME` (ADR-0134 §1).
- The plain-text part has the same strings in the same order, the raw link on its own line and no wordmark styling.

## Motion

None.

## Tokens

No new tokens. Every canvas colour maps to an app token (base token changes are not allowed here).

| Canvas colour (light) | Token (light) | Canvas colour (dark) | Token (dark) | Usage |
|---|---|---|---|---|
| `#faf7f3` | `--color-panel` | `#161613` | `--color-panel` | Card background |
| `#fff` | `--color-ground` | `#0d0d0b` | `--color-ground` | Page background |
| `#121010` | `--color-ink` | `#edede6` | `--color-ink` | Heading, body text |
| `#635c55` | `--color-ink-muted` | `#8a8a80` | `--color-ink-muted` | Fallback line, expiry, footer |
| `#ece6de` | `--color-rule` | `#2a2a26` | `--color-rule` | Card border, dividers |
| `#d9d2c8` | `--color-annotation` | `#3a3a34` | `--color-annotation` | Dashed annotation chip |
| `#ff5a1f` | `--color-now-fill` | `#d7ff5c` | `--color-now` | CTA fill |
| `#c9400c` | `--color-now-edge` | (none) | (none; dark has no edge) | CTA edge / link colour on light |

In dark the CTA text uses `--color-ground`. The email itself carries the hex values inline (no CSS variables in email clients); the package maps them to tokens.

## Fonts

- The package page uses the base package's vendored Unbounded 700 (wordmark, heading) and Geist Mono, not Google Fonts.
- The email itself uses system font stacks only, no web fonts (IE3); the package notes that the email renders in system fonts.

## Data the app must provide

Inviter name or email, the invite URL with token, `expires_at` in `display_timezone` (T-IE14/T-IE16).

## Open questions

None.
