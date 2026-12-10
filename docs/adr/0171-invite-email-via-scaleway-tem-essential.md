# ADR-0171: Invite Email Through Scaleway TEM (Essential Plan, HTTPS API)

- **Status**: Accepted (operator decision 2026-12-09: sender `noreply@`, no Reply-To; T-IE01b #521). Amended 2026-12-09 (T-IE02b #514): §5 permission sets narrowed to TEM domain access (`TransactionalEmailDomainFullAccess` for `ci_prod`, `TransactionalEmailDomainReadOnly` for `ci_plan`) and API send only (`TransactionalEmailEmailApiCreate`) for the mail identity. Amended 2026-12-09 (T-IE08 #226): email rendering decisions (templates in `adapters/mail/`, renderer port, email-safe HTML, system font stacks). Amended 2026-12-10 (T-MT59 #559): first prod apply prerequisites and DNS ownership (operator subscribes TEM in the prod project before the first release carrying `module.mail`; Terraform owns every mail record)
- **Date**: 2026-11-26
- **Amends**: [ADR-0134](historical/0134-redesign-scope-decisions-from-the-designer-change-request.md) section 1 (the switch may be turned on in prod once this plan lands; the 2026-11-25 NO-GO on `ui/sourdough` is superseded)
- **Relates to**: [ADR-0021](0021-functional-style-no-oop.md) (port and adapter), [ADR-0035](0035-v3-infrastructure-as-code-terraform.md), [ADR-0088](0088-dns-zone-not-owned-by-env-state.md) (zone ownership), [ADR-0096](0096-terraform-state-bootstrap-stack.md), [ADR-0099](0099-release-and-environment-policy.md), [ADR-0100](0100-least-privilege-ci-credentials.md), [ADR-0101](0101-drill-environment-is-tailnet-only.md), [ADR-0104](0104-iam-in-local-bootstrap-no-iammanager-for-ci.md), [ADR-0111](0111-terraform-declared-host-state.md), [ADR-0148](historical/0148-redesign-backend-preconditions-released-first.md)
- **Plan**: [https://github.com/mtkublin/rising-dough/issues/91](https://github.com/mtkublin/rising-dough/issues/91), tasks T-IE01..T-IE07

## Context

ADR-0134 section 1 put the invite email behind a switch (`BUDGET_INVITE_EMAIL_ENABLED`, default off) and asked for a cost check first (T-UR18). The precondition release (ADR-0148, T-UR31) shipped the `MailSender` port, `MailMessage` (redacted repr), `MailSendError`, the no-op adapter and the invite service call after commit. On 2026-11-25 the operator said NO-GO for v1 and admins copy the link by hand. On 2026-11-26 the operator asked for the real email after all, on the cheapest option.

Cost check (2026-11-26, Scaleway public catalog; table in issue #91): TEM Essential is €0.25 per 1,000 emails with 300 free per month, default quota 10,000 per month, no plan fee; DNS records, IAM and the secret cost €0. Expected use is a few invites a month, so the cost is **€0 per month**. The worst case under the default quota is (10,000 - 300) x €0.00025 = **€2.43 per month**. TEM runs only in `fr-par` (no `pl-waw` SKU in the catalog); that is still in the EU.

Scaleway Instances block outbound SMTP (ports 25, 465, 587, 2465) until the account passes identity verification and the security group enables SMTP. Identity verification is done (operator, 2026-12-09); SMTP would still need a security-group change and a mail library, while the HTTPS API needs neither. The HTTPS API on port 443 is not blocked: the security group already has `outbound_default_policy = "accept"` (ADR-0145 section 7 relies on the same path).

Polish providers were looked at (EmailLabs and MessageFlow by Vercom, Poznań). They add a vendor, an account and a secret outside Terraform, and have no Terraform provider. Their free tiers could not be confirmed. TEM costs the same (€0), reuses the Scaleway provider, IAM, billing and DNS module, and keeps data in the EU.

## Decision

1. **Provider and plan.** Scaleway Transactional Email, **Essential plan**, region `fr-par`. Terraform never creates a plan subscription, so the project stays on Essential. A move to Scale (€80) needs a new ADR.
2. **Transport: HTTPS API, not SMTP.** `POST https://api.scaleway.com/transactional-email/v1alpha1/regions/fr-par/emails` with `X-Auth-Token`. No security-group change, no SMTP unblock, no mail library.
3. **Sending domain.** The apex `rising-dough.eu` (registered at Scaleway, zone in the prod project, no existing SPF, DMARC or MX records on 2026-11-26). From: `Rising Dough <noreply@rising-dough.eu>` (any local part works: TEM verifies the domain, not the address). `noreply@` has no inbox (no MX for receiving) and the message sets no Reply-To, so replies are not received by anyone (operator decision 2026-12-09). The message is multipart: a plain-text part and a simple HTML part with the same content (`MailMessage` gains an optional `html`).
4. **DNS, prod only.** A new Terraform module `modules/mail` (prod env only, `managed_zone = true`; the drill never touches the prod zone, ADR-0088, ADR-0101) creates:
   - `scaleway_tem_domain` (`accept_tos = true`, region `fr-par`, prod project) and `scaleway_tem_domain_validation`;
   - `scaleway_domain_record` TXT records from the domain's exported attributes: SPF on the apex (`v=spf1 include:_spf.tem.scaleway.com -all`), DKIM at `<project_id>._domainkey`, DMARC at `_dmarc` starting with `p=none`; plus the MX record TEM exports for bounce handling, if the provider exports one.
   - DMARC moves to `p=quarantine` after 30 days of clean TEM reports (T-IE07).
5. **IAM (bootstrap stack, operator applies, ADR-0096, ADR-0104).**
   - `ci_prod` gains the TEM full-access permission set on the prod project, so the prod env stack can manage the TEM domain.
   - A new identity `budget-planner-prod-mail` holds only the send permission set on the prod project (least privilege: it cannot read logs, manage domains or touch storage). Its secret key goes to the GitHub `prod` environment as `MAIL_SCW_SECRET_KEY`. Exact permission-set names are checked against `scw iam permission-set list` during T-IE02.
6. **Secret path (same pattern as `SETUP_TOKEN_HASH`, ADR-0134 amendment 2026-11-25).** `MAIL_SCW_SECRET_KEY` is declared in `tests/architecture/ci_environments.toml` (prod only) and mapped in `scripts/ci/tf_env.py` to the sensitive Terraform variable `mail_secret_key` (default empty). The compose template renders `BUDGET_MAIL_TEM_SECRET_KEY`, `BUDGET_MAIL_TEM_PROJECT_ID`, `BUDGET_MAIL_FROM` and `BUDGET_INVITE_EMAIL_ENABLED=true` **only when the key is non-empty**. Empty key: the switch stays off and the no-op adapter runs (drill, dev, test).
7. **App.**
   - New adapter `adapters/mail/scaleway_tem.py`: one httpx call (httpx is already a dependency), timeout 10 s, no in-request retry. Any transport error or non-2xx answer raises `MailSendError`; the existing service behaviour stands (the invite stays valid, the admin sees that the email failed and can copy the link). The adapter never logs the recipient, subject, body or key; it logs the TEM message id and status.
   - Settings: `mail_tem_secret_key` (secret type), `mail_tem_project_id`, `mail_tem_region` (default `fr-par`), `mail_from`. Startup fails if `invite_email_enabled` is on and the key, project id or sender is missing.
   - The adapter is chosen at the edge (app factory): TEM when the switch is on, `NoopMailSender` otherwise. The canonical "Outbound mail" row in CLAUDE.md and `canonical_modules.toml` names the new adapter.
8. **Abuse and cost guard.** Invite emails are limited per admin through `services/rate_limit.py` (create and resend both count). Over the limit the invite is still created or renewed and the email is skipped; the admin is told to copy the link. The TEM monthly quota (10,000) is the backstop, capping the bill at about €2.43. The numbers are config, see Config consequences.
9. **Deliverability and release.** The levers we own (authentication and alignment, one domain family, personal short content, low volume, the pre-enable inbox test, monitoring) and the release steps are in [`reference/runbooks/invite-email.md`](../reference/runbooks/invite-email.md). Prod goes through the normal pipeline (ADR-0099); drills keep the no-op adapter.
10. **Scope.** Invite emails only: see `requirements.md` §6.2.

## Config consequences

When the change is implemented, the invite limits get a comment naming this ADR at their definition (`services/rate_limit.py`, T-IE05): 10 invite emails per admin per hour and 30 per day; over the limit the email is skipped and the invite stays valid. The values are tunable without a new ADR.

## Consequences

- Admins no longer need to pass the invite link by hand; the copy-link flow stays as the fallback when the email fails or the limit is hit.
- One more prod secret and one more IAM identity; both live in the bootstrap stack and the GitHub `prod` environment like the existing ones.
- Invite emails (recipient address, subject, body with a 7-day link) pass through Scaleway TEM in `fr-par` and stay in TEM's logs for its retention period. Scaleway TEM is listed as a place user data passes through in `docs/reference/runbooks/data-inventory.md` (T-IE04).
- Expected infra cost €0 per month; hard worst case about €2.43 per month at the default quota.
- Implementation reuses the invite pages, the users router and the `SETUP_TOKEN_HASH` secret plumbing that shipped with the redesign (PR #54).

## Amendment 2026-12-09 (T-IE08, email rendering; IE3, IE4, IE5 are operator decisions of 2026-12-04)

The ADR said "plain text plus a simple HTML part, no images". The designer canvas fixes how the email looks ([https://claude.ai/artifact/MKcXcvQK9CjMbiS7LMLFpt](https://claude.ai/artifact/MKcXcvQK9CjMbiS7LMLFpt): `Main.dc.html` light, `InviteEmailDark.dc.html` dark, 680x780). Email HTML cannot follow the web rules (no CSS custom properties, no external CSS, inline styles, tables), and the handoff template ([ADR-0155](0155-designer-skill-handoff-builder-and-package-template.md), `docs/design/handoff-template.md`) assumes web pages. The choices below are cross-cutting and costly to reverse. They agree with the 2026-12-09 decisions above: sender `noreply@`, no Reply-To, so `MailMessage` gains `html` and no `reply_to`.

1. **Templates live in `src/budget_planner/adapters/mail/templates/`** (`invite.html.jinja`, `invite.txt.jinja`). They are not pages and use no HTMX, so G9, G31 and G33 do not apply; the email-safety test (T-IE17) does. Rejected: templates under `web/templates/` (they would pull the email into page guards and the web theme).
2. **Rendering at the edge.** The service builds a pure `InviteMailContent`; an injected `InviteMailRenderer` port (Jinja adapter `adapters/mail/render.py`, [ADR-0021](0021-functional-style-no-oop.md)) returns `RenderedMail(subject, text, html)`. `MailMessage` gains `html`. Rejected: rendering inside the service (template I/O in a pure layer) and a `reply_to` field (no Reply-To, see the 2026-12-09 decision above).
3. **Email-safe HTML.** One fluid single-column table (`width:100%; max-width:600px`), inline styles, `role="presentation"`. Colour literals are allowed only in `invite.html.jinja`, and each must equal a value in `src/budget_planner/web/static/rd/css/tokens.css` (drift test). No `<img>`, `<link>`, `<script>`, `@import` or `url(`. No web fonts and no brand font names, system stacks only (IE3): heading `system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif` bold, body `ui-monospace, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace`. The logo is the text wordmark: no image, no CID, nothing hosted (IE4). Width is fluid, max 600 px (IE5). Rejected: a hosted logo (blocked by default in many clients and ties the email to a live host), web fonts from the app host (blocked by most clients, leak opens), a fixed 600 px table (breaks on narrow screens).
4. **Dark mode.** Light inline styles by default; `<meta name="color-scheme" content="light dark">`, `<meta name="supported-color-schemes" content="light dark">` and an `@media (prefers-color-scheme: dark)` block that switches classes to the dark board's values. Clients without support show light or their own inversion (accepted; both CTA pairs are at least 4.5:1). Rejected: light only (ignores the reader's setting).
5. **CTA is a table-cell button** (bulletproof link). Outlook desktop's square corners and missing inset edge are accepted. Rejected: a VML button (Outlook-only markup that is hard to test and maintain).
6. **The plain-text part carries the same strings in the same order** as the HTML part. Rejected: a separately worded text part (the two drift).
7. **Handoff exception.** The email package (`docs/design/invite-email/`) is a web-style rendition under the normal template (vendored fonts, tokens). The Jinja email is the converted form, compared with the package by the preview check (T-IE18) with the package's fonts overridden to the email's system stacks. Rejected: requiring the package itself to be email HTML (it would break the template's "tokens only" rule).

**Canonical modules.** A new row "Invite email rendering", owned by `adapters/mail/render.py`, is registered in `tests/architecture/canonical_modules.toml` by T-IE14.

## Amendment 2026-12-10 (T-MT59, first prod apply)

The first release carrying `module.mail` (v3.5.0, release run 48502661656) failed three times before it went green. The causes are operator prerequisites and DNS ownership, not design changes. The decisions above stand.

1. **TEM subscription is an operator prerequisite.** The prod project must have a Scaleway Transactional Email offer subscription (Essential plan, subscribed in the console) before a release carrying `module.mail` runs. Terraform still never creates a plan subscription (§1). Do not add a domain in the console during the subscription.
2. **Terraform owns every mail record in the zone.** SPF, DKIM, DMARC and the MX blackhole record are written by `module.mail` (#557). The console domain auto-config is not used: it wrote a second `<project_id>._domainkey` TXT and an MX record that Terraform does not manage.
3. **Validation timeout.** The wait for TEM domain validation is 900 seconds (#556), not 300.
4. **Release preflight.** A read-only preflight checks the TEM prerequisites before the apply (#558).

The recovery steps for each failure are in [`reference/runbooks/invite-email.md`](../reference/runbooks/invite-email.md) ("First prod apply").
