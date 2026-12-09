# ADR-0179: Fewer Operator Stops: Agents Accept Parity-Passing Handoffs and Update Baselines; a Release Is Not a Task

- **Status**: Accepted (operator decision 2026-12-09)
- **Date**: 2026-12-09
- **Amends**: [ADR-0154](0154-accepted-ui-screenshots-replace-the-handoff-references.md) §2 (who dispatches the baseline update), [ADR-0155](0155-designer-skill-handoff-builder-and-package-template.md) §4 (who accepts a package), [ADR-0175](0175-ui-reviewer-layered-design-references.md) §2 (what still reaches the operator)
- **Relates to**: [ADR-0096](0096-terraform-state-bootstrap-stack.md), [ADR-0099](0099-release-and-environment-policy.md), [ADR-0104](0104-iam-in-local-bootstrap-no-iammanager-for-ci.md), [ADR-0111](0111-terraform-declared-host-state.md), [ADR-0147](0147-handoff-parity-ci-rendered-references-and-data-overlay.md), [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md), [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md), [ADR-0177](0177-ci-shape-release-drill-and-single-pr-gate.md)
- **Tasks**: T-MT32 ([issue #513](https://github.com/mtkublin/rising-dough/issues/513), parent #186)

## Context

Feature runs stop mid-way for operator steps that a check or the pipeline already decides (operator review 2026-12-09):

- A handoff package that passes `just check-handoff --render --parity` against the agreed canvas still waited for an operator "accept", and so did a spec written from an agreed canvas. The check is the 1-to-1 contract (ADR-0155 consequences); the human adds nothing the canvas comments did not.
- Plans carried "release" tasks (tag, drill, apply, approve). The release is a pipeline with its own approval (ADR-0099, ADR-0111, ADR-0177), not work an agent or a plan does; the tasks sat open and blocked milestones.
- A visual baseline update needed an operator to dispatch `visual.yml` (ADR-0154 §2), though the run touches no prod and no drill, only uploads an artifact, and the PR shows the image diff.
- Tasks that wait for calendar time after a release ("30 days after") kept a feature milestone open for weeks.

## Decision

### 1. Agents accept handoffs that pass parity (R1)

- A handoff package is accepted by an agent (the dispatcher: `/designer` session or orchestrator) when `just check-handoff <dir> --render --parity <refs>` passes 1-to-1 against the agreed canvas.
- A handoff spec written from an already agreed canvas is approved by an agent too.
- The operator stays for **new design** (a `/designer` session, agreed in canvas comments) and **changed intent** (`ui-reviewer` `ESCALATE`, ADR-0175 §2). Tolerance exceptions keep operator sign-off (ADR-0147 §2).

### 2. A release is not a task (R2)

Tag, drill, `terraform apply` and the prod approval are the release pipeline (ADR-0099, ADR-0111, ADR-0177); plans hold no release task. Non-release work found in former release tasks goes into normal tasks or the Feature Status: feature flags and settings are tasks, the release CHANGELOG line is the scribe's, post-release verification is a task or a Status line. Bootstrap-stack applies from the operator laptop (ADR-0096, ADR-0104) are not releases and stay `operator` tasks.

### 3. Agents dispatch baseline updates on work branches (R3)

The orchestrator (or a single-session agent) may dispatch `visual.yml` with `update_baselines=true` on a work branch: no prod, no drill, the run only uploads the `visual-baselines` artifact. An agent commits the artifact and the PR shows the image diff. Everything else of ADR-0154 §2 stands (Linux container only, no local-host baselines, the workflow never commits).

### 4. Calendar waits are maintenance follow-ups (R4)

Work that waits on calendar time after a release ("30 days after", "one month after") is a follow-up Task under the maintenance Feature #186 (`plan:maintenance`), not part of the feature milestone, so the milestone closes at release.

Current rules: [design-workflow.md](../reference/design-workflow.md), [ui-harness.md](../reference/ui-harness.md), [orchestration.md](../reference/orchestration.md), [issue-taxonomy.md](../reference/issue-taxonomy.md).

## Consequences

- A design job runs from agreed canvas to merged package without an operator stop; a frontend run updates its own baselines.
- Milestones close at release; nobody tracks a release as a task.
- Acceptance rests on the parity check and the canvas agreement; a wrong canvas is caught only by the `ui-reviewer` on the app change, or by the operator in the PR's image diff.
- No code enforced the old steps: `agent_guard` already allows dispatching non-drill workflows, `check_issue.py` refuses only `operator`-labelled issues.

## Alternatives considered

- **Keep the operator accept for every package**: rejected; it repeats what the canvas comments and the parity check already settled.
- **Keep release tasks as tracking items**: rejected; the pipeline and the GitHub release are the record.
- **Let agents also approve tolerance exceptions**: rejected; widening a tolerance changes what parity means, an intent call.
