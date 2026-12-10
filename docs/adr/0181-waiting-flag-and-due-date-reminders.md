# ADR-0181: Waiting Flag and Due-Date Email Reminders

- **Status**: Proposed
- **Date**: 2026-12-10
- **Amends**: [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md) (issue taxonomy: one more flag)
- **Relates to**: [ADR-0100](0100-least-privilege-ci-credentials.md), [ADR-0104](0104-iam-in-local-bootstrap-no-iammanager-for-ci.md), [ADR-0132](0132-ci-environments-split-by-data-sensitivity.md), [ADR-0171](0171-invite-email-via-scaleway-tem-essential.md)
- **Tasks**: T-MT61 ([#563](https://github.com/mtkublin/rising-dough/issues/563)), T-MT61b ([#564](https://github.com/mtkublin/rising-dough/issues/564))

## Context

Some tasks wait on calendar time or a release, not on another issue: DMARC `p=quarantine` 30 days after invite email went live (#97), the starter tuning review one month after its release (#185), and dead config removed after the next release (#562). Once their blocker issue closed they passed the DoR and could be moved to Todo and dispatched too early. Nothing told the operator when they became due, and GitHub notifications are too many to rely on.

## Decision

1. **Flag `waiting`.** It goes on any issue that waits on a date or an event. The issue carries one line: `Not before: YYYY-MM-DD`, `Not before: next release after vX.Y.Z`, or `Waits for: <event>` (no timer; a person replaces it with a date once the event happens). `scripts/issues/check_issue.py` fails the DoR without a valid line and refuses the move to Todo and to In progress while the flag is on.
2. **Timer.** `.github/workflows/due-dates.yml` runs daily (and on dispatch). `scripts/issues/due_dates.py` removes the flag from every issue that is due, comments once on it, and mails the operator one list. On Mondays it also mails a digest of every issue still waiting. The mail goes first: if sending fails, the flags stay and the next run retries.
3. **Mail channel: Scaleway TEM**, through the app's outbound-mail owner (`ScalewayTemMailSender`), from `noreply@rising-dough.eu`. A separate send-only IAM application `budget-planner-notify` (TEM send, prod project only) is declared in the bootstrap stack. Its key lives in a new GitHub environment `notify`, which has no reviewers (a schedule must not wait), deployment branches `main` only, and is referenced only by `due-dates.yml`. The recipient is the secret `NOTIFY_TO`, so it stays out of the public repo and the logs. `key-expiry.yml` already watches every org key's expiry.

## Consequences

- Calendar-gated work is visible (label filter) and cannot be dispatched early. The checker enforces this, not a convention.
- One more long-lived send key. If it leaks, mail can be sent as `rising-dough.eu` until it is revoked. Its blast radius equals the invite key's, and revoking it does not touch invite email.
- The `notify` environment must exist with its branch policy before the workflow reaches `main` (GitHub creates a referenced environment unprotected). This is T-MT61b.
- Alternatives rejected: GitHub @mentions (lost in the notification flood); Google Calendar events (manual per task, no dates for event-gated work); reusing `MAIL_SCW_SECRET_KEY` (it lives in the gated `prod` environment, so every daily run would wait for approval).
