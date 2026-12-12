# ADR-0184: User Reports Stay Reports; Their Status Mirrors the Linked Work

- **Status**: Proposed 2026-12-12
- **Date**: 2026-12-12
- **Amends**: [ADR-0182](0182-feedback-to-github-issues.md) §4 (DoR exemption) and §6 (status source)
- **Relates to**: [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md)
- **Tasks**: T-MT73 ([#621](https://github.com/mtkublin/rising-dough/issues/621))

## Context

ADR-0182 exempts a report from the DoR only while it has `needs-triage`, and does not say what triage makes of it. Once the label was removed, the report failed the DoR: its body is free text plus a field table, not a form. Rewriting it risks the reporter marker and the table that "Your reports" reads. One report can need several work items, and one item can answer several reports. If the work lives elsewhere, the report's status never moves.

## Decision

1. **A report is never a work item.** A `user-report` issue skips the DoR for life (`check_issue.py`, `issues.yml`), and `--move` refuses it.
2. **Work names its reports** with a line `Reports: #n[, #m]` (in the Links section). That is the only link.
3. **The report's status mirrors the linked work.** No link: unchanged. Some item open: In progress if any open item is In progress or In review, else Todo. All closed: completed if any was completed, else not planned. The `feedback-sync` job in `issues.yml` applies the rule when a linking item is edited, moved, closed or reopened.
4. **Triage is done through `just feedback-*` commands** (`scripts/issues/feedback_triage.py`). The procedure is in the [feedback-triage runbook](../reference/runbooks/feedback-triage.md).

## Consequences

- The reporter's status follows the work with no manual step, and the report body stays as the app wrote it.
- One more `issues.yml` job, on the existing token (`closed` and `reopened` events added). It edits only `user-report` issues.
- The link is text: removing it unlinks the report, and `just feedback-sync` corrects the status.

## Alternatives considered

- **Convert the report into the work item in place** (#581). Rejected: it rewrites the reporter's body and fits one-to-one only.
- **`Closes #report` in the PR.** Rejected: features span many PRs, and "in progress" never shows.
- **Sub-issues as the link.** Rejected: a work item already has its plan parent.
