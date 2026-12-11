# Runbook — Purge a feedback page snapshot

Remove one attached page snapshot after a reporter asks for it to be removed. Operator-run only (ADR-0182 §8, requirements §17 FB1.3-FB1.4).

## Context

A user can attach a masked copy of the page to a feedback report. The snapshot is gzipped and committed to the orphan branch `feedback-snapshots` as `snapshots/<report-id>.html`, and the GitHub issue links it. The repository is public, so everything on that branch is world-readable as soon as it is pushed. Masking is default-deny (amounts, names and notes are masked), but a reporter may still want the snapshot gone.

Deleting the file in a new commit is not a purge: the old commit stays in history. The purge rewrites the history of `feedback-snapshots` only and force-pushes that one branch. GitHub may still serve cached views and unreachable objects by SHA, so GitHub Support must be asked to purge them too.

Nothing here touches `main`, the app, the host or `data/budget.sqlite`.

To view a report's snapshot before deciding (read-only): `just feedback-view <report-id>` serves it on 127.0.0.1 with the reporter's app-version CSS and a `script-src 'none'` CSP.

## Preconditions

- The request is genuine and the operator has decided to remove the snapshot. Note the request and the decision in the operator's ops notes.
- You are logged in with `gh` as a repo admin (`gh auth status`) on the operator laptop.
- Branch protection does not block force pushes on `feedback-snapshots`. If it does, stop and report to the operator. Do not change repository settings to get past it.
- The branch holds only snapshots and the README. Check with `git ls-remote` that there is no other branch, tag or `refs/pull/*` that holds the file. If there is, stop and ask the operator.

## Procedure

### 1. Find the report id from the issue

The issue body (and the "page could not be attached" line, if the commit failed) carries the snapshot link. The report id is the file name in that link, without `.html`. It is a random id, not a user id or an e-mail.

```sh
REPO=mtkublin/rising-dough
ISSUE=<issue-number>
gh issue view "$ISSUE" --repo "$REPO" --json body -q .body | grep -o 'snapshots/[^)[:space:]"]*\.html'
# Example output: snapshots/<report-id>.html
```

If nothing prints, the snapshot was never attached (the commit failed), so there is no file to purge. If the issue still shows a stale link, remove it in step 4 and stop there.

### 2. Rewrite the branch in a fresh clone

Work in a new empty scratch directory outside the repo. Never run this in a working copy of `main`.

```sh
REPO=mtkublin/rising-dough
URL=https://github.com/$REPO.git
REPORT_ID=<report-id>
WORK=$(mktemp -d)
git clone --single-branch --branch feedback-snapshots "$URL" "$WORK/snap"
cd "$WORK/snap"
OLD_SHA=$(git rev-parse HEAD)
echo "old tip: $OLD_SHA"
git filter-branch --force --prune-empty \
  --index-filter "git rm --cached --ignore-unmatch snapshots/$REPORT_ID.html" \
  -- --all
```

### 3. Force-push only that branch

Use `--force-with-lease` pinned to the old tip, so the push fails if anyone else pushed in the meantime. Name only `feedback-snapshots` in the refspec. Never use `--all`, `--mirror` or `--force` without a lease.

```sh
git push --force-with-lease="refs/heads/feedback-snapshots:$OLD_SHA" \
  origin refs/heads/feedback-snapshots:refs/heads/feedback-snapshots
```

After the push succeeds, clean up the scratch clone (this is the point where the old objects are gone locally):

```sh
git for-each-ref --format='%(refname)' refs/original | xargs -r -n1 git update-ref -d
git reflog expire --expire=now --all
git gc --prune=now
```

### 4. Edit the issue to drop the link

Remove the snapshot line or link for `$REPORT_ID` from the issue body. Keep everything else as the reporter wrote it.

```sh
gh issue view "$ISSUE" --repo "$REPO" --json body -q .body > "$WORK/body.md"
# edit "$WORK/body.md": delete the snapshot link (and nothing else)
gh issue edit "$ISSUE" --repo "$REPO" --body-file "$WORK/body.md"
gh issue comment "$ISSUE" --repo "$REPO" --body "The attached page snapshot was removed at the reporter's request."
```

Do not close the issue as part of the purge. The report stays open for triage unless the operator decides otherwise.

### 5. Ask GitHub Support to purge cached views

The repository is public, so cached views of the old commit can outlive the force push. Open a GitHub Support request (https://support.github.com/) with:

- the repository, `mtkublin/rising-dough`;
- the branch, `feedback-snapshots`, and the path `snapshots/<report-id>.html`;
- the old tip SHA (`$OLD_SHA`) and the issue number, so support can find the commit;
- a request to purge cached views and unreachable objects for that path and SHA.

Record the support ticket number in the operator's ops notes.

## Verification

Verify from a fresh clone, not from the scratch clone used for the rewrite.

```sh
VERIFY=$(mktemp -d)
git clone --single-branch --branch feedback-snapshots "$URL" "$VERIFY/snap"
git -C "$VERIFY/snap" log --all --oneline -- snapshots/$REPORT_ID.html
# Expect: no output. The file is not in any commit of the branch.
git -C "$VERIFY/snap" ls-tree -r --name-only HEAD snapshots/
# Expect: the path is absent; other snapshots are still listed.
```

Check the remote and the API:

```sh
git ls-remote "$URL" refs/heads/feedback-snapshots
# Expect: the tip is no longer $OLD_SHA.
gh api "repos/$REPO/contents/snapshots/$REPORT_ID.html?ref=feedback-snapshots" --silent
# Expect: a 404 failure from gh (the file is not on the branch).
```

Check the issue: `gh issue view "$ISSUE" --repo "$REPO" --json body -q .body | grep -c "$REPORT_ID"` must print `0`.

Once GitHub Support confirms the purge, check the old commit view returns 404:

```sh
curl -s -o /dev/null -w '%{http_code}\n' "https://github.com/$REPO/blob/$OLD_SHA/snapshots/$REPORT_ID.html"
# Expect: 404. Until support confirms, a 200 is expected and the ticket stays open.
```

Delete the scratch directories (`$WORK`, `$VERIFY`) and any other local clone of `feedback-snapshots` that still has the old history.

## Troubleshooting

- **Force push rejected (lease mismatch).** Someone or something pushed to `feedback-snapshots` after the clone. Run `git ls-remote` again, stop and report to the operator. Do not retry with a bare `--force`.
- **Force push rejected by protection.** Stop; the operator changes the setting if it is intended. Do not edit the setting from the runbook.
- **`filter-branch` prints nothing and the file is still in history.** The path is wrong. Re-check the report id from step 1 and that the path is `snapshots/<id>.html` exactly (see `git ls-tree -r --name-only origin/feedback-snapshots` in the clone).
- **Another report's snapshot disappeared.** A wrong id was used. Restore it before the scratch clone's `gc`: push `$OLD_SHA` back with the same `--force-with-lease` form, then redo step 2 with the right id.
- **Old commit still returns 200 after support confirms.** Ask support again with the exact SHA and path; forks are outside this repo's control and must be reported to support as well.

## Rollback

A purge is not reversible once GitHub has served the old commit to anyone. Rollback is possible only before step 3 (nothing pushed) or within the window before the scratch clone is garbage-collected (after step 3 and before the cleanup commands):

```sh
git push --force-with-lease="refs/heads/feedback-snapshots:<current tip>" \
  origin "$OLD_SHA":refs/heads/feedback-snapshots
```

After cleanup, the old history is gone from the scratch clone and only GitHub-side copies remain; restoring a file then means re-attaching it from the reporter's copy, which is outside this runbook.
