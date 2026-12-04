# Issue taxonomy

Living rules for how issues are typed, labelled and checked. Policy and lifecycle: [ADR-0156](../adr/0156-docs-structure-lean-generators-and-issue-harness.md) (issue rules, D1). Release milestones and SemVer: [release-and-environments.md](release-and-environments.md), "Versioning".

## Axes

| Axis | Carrier | Rule |
|---|---|---|
| kind | native issue type | Feature, Task or Bug (no `type:` label) |
| plan | label `plan:<name>` | the plan a Feature or Task belongs to; named by feature, never by version |
| status | native status | Backlog, Todo, In progress, In review, Done (no `status:` label) |
| track | label `track:product`, `track:platform`, `track:devex`, `track:ops` | exactly one per Feature; none on Tasks |
| area | label `area:<x>` | at least one per Task; `x` is one of today, ledger, plan, accounts, settings, auth, onboarding, goals, feedback, email, security, data, infra, ci, docs, design |
| lifecycle | label `ideation` or `planned` | Feature only: exactly one of the two |

`ideation` is a Feature not yet broken into tasks; `planned` is a Feature with tasks. `parked` (deliberately not now, reasons in the body) is allowed only together with `ideation`.

## Flags

- `operator`: needs a human step. Never dispatched to an agent.
- `needs-design`: blocked on a designer deliverable.
- `user-report` + `needs-triage`: a user report. The DoR is skipped until triage removes `needs-triage`.

## Rules

- An `ideation` Feature never moves to Todo and the orchestrator never dispatches from it. Break it into tasks and relabel it `planned` first.
- Phasing: "fine, but only after X" is a separate Feature blocked by X, never a phase inside one Feature.
- Several Features of one idea share one `plan:<idea>` label. There is no umbrella issue.
- Standalone follow-ups go under the container Feature #186 "Maintenance and follow-ups" (`plan:maintenance`).

## Enforcement

`scripts/issues/check_issue.py` (`just issue-check <n>`; `issues.yml` and before dispatch):

| Check | Kind | Fails when |
|---|---|---|
| Form completeness (the DoR) | structural | a required form field of the kind is missing or empty |
| Taxonomy | structural | a Feature lacks exactly one `track:`, or exactly one of `ideation`/`planned`; a Task lacks an `area:`; `parked` without `ideation` |
| Open blockers | transition | an open blocker exists on the move to Todo (not checked on open or edit) |
| Ideation | transition | an `ideation` Feature moves to Todo |
| Triage | structural | skipped for `needs-triage`; the DoR applies once it is removed |
| Dispatch | orchestrator | the issue is `operator`, an `ideation` Feature, or not Todo |

A failure sets `needs-info`.
