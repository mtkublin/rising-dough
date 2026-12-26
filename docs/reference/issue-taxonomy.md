# Issue taxonomy

Policy: [ADR-0156](../adr/0156-docs-structure-lean-generators-and-issue-harness.md). Milestones and SemVer: [release-and-environments.md](release-and-environments.md).

- kind = native type; plan = `plan:<name>`; status = native status.
- `track:product|platform|devex|ops`: exactly one per Feature, none on Tasks.
- `area:*`: at least one per Task. Values: today, ledger, plan, accounts, settings, auth, onboarding, goals, feedback, email, security, data, infra, ci, docs, design.
- `Guide impact` (form field, [ADR-0192](../adr/0192-guide-state-completion-and-overlay.md) rule 3): `none`, `tour-update`, `new-tour` or `new-step`; see `docs/design/specs/guide-tours.md`. Required when the issue has a UI area label (today, ledger, plan, accounts, settings, auth, goals, feedback) or owns files under `src/budget_planner/web/templates/`; other issues may leave it empty. `new-tour` and `new-step` also need `Blocked by` a guide task or an AC naming the tour.
- `ideation` (no tasks yet) or `planned` (has tasks): exactly one per Feature. `parked` only with `ideation`, reasons in the body.
- Flags: `operator` (human step; never dispatched), `needs-design` (blocked on a designer), `waiting` (date or event; never moved to Todo), `user-report` + `needs-triage` (a user report; never a work item, no DoR, never moved; triage removes `needs-triage` and links it from work items with `Reports: #n`, and its status mirrors that work: [feedback-triage runbook](runbooks/feedback-triage.md), ADR-0184).
- An `ideation` Feature never moves to Todo.
- "Fine, but only after X" is a separate Feature blocked by X, not a phase.
- Features of one idea share `plan:<idea>`; no umbrella issue. Standalone follow-ups go under Feature #186 (`plan:maintenance`), and so does work that waits on calendar time after a release ("30 days after"); it is not in the feature milestone.
- A `waiting` issue carries `Not before: YYYY-MM-DD`, `Not before: next release after vX.Y.Z` or `Waits for: <event>`; `due-dates.yml` clears it when due and emails the operator ([ADR-0181](../adr/0181-waiting-flag-and-due-date-reminders.md)).
- [Dashboard](https://mtkublin.github.io/rising-dough/) ([ADR](../adr/0185-project-dashboard-on-pages.md)).
- A release is not a task: plans hold no release task ([release-and-environments.md](release-and-environments.md)). Bootstrap-stack applies from the operator laptop stay `operator` tasks ([ADR-0179](../adr/0179-fewer-operator-stops-handoffs-baselines-releases.md)).

An item issue closes when its `merge(#n)` commit lands on its trunk branch (work branch or `main`) with every AC ticked; Features and `operator` issues close by their own rules.

Enforced by `scripts/issues/check_issue.py`: structural (form completeness, taxonomy; skipped for `needs-triage`) and transition (open blockers and ideation, only on the move to Todo). Operator and ideation issues are never dispatched.
