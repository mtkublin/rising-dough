# ADR-0183: Feedback Page Snapshots Are Issue Comments, Not a Branch

- **Status**: Accepted 2026-12-11, operator choice (option 2) in session
- **Date**: 2026-12-11
- **Supersedes**: [ADR-0182](0182-feedback-to-github-issues.md) §8 (snapshot storage); everything else in ADR-0182 stays
- **Tasks**: T-FB33 ([#581](https://github.com/mtkublin/rising-dough/issues/581)); reports #578-#580

## Context

ADR-0182 §8 committed the masked page snapshot to an orphan branch `feedback-snapshots`. The GitHub API cannot attach files to an issue, so a branch was the only file store in the repo. It needed the token's Contents write permission and a public branch, and the one-time bootstrap (#570) was never run. The branch does not exist, so every "attach this page" failed with a 404 and no page was ever attached (#578, #579, #580, #581).

## Decision

Replaces ADR-0182 §8. Masking, the caps, the rate limits and the opt-in box stay as in ADR-0182 §7.

1. **The snapshot is posted as issue comments.** The server decodes, sanitizes and masks as before, gzips the masked HTML (fixed header, no timestamp), encodes it as base64 and splits it into parts of at most 60,000 characters including the wrapper (GitHub's limit is 65,536). Each part is one comment: a collapsed `<details><summary>page snapshot (part i/n)</summary>` with a fenced block, and the marker `<!-- rd-snapshot:<report-id> part i/n sha256:<hex of the gzip bytes> -->`. At most 10 parts; over that the page is not attached and the issue says the page was too large.
2. **Order: issue first.** File the issue (page row "no page attached"), post the parts, then edit the body's page row to "attached" with a link to the first comment. If any part fails, the posted parts are deleted and the body keeps "no page attached" plus the existing "page could not be attached" line. The reporter still sees "Sent".
3. **Reading.** `just feedback-view <report-id>` finds the issue by report id, fetches the comments, joins the parts in order, checks the digest, gunzips and serves the page as before.
4. **Purge** is deleting the snapshot comments on the issue (runbook). No history rewrite.
5. **Token scope.** Issues read/write only. No Contents permission, no branch, no bootstrap branch step (labels stay).

## Consequences

- One permission less on the long-lived token, one public branch less, no history to rewrite.
- A snapshot is visible to whoever can read the issue, as the issue text already is.
- Capped at about 450 KB of gzip per report (10 parts); a larger page is not attached.
- Deleting a comment removes it from the issue; GitHub may keep edit history for the issue body only (the body holds no snapshot data).
- If the body edit fails after the parts are posted, the parts are deleted too, so an issue never holds a page while saying "no page attached".
- Costs 2 to 11 extra API calls per attached page, inside the existing rate limits.

## Alternatives considered

- **The branch (ADR-0182 §8).** Rejected: needs Contents write and a public branch, was never bootstrapped, purge rewrites history.
- **Inline in the issue body.** Rejected: one 65,536-character limit, the body is edited by triage, and a large page would crowd the report text.
- **A gist.** Rejected: a second permission and a second store; secret gists are reachable by URL and not tied to the issue.
- **Object storage.** Rejected: an external service and credentials for one opt-in feature; ADR-0182 §1 keeps nothing on the host or outside GitHub.
