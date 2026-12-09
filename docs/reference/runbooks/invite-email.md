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
