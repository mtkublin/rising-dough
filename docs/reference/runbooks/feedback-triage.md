# Runbook — Triage user feedback

Turn user reports into work and keep the reporter's status honest (ADR-0184, requirements §17 FB1.5).

## Context

A report is an issue labelled `user-report`, `area:<location>` and `needs-triage`, in Backlog; the reporter sees "received". It is never a work item: the work lives in a Task, Feature or Bug carrying a line `Reports: #n`. The `feedback-sync` job in `issues.yml` then mirrors that work onto the report:

| Linked work | Report | Reporter sees |
|---|---|---|
| none | Backlog | received |
| open, none started | Todo | planned |
| any open one In progress or In review | In progress | in progress |
| all closed, one completed | closed completed | done |
| all closed not planned | closed not planned | won't do |

Never remove from a report: `user-report`, `area:*`, the `rd-reporter` marker or the field table ("Your reports" reads them). The repo may be public, so notes and work items are public. To see the page a report attached: `just feedback-view <report-id>`.

## Procedure

1. **Inbox.** `just feedback-inbox` (`--all` includes closed reports). Untriaged reports show as `TRIAGE`.
2. **Decide.**
   - Small fix: a Task under #186 (`plan:maintenance`).
   - Mobile layout: a Task under #466 (`plan:mobile-ui`).
   - New design: also add `needs-design`.
   - Bigger idea: an `ideation` Feature with one `track:*` label. Two ideas in one report become two Features.
   - Already covered: link the existing issue.
   - Won't do: step 5.
3. **New work item.** Write the issue-form body to a file, then:
   ```sh
   just feedback-spawn 615 --type Task --title "T-MT74 ..." --body-file body.md --parent 186 --label plan:maintenance
   ```
   This creates the item, sets its type and parent, and adds `Reports:`. A Task without an area label gets the report's view area (`area:ledger.planned` gives `area:ledger`). Then it runs step 4. If the item fails the DoR, fix it and run step 4.
4. **Link existing work.**
   ```sh
   just feedback-triage 615 640 641 [--note "text"]
   ```
   It checks each item's DoR, adds the `Reports:` line, removes `needs-triage`, comments the link on the report, posts the optional `user-note:` and syncs the status. Rerunning it is safe.
5. **Notes and declines.**
   ```sh
   just feedback-note 615 "Shipped in v3.8.0."   # the newest note is shown
   just feedback-decline 615 "Reason"            # note + close as not planned
   ```
6. **Afterwards.** Nothing to do: moving or closing the work moves the report. If a report looks stale, run `just feedback-sync [report...]`.

## Verification

`just feedback-inbox` shows no `TRIAGE` rows and lists linked work for each report. `just issue-check <work>` passes. The reporter's row updates within 3 minutes (cache).

## Troubleshooting and rollback

- `FAIL #n DoR: ...`: fix the work item's form, then rerun step 4.
- The report did not move: check the work item's `issues.yml` run, then run `just feedback-sync <report>`.
- Unlink: remove the number from `Reports:`, then run `just feedback-sync <report>`. Undo a decline: `gh issue reopen <n>`, then triage again.
