# ADR-0182: User Feedback Goes Straight to GitHub Issues; Nothing Is Stored on the Host

- **Status**: Accepted 2026-12-11, operator go in session ('Accept it'); §8 superseded by [ADR-0183](0183-feedback-snapshots-as-issue-comments.md); §4 and §6 amended by [ADR-0184](0184-feedback-triage-and-report-status-mirror.md)
- **Date**: 2026-12-10
- **Relates to**: [ADR-0021](0021-functional-style-no-oop.md), [ADR-0072](0072-auth-rate-limit-sqlite-fixed-window.md), [ADR-0099](0099-release-and-environment-policy.md), [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md) (§4-§7)
- **Tasks**: T-FB02 ([#239](https://github.com/mtkublin/rising-dough/issues/239)), plan [#224](https://github.com/mtkublin/rising-dough/issues/224)

## Context

Users send a bug report or feature request from any page and see its status in Settings > feedback. Sending text, and optionally a copy of the page, to an external service (possibly a public repo) is an infra and security-model decision. The app is local-first and holds financial data, so the design must keep report data off the host and keep amounts, names and notes out of a public repository. Operator decisions FB1-FB12 (2026-12-04) and the masking decision of 2026-12-10 are binding.

## Decision

1. **Reports are GitHub issues in this repo; nothing is stored on the host.** No report table, no snapshot store, no queue, no outbox. If GitHub is down or the token is bad, the request fails, the client shows "could not send" and keeps the draft in the browser. There is no server-side retry.
2. **Port.** `FeedbackSink` is a Protocol in `domain/ports.py`. Adapters: a GitHub adapter and a no-op default, chosen by a settings switch (`BUDGET_FEEDBACK_ENABLED`). Network only through the injected port (ADR-0021); services and routers never import the adapter.
3. **Token.** A fine-grained personal access token owned by the operator, scoped to this repo only, with issues and contents write. It lives in the `prod` environment secrets with a `ci_environments.toml` entry; `key-expiry.yml` tracks its expiry. The reporter-marker key `FEEDBACK_MARKER_KEY` is a separate server secret.
4. **Categorisation.** Native issue types Bug and Feature; labels `user-report`, `area:<key>` (every location key is registered; shipped ones are shown; `settings.feedback` is added) and `needs-triage`. No parent issues, no Projects. `needs-triage` is exempt from the DoR (issues carrying it are not subject to `check_issue.py`).
5. **Reporter identity.** The issue carries an HMAC marker (HMAC-SHA256 of the user id with `FEEDBACK_MARKER_KEY`), never an e-mail or user id. "Your reports" searches by marker. The key is never rotated except on compromise (rotation orphans every earlier report from its reporter).
6. **Status mapping and cache.** "Your reports" maps the native issue status and open/closed state (closed as not planned shows as won't do). Search results are cached in memory for 3 minutes per reporter, and a just-sent report is added to that cache. Owner comments prefixed `user-note:` are shown to the reporter. No admin inbox in the app.
7. **Opt-in page snapshot, masked default-deny.** The "attach this page" box is unticked by default. The snapshot is masked before it leaves the browser and again on the server, so a forgotten mark never leaks:
   - every text node, and the `value`, `placeholder`, `title`, `aria-label`, `alt` and `data-*` attributes, get letters replaced by `x` and digits by `0`; spaces, punctuation and signs are kept (layout and sign stay visible, content does not);
   - a keep list (`nav`, `button`, `label`, `.rd-tab`, `.rd-unit`, `.rd-bake__label`, `[data-snapshot-keep]`) keeps fixed-copy words readable but still masks digits; headings, `p` and `__title`/`__note` elements never inherit it (masked unless marked `data-snapshot-keep`), and `[data-snapshot-mask]` opts an element out when it renders user data; digits in link paths are masked except `/static/` assets, and letter-like symbols are masked like letters;
   - scripts, CSRF tokens, nonces and password or hidden values are dropped.
   Size: raw cap 2 MB before gzip (the largest page today is 1.05 MB raw, 41 KB gzip). `POST /feedback` body limit is 600 KiB. Rate limit 5/min and 30/day per user.
8. **Snapshot storage.** Snapshots are sent gzipped (base64 in the form), decoded with a 2 MB raw cap, sanitized and masked on the server, and committed as plain HTML to `snapshots/<report-id>.html` on the orphan branch `feedback-snapshots`; no workflow runs on that branch (no CI trigger). The snapshot is committed first so the issue body can link it; if the commit fails the issue is filed without the link and gets a "page could not be attached" line. Purge on request is a history rewrite of that branch (runbook).
9. **Public-data notice.** `FEEDBACK_REPO_PUBLIC` (default true) drives a muted hint (not a warning banner) under the description saying the text is public, with the snapshot masking described next to the checkbox.
10. **Build info.** The app version is passed as a build arg and recorded in the issue; `just feedback-view` shows a snapshot locally.

## Consequences

- No report data at rest on the host, so nothing to back up, encrypt or purge there. The cost is a hard dependency on GitHub at send time and a draft kept only in the browser.
- Even if the repo is public, a snapshot shows page structure and sign but no words in data cells and no amounts. Masking is lossy by design: a reporter must describe the problem in text; layout bugs are visible, data bugs are not.
- Two masking passes (client and server) must stay in step; the server pass is the one that is trusted.
- One more long-lived secret (the PAT) and one more server secret (the marker key). A leaked PAT can write issues and contents on this repo only.
- Reports are visible to anyone who can see the repo; purge of a snapshot rewrites branch history.
- A quiet search cache means a status change shows up to 3 minutes late.

## Alternatives considered

- **Store reports in a table and sync to GitHub.** Rejected: data at rest on the host, queue and retry code, and a second source of truth.
- **Private repo only.** Rejected as the sole control: repo visibility may change; the masking holds either way.
- **Masking by user toggle (user chooses what to hide).** Rejected: depends on each user remembering; one miss leaks.
- **Mark private elements only (opt-out masking).** Rejected: a forgotten mark leaks; default-deny is safe by construction.
- **No masking, plain sanitising (scripts and tokens only).** Rejected: amounts, names and notes would reach a possibly public repo.
- **Screenshots.** Rejected (FB2): pixels cannot be masked reliably.
- **Reporter identity by e-mail or user id.** Rejected: personal data in a public issue. A keyed hash cannot be reversed or correlated without the server key.
- **Admin inbox in the app.** Rejected (FB7): GitHub is the inbox.
