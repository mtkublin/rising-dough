# Invite email: deliverability and release

Moved out of ADR-0171 §9 and §11 (ADR-0156 §7: checklists live in `reference/`). Decision: [ADR-0171](../../adr/0171-invite-email-via-scaleway-tem-essential.md).

## Deliverability

- **Authentication and alignment**: SPF, DKIM signed for `rising-dough.eu` and DMARC (ADR-0171 §4), so the From domain matches the signing domain. Gmail and Outlook junk or reject unauthenticated mail.
- **One domain family**: the From domain (`rising-dough.eu`) and the only link (`https://budget.rising-dough.eu/invite/<token>`) share the registrable domain. No link shorteners, no click-tracking redirects (TEM tracking stays off), no images, no attachments.
- **Personal, expected content**: the copy (subject, body, expiry line, footer) is specified in `docs/requirements.md` §6.2 "Invite email content"; it names the inviter, says what the app is in one sentence, gives the link and its 7-day expiry, and says to ignore the email if it is unexpected. Short, no marketing words, no all-caps, no exclamation runs. Same text in the plain and HTML parts.
- **Low steady volume**: the per-admin limit (ADR-0171 §8) prevents bursts; recipients expect the email because an admin they know sent it.
- **Shared IP pool accepted**: Essential sends from Scaleway's shared pool, whose reputation we do not control. A dedicated IP (Scale plan, €80) would be worse at our volume (a cold IP with almost no traffic has no reputation).
- **Young domain accepted**: `rising-dough.eu` was bought 2026-11-04; reputation builds with clean sends.
- **Test before enabling**: a mail-tester.com score of at least 9/10 and an inbox (not spam) landing at Gmail, Outlook.com, WP.pl, Onet.pl and Interia.pl (the Polish providers tend to be strict and are likely for stage-1 users) before the release that turns the switch on is called done (T-IE06).
- **Monitoring**: the TEM dashboard (bounces, complaints, blocklisted recipients) after each send batch; DMARC aggregate reports (`rua=`) to a mailbox or a free DMARC report service once one is chosen (T-IE07). The policy only tightens to `p=quarantine` after 30 days with no SPF or DKIM failures in those reports.
- **First-contact habit**: the "invite sent" message tells the admin to ask the invitee to check spam and mark the first email "not spam" (T-IE05).
- **Not done**: BIMI (needs a paid VMC certificate), List-Unsubscribe (bulk-mail rule, not transactional invites), Google Postmaster Tools (shows nothing at our volume).

## Release

Prod goes through the normal pipeline (ADR-0099). The operator applies the bootstrap stack, adds the secret, releases, then sends one invite to their own address as the smoke test (T-IE06). Drills keep the no-op adapter.

**Configuration.** Terraform renders `BUDGET_INVITE_EMAIL_ENABLED`, `BUDGET_MAIL_TEM_SECRET_KEY`, `BUDGET_MAIL_TEM_PROJECT_ID` and `BUDGET_MAIL_FROM` (`noreply@rising-dough.eu`, no Reply-To) into the instance env only on prod and only when the prod mail key is set; drill, dev and test render none of them and keep the no-op sender.

## Preview

A local preview renders the real invite email (the production renderer, a fixed sample) and checks it in Chromium against the accepted design package `docs/design/invite-email/`. No paid tool.

- `just mail-preview [OUT]` writes `invite.txt`, `invite.html` and a multipart `invite.eml` (text part, then HTML part) to `OUT` (default `build/mail-preview/`). Open `invite.eml` in a mail client to see both parts.
- `just mail-preview --check` also screenshots `invite.html` at 680 px in light and emulated dark and compares each with `pages/email/invite.html` of the package at the same width and theme (pixel ratio and largest cluster, as in `just check-handoff --parity`; the package's `[[deviation]]` ratio applies when set). The package page is rendered with a preview-only style that swaps its vendored fonts for the email's system stacks, hides the canvas annotation chip, sets `html, body` background to the panel colour and `min-height` to 0 (four preview-only tweaks); nothing is injected into the email. It fails on any network request, console error, horizontal scroll at 375 and 600 px, and when the variant without `<style>` blocks (Gmail-like clients) hides the CTA text or the raw link. Exit 1 on any failure; screenshots land in `OUT`.
- Run it on every change to `adapters/mail/templates/` or to the package. It needs Chromium; take the heavy lock in an orchestrated run.

The real-inbox checks of T-IE06 ran on #555 (closed): mail-tester.com 10/10 with no deductions, Gmail and WP.pl inbox, Gmail light and dark fine, accept link works (Outlook.com, Onet.pl and Interia.pl waived by the operator).

## First prod apply

The first release that carries `module.mail` (v3.5.0) failed three times before it went green. Attempt 1 already converged the host to v3.5.0 (the instance metadata change applied before the mail error); later attempts changed only mail resources. Recovery, then "Re-run failed jobs" and approve:

- **403 "No active offer subscription"**: subscribe the Transactional Email offer (Essential) in the prod project in the console. Do not add a domain there.
- **409 "Domain already exists"**: the console created the domain. Delete the console-created domain, then re-run.
- **"domain validation did not complete in 300 seconds"**: the console auto-config wrote a second `<project_id>._domainkey` TXT. Delete the TXT that does not match the TEM domain's DKIM key. Terraform owns every mail record (ADR-0171 amendment 2026-12-10). The validation wait is 900 seconds (#556).
