# Runbook — Purge a feedback page snapshot

Remove one attached page snapshot after a reporter asks for it to be removed. Operator-run only (snapshot-comments ADR superseding ADR-0182 §8, requirements §17 FB1.3-FB1.4).

## Context

A user can attach a masked copy of the page to a feedback report. The snapshot is gzipped, base64-encoded and posted as 1 to 10 comments on the report's GitHub issue, each a collapsed `<details>` block that starts with the marker `<!-- rd-snapshot:<report-id> part i/n sha256:<hex> -->`. The issue's `page` row links the first comment. The repository may be public, so the comments are readable by anyone who can read the issue. Masking is default-deny (amounts, names and notes are masked), but a reporter may still want the snapshot gone.

The purge is deleting those comments and editing the page row. No branch and no history rewrite are involved. GitHub may keep edit history for the issue body only (the body holds a link, no snapshot data); deleted comments are removed from the issue. Nothing here touches `main`, the app, the host or `data/budget.sqlite`.

To view a report's snapshot before deciding (read-only): `just feedback-view <report-id>` serves it on 127.0.0.1 with the reporter's app-version CSS and a `script-src 'none'` CSP.

## Preconditions

- The request is genuine and the operator has decided to remove the snapshot. Note the request and the decision in the operator's ops notes.
- You are logged in with `gh` as a repo admin (`gh auth status`) on the operator laptop.
- You know the issue number or the report id (the `report id` row of the issue body).

## Procedure

### 1. List the snapshot comments

```sh
REPO=mtkublin/rising-dough
ISSUE=<issue-number>
REPORT_ID=<report-id>
gh api "repos/$REPO/issues/$ISSUE/comments" --paginate \
  --jq ".[] | select(.body | contains(\"rd-snapshot:$REPORT_ID \")) | [.id, .html_url] | @tsv"
```

If nothing prints, the snapshot was never attached (the issue says "page could not be attached" or "no page attached"), so there is nothing to purge.

### 2. Delete each comment

```sh
gh api -X DELETE "repos/$REPO/issues/comments/<comment-id>"
```

Repeat for every id from step 1.

### 3. Edit the issue's page row

Replace the `page` row value with `no page attached` and keep everything else as the reporter wrote it.

```sh
WORK=$(mktemp -d)
gh issue view "$ISSUE" --repo "$REPO" --json body -q .body > "$WORK/body.md"
# edit "$WORK/body.md": the "| page | ... |" row becomes "| page | no page attached |"
gh issue edit "$ISSUE" --repo "$REPO" --body-file "$WORK/body.md"
```

Do not close the issue as part of the purge. The report stays open for triage unless the operator decides otherwise.

## Verification

```sh
gh api "repos/$REPO/issues/$ISSUE/comments" --paginate --jq '.[].body' | grep -c "rd-snapshot:$REPORT_ID "
# Expect: 0
gh issue view "$ISSUE" --repo "$REPO" --json body -q .body | grep -c "issuecomment"
# Expect: 0
```

If the reporter wants proof beyond this: GitHub keeps no copy of a deleted comment on the issue page, but forks, mirrors and anyone who already fetched the issue keep theirs. Ask GitHub Support to purge cached views if needed and note the ticket in the ops notes.

## Troubleshooting

- **`gh api -X DELETE` answers 403 or 404.** The comment id is wrong or your login lacks admin rights. Re-run step 1 and check `gh auth status`.
- **Some parts remain.** The listing is paginated; run step 1 with `--paginate` and delete every id it prints.
- **The issue body still has the link.** Step 3 was skipped; edit the row.

## Rollback

A deleted comment cannot be restored. To re-attach a page, the reporter files a new report with "attach this page" ticked.
