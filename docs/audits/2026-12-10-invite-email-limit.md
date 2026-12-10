# Frontend audit 2026-12-10: T-IE05 invite email limit and mail-result message

Item T-IE05 (issue #95), branch `wi/feat/invite-email/T-IE05`, audited at `ce6434dc`.
Change: per-admin invite-email limit (10 per hour, 30 per day) and a mail-result message
`p#invite-mail-result[role=status]` in the invite-link dialog (`fragments/forms/invite-link.html`).

Run: `frontend-visual-audit` skill (Playwright via `scripts/audit_frontend.py` DIAGNOSTIC_JS), scratch DBs
under the session scratchpad (never `data/budget.sqlite`), one uvicorn per state. The failed state uses a
dependency override of `get_mail_sender` that raises `MailSendError` (scratch wrapper, no repo change).
Screenshots: `<scratchpad>/shots/<state>__<width>__<theme>.png`, all viewed in the run (dialog open, message
visible, no clipping of the lede or the link except the finding below).

## Routes

`/settings/users` -> "+ invite by email" -> submit (HTMX invite-link dialog `#dlg-invite-link`), resend from a
pending row menu, and the no-JS inline card (plain POST, script-less page).

## Results (five diagnostics per row: horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures)

| State | 1440 light/dark | 1024 light/dark | 375 light/dark | Diagnostics | Message check |
|-------|-----------------|-----------------|----------------|-------------|---------------|
| page `/settings/users` | light | - | - | 0 0 0 0 0 | n/a |
| off (default) | yes/yes | yes/yes | yes/yes | 0 0 0 0 0 | no message; lede "Hand it to <email> yourself (no email is sent)." |
| sent | yes/yes | yes/yes | yes/yes | 0 0 0 0 0 | "Email sent to <email>. Ask them to check spam if it does not arrive." |
| sent, 254-char email | yes/yes | yes/yes | yes/yes | 0 0 0 0 0 | text equal; see finding 1 |
| failed (forced sender) | yes/yes | yes/yes | yes/yes | 0 0 0 0 0 | "Could not send the email. The invite is still valid: copy the link and send it yourself." |
| over limit (11th in an hour) | yes/yes | yes/yes | yes/yes | 0 0 0 0 0 | "You have reached the invite email limit. The invite is still valid: copy the link and send it yourself." |
| over limit, 254-char email | light | light | light | 0 0 0 0 0 | text equal; see finding 1 |
| resend, sent | light | light | light | 0 0 0 0 0 | sent message |
| resend, over limit | light | - | - | 0 0 0 0 0 | limit message |
| no-JS inline card, sent and limit | light | - | light | 0 0 0 0 0 | message in `p#invite-mail-result` (count 1, role status) |

Totals: 42 captures, horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0
(the diagnostics read 0 for the long-email rows too, so they do not detect finding 1).

## Step 3b

- Swap targets: every `hx-target` on the page and in the create dialog is `#modal-root`, count 1 before and after the swap.
- Failing saves: with the create POST forced to 404, 409 and 500 the dialog stays open, shows a visible
  "not found / changed in the meantime / something went wrong" error and no link dialog opens. Ok.
- Template logic: the template diff (`invite-link.html`) adds only `{% if mail_message %}`; no `float`, `/ 100`,
  `* 100`, `set`. The text is built in `web/invites_admin.py::mail_message`; the rendered strings equal it in every state.
- Duplicate ids after the swap: 0. Exactly one `p#invite-mail-result` when a message exists, none when off.
- No money values on these routes.

## Findings

1. Layout, blocking: at 1440 and 375 with a 254-char email the invite-link dialog (bottom sheet) content does not wrap.
   The title `invite link · <email>`, the mail-result message and the unbroken email token are clipped at the
   left edge of the viewport (readable text is cut off). Seen in `invite-sent-long__375__light.png` and
   `invite-limit-long__375__light.png`. Measured (1440 and 375): `#invite-mail-result` has `overflow-wrap: normal`,
   scrollWidth 2142 in a 412 px (327 px at 375) box; the dialog title is 2134 px wide; the link `output` wraps correctly
   (`overflow-wrap: anywhere`). The dialog sits at left -1240 (-1815 at 375), so the text is off screen. The diagnostics do not flag it (dialog is a top-layer element). Fix:
   `overflow-wrap: anywhere` on `.rd-dialog__lede` (message and lede) and the dialog title; the title overflow
   is pre-existing for long emails but the new message shares the cause.
2. Failed state was verified by a forced sender in a scratch app, not in the shipped app (no failing sender is
   reachable until T-IE04); the integration tests cover the same text.

## Re-audit (f19145ff)

Fix under test: `overflow-wrap: anywhere` on `.rd-dialog__title` and `.rd-dialog__lede` (components/dialog.css, bundle regenerated).
Re-run of the long-email (254 chars) states only, on fresh scratch DBs (sent: Noop sender; over limit: 10 invites pre-sent by the admin).

| State | 1440 light/dark | 1024 light/dark | 375 light/dark | horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures |
|-------|-----------------|-----------------|----------------|------|
| sent, 254-char email | yes/yes | yes/yes | yes/yes | 0 / 0 / 0 / 0 / 0 |
| over limit, 254-char email | yes/yes | yes/yes | yes/yes | 0 / 0 / 0 / 0 / 0 |

Wrap check per capture (title, `#invite-mail-result`, `#invite-link-note`, `#invite-link-value`): scrollWidth <= clientWidth and
the box lies inside the viewport. Title 364 px (1440 and 1024) and 279 px (375); message 412 px (327 px at 375), left edge 514 /
306 / 24 px. Message text equals the service string in all 12 captures. Screenshots `<scratchpad>/shots/re-{sent2,limit2}-long__<width>__<theme>.png`;
`re-sent2-long__375__dark.png` viewed: title, message and link wrap fully, nothing clipped.

Result: finding 1 is fixed. No new findings. Audit servers stopped.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (vs origin/feat/invite-email); vs origin/main handoff=docs/design/invite-email,docs/design/specs/invite-email.md (email body only; the admin dialog is not in it)
CHECK-UI: PASS (colours, lengths, tokens; both bases)
ROUTES: /settings/users[create dialog: off, sent, failed, over limit; each with a 254-char email], [resend from row menu: sent, over limit], [row menu open], [no-JS inline card: over limit, failed] x 1440/1024/375 x light/dark
Reviewer run at 255a86df: scratch copies of data/demo.sqlite, three servers (switch off; switch on with the no-op sender; switch on with a sender that raises MailSendError), 71 captures under `<scratchpad>/ui-review/` (session scratchpad, not committed). horizontalScroll, overflowingElements, duplicateIds, console errors and request failures are 0 or false in every capture. One `#invite-mail-result` when a message exists, none when off. Title, lede and message stay inside the dialog at every width (message box 412 px, 327 px at 375; scrollWidth = clientWidth), so the wrap fix holds. Dark theme: lede and message are ink-on-surface, as legible as light. Tab order in the dialog: [ done ] (initial focus), close, then back to [ done ].
FINDINGS:
  - CLOSED at 97bea23c (was RETURN at 255a86df) base-ui/UX /settings/users[failed, over limit, resend over limit] @ 1440/1024/375 light/dark: the message says "copy the link and send it yourself" and requirements §6.2 (docs/requirements.md:387) and the issue #95 AC say "failed and over-limit show the copy-link control", but the link pill has no copy button. The sibling one-time-password dialog has the same `.rd-secret` pill with `[copy]` (fragments/forms/one-time-password.html:11, base handoff overlays/one-time-password.html). The `<output>` cannot be focused (Tab only reaches done and close), so keyboard users cannot copy the link, and at 375 selecting a 3-line URL by touch is awkward. Fix: add `<button type="button" class="rd-btn rd-btn--quiet" data-js="copy-secret">copy</button>` to the pill, as one-time-password does (copy-secret.js is already loaded), and have the HTTP test assert it. (failed__375__light.png, limit__1440__dark.png, resend-limit__375__light.png, nojs-failed__1440__light.png; src/budget_planner/web/templates/fragments/forms/invite-link.html:10-14)
SUGGESTIONS:
  - The result message is the most important line in the failed and limit states but looks the same as the status lede above it, and comes second. Put it first, or use the error tone for failed and limit (taste, not blocking).
  - Pre-existing, not in this diff: a 254-char email in the users table runs past its column and over role, status and the row menu at 1440 and 1024, and under the menu button at 375 (row-menu-open__1440__light.png, failed-long__1024__dark.png, resend-limit__375__light.png; fragments/rows/invite-row.html:4). Open a follow-up issue.
  - The fragment header comment in invite-link.html:1 still lists only invite, invite_link and resent as inputs; add mail_message.
Re-review (5a415389): check-ui PASS against origin/feat/invite-email (colours, lengths, tokens). Fresh scratch DBs (switch off; on with the no-op sender; on with a raising sender), 50 captures under `<scratchpad>/ui-rereview/`; horizontalScroll, overflowingElements, duplicateIds, console errors and request failures 0 in every capture.
  - Copy control: `[copy]` sits inside the `.rd-secret` pill in sent, failed, over-limit (254-char email too) and the no-JS card, at 1440/1024/375 light and dark. Its box (73x44, 17 px from the pill's right edge, quiet tone) matches the one-time-password dialog at every width (sibling-otp__*). Tab order is copy, [ done ], close. Clicking copies the exact link (clipboard = `#invite-link-value`) and the label turns `copied` (failed-copied__1440__light.png). The finding above is closed.
  - Users table, 254-char email: the email wraps inside its column (scrollWidth = clientWidth; role starts 16 px after it at 1440 and 1024), and at 375 it wraps above the row menu with no overlap (users-table-long__*). The earlier pre-existing suggestion is resolved.
  - Sessions table (shares `.rd-session__device`): with a long user agent the device cell reads "Chrome · macOS" and stays inside its column at every width; no regression (sessions-long-ua__*). Passkey rows use the same class (not rendered: no passkey on the scratch DB).
  - Still open, not blocking: suggestion 1 (message order and tone). New: `copied` widens the button by 16 px and reflows the link one line (the sibling does the same).
VERDICT: PASS

## Re-audit (97bea23c)

Delta: copy button (`data-js="copy-secret"`) inside the invite-link `.rd-secret` box; `overflow-wrap: anywhere` on `.rd-session__device`.
Scratch DBs; the merged T-IE04 mail settings were given dummy values and the sender was overridden (no-op, or failing for the failed state), so no network call was made.

| Check | Where | Result |
|-------|-------|--------|
| Invite dialog with copy button: off, sent, failed, over limit | 1440/1024/375, light and dark (24 captures) | button inside the secret box and inside the viewport; Tab reaches it; click turns the label to "copied"; clipboard text equals the link; message text as in the first audit; diagnostics 0 / 0 / 0 / 0 / 0 on every capture |
| Users table with a 254-char pending invite | 1440/1024/375, light and dark | email cell `overflow-wrap: anywhere`, scrollWidth = clientWidth (501, 310, 209 px); cells do not overlap (role, status, menu cells start after the email cell; stacked at 375); diagnostics 0 / 0 / 0 / 0 / 0 |
| Sessions table `/settings/security` | 1440 and 375, light and dark | device cell scrollWidth = clientWidth (558, 127 px), layout unchanged; diagnostics 0 / 0 / 0 / 0 / 0 |

Console errors 0 and request failures 0 on all 34 captures; no duplicate ids. Screenshots `<scratchpad>/shots/re2-*.png`
(`re2-users-table__375__dark.png` viewed: the long email wraps in its own cell, role, status and menu stay clear).
Result: no findings. Audit servers stopped.
