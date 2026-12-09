# ADR-0175: A UI Reviewer That Checks Every UI Change Against Layered Design References

- **Status**: Accepted (§2 amended by [ADR-0179](0179-fewer-operator-stops-handoffs-baselines-releases.md): the operator answers only new design and changed intent)
- **Date**: 2026-11-26
- **Amends**: [ADR-0155](0155-designer-skill-handoff-builder-and-package-template.md) §6 (the design gate: only new design goes through the designer; every UI change goes through the UI reviewer)
- **Related**: [ADR-0107](0107-sourdough-redesign-from-designer-handoff.md), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md), [ADR-0147](0147-handoff-parity-ci-rendered-references-and-data-overlay.md), [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md)
- **Tasks**: T-DW10 (re-scoped), T-DW11, T-DW12 (plan: [issue #188](https://github.com/mtkublin/rising-dough/issues/188))

## Context

ADR-0155 §6 made every UI-facing change, however small, wait for a designer round and an agreed design reference. Two problems:

- A one-line fix (a label, a missing error state, a spacing bug) cost a canvas, a comment loop and a package. Small changes either stall or the rule gets ignored.
- Nobody checked the result. The code `reviewer` reads diffs, the `visual-auditor` looks for overflow and console errors, and parity compared against a package page only when one existed. Whether a change looks and works like the rest of the app was nobody's job.

The operator wants a UI reviewer that checks every UI change against what is available, in order: the design system (always, most important), the established app design, and the designer's handoff (when there is one; documented, reasoned deviations allowed), plus aesthetics and UX in every case.

## Decision

### 1. Layered design references

Every UI-facing change is reviewed against the layers that exist for it:

| Layer | Applies | Weight |
|---|---|---|
| **Design system** `docs/design/system/` (tokens, components, both themes) | always | strictest: a violation is `RETURN` |
| **Established base UI**: the shipped app's chrome, components and patterns | when the redesigned UI (`static/rd/css/main.css`) is at the merge base, as on `main` | a break with sibling screens is `RETURN` unless the change documents why |
| **Designer handoff**: a package page or spec the change names | when the change names one | a documented deviation is checked for kept intent, otherwise `ESCALATE` |
| **Aesthetics and UX** | always | a fixed rubric (§4); only defects with evidence block |

A missing handoff is not a failure. A change that follows a handoff but departs from it lists each departure in its PR under `## Design deviations`, numbered, each with a reason (a package's own `[[deviation]]` rows cover the package against the canvas, not the app against the package).

### 2. The design gate, amended (ADR-0155 §6)

- **New design goes through `/designer` first:** a new screen, flow, dialog or component, a new pattern, a new token, or a visible redesign of an existing surface. The designer's spec or package is then the handoff layer.
- **Everything else** (a fix, a copy tweak, a new field in an existing form, a missing state built from existing components) needs no designer round and goes straight to the UI reviewer.
- **Every UI-facing change goes through the UI reviewer** before merge. New design that skipped the designer is `ESCALATE` to the operator, who decides between `/designer` and accepting it.
- The implementer no longer stops for a missing reference: it names one when it has one, and otherwise builds from existing components and tokens only.

### 3. A mechanical half and a judgement half

- `just check-ui` (`scripts/ci/check_ui.py`) fails the exact design-system rules (colour literals, literal lengths, undefined or out-of-system tokens) in the lines a branch adds; guard G33 runs it on every branch and requires the frontend audit record (G31) of a UI-facing change to carry the reviewer's `VERDICT: PASS`.
- The `ui-reviewer` agent judges the rest from screenshots in its own context; verdicts are `PASS`, `RETURN`, `ESCALATE`.

### 4. Aesthetics and UX rubric

The agent judges against a fixed rubric, and only a finding with evidence can `RETURN`; taste is a suggestion.

### 5. Where it runs

Orchestrated UI items get the `ui-reviewer` after the `visual-auditor` and before merge (only `PASS` merges); single sessions use `/ui-review`.

Definitions, checks and verdict rules: [design-workflow reference](../reference/design-workflow.md#ui-reviewer); the rubric and the review steps: `.claude/agents/ui-reviewer.md`.

## Consequences

- Small UI fixes no longer wait for a canvas; new design still does, and skipping it is caught as `ESCALATE` instead of being blocked up front.
- The exact half of design-system compliance is a guard, so it runs on every PR for free; the agent spends its time on what needs eyes.
- Cost: an extra agent per UI item, with screenshots in two themes at three widths for the touched routes only.
- Agent judgement is noisy. The rubric, the evidence rule and `ESCALATE` for taste questions keep it from blocking on opinion.

## Alternatives considered

- **Keep ADR-0155 §6 as written (every UI change needs a reference first)**: rejected by the operator; it blocks small fixes and still leaves nobody checking the result.
- **One agent judges all layers, no script**: rejected; most design-system rules are exact and belong in a guard, where they cost nothing and cannot be talked around.
- **Fold the UI review into the code `reviewer`**: rejected; it needs screenshots, a running app and a separate context from the code review, and the code reviewer's runtime budget is 30 minutes.
