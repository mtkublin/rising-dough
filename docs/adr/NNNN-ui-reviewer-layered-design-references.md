# ADR-NNNN: A UI Reviewer That Checks Every UI Change Against Layered Design References

- **Status**: Accepted
- **Date**: 2026-11-26
- **Amends**: [the designer skill ADR](NNNN-designer-skill-handoff-builder-and-package-template.md) §6 (the design gate: only new design goes through the designer; every UI change goes through the UI reviewer)
- **Related**: [ADR-0107](0107-sourdough-redesign-from-designer-handoff.md), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md), [ADR-0147](0147-handoff-parity-ci-rendered-references-and-data-overlay.md), [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md)
- **Tasks**: T-DW10 (re-scoped), T-DW11, T-DW12 (plan moved to issues, see PR #59 body)

## Context

the designer skill ADR §6 made every UI-facing change, however small, wait for a designer round and an agreed design reference; without one the implementer stopped and the reviewer returned. Two problems:

- A one-line fix (a label, a missing error state, a spacing bug) cost a canvas, a comment loop and a package. Small changes either stall or the rule gets ignored.
- Nobody checked the result. The code `reviewer` reads diffs, the `visual-auditor` looks for overflow and console errors, and parity (ADR-0147) compares against a package page only when one exists. Whether a change looks and works like the rest of the app was nobody's job.

The operator wants a UI reviewer that checks every UI change against what is available, in order: the design system (always, most important), the established app design (once the redesign has landed), and the designer's handoff (when there is one, deviations allowed when documented and reasoned), plus aesthetics and UX in every case.

## Decision

### 1. Layered design references

Every UI-facing change (the designer skill ADR §6 definition) is reviewed against the layers that exist for it:

| Layer | Applies | Weight |
|---|---|---|
| **Design system** `docs/design/system/` (tokens, components, both themes) | always | strictest: a violation is `RETURN` |
| **Established base UI**: the shipped app's chrome, components and patterns | once the base UI is on `main`: `src/budget_planner/web/static/rd/css/main.css` exists at the merge base (true on `main` now) | a break with sibling screens is `RETURN` unless the change documents why |
| **Designer handoff**: a package page or spec named by the change | when the change names one | parity; a documented deviation is checked for kept intent, otherwise `ESCALATE` |
| **Aesthetics and UX** | always | a fixed rubric (§4); only defects with evidence block |

A missing handoff is not a failure. The reviewer reviews against the layers that exist.

A change that follows a handoff but departs from it lists each departure in its PR description under `## Design deviations`, numbered, each with a reason (the package's own `[[deviation]]` rows cover the package against the canvas, not the app against the package).

### 2. The design gate, amended (the designer skill ADR §6)

- **New design goes through `/designer` first:** a new screen, flow, dialog or component, a new pattern, a new token, or a visible redesign of an existing surface. The designer's spec or package is then the handoff layer.
- **Everything else** (a fix, a copy tweak, a new field in an existing form, a missing state built from existing components) needs no designer round. It goes straight to the UI reviewer.
- **Every UI-facing change goes through the UI reviewer** before merge. If the reviewer finds new design that skipped the designer, its verdict is `ESCALATE` to the operator, who decides between `/designer` and accepting it.
- The implementer no longer stops for a missing reference. It names one when it has one, and otherwise builds from existing components and tokens only.

### 3. Config consequences

- `scripts/ci/check_ui.py` (`just check-ui [base]`) is the mechanical half: it fails colour literals, literal lengths and undefined or out-of-system tokens in the lines a branch adds under `web/templates/` and `web/static/`, and reports hints and which layers apply.
- Guard G33 (`tests/architecture/test_ui_review.py`) runs those checks on the branch diff and requires the frontend audit record (G31) of a UI-facing change to carry `## UI review` with `VERDICT: PASS`.
- The `ui-reviewer` agent (`.claude/agents/ui-reviewer.md`) is the judgement half; verdicts are `PASS`, `RETURN`, `ESCALATE`.

Checks, verdict rules and agent steps: [design-workflow reference](../reference/design-workflow.md#mechanical-half-check_uipy-and-g33-adr-3).

### 4. Aesthetics and UX rubric

A fixed rubric with an evidence rule (only a finding with evidence can `RETURN`): [design-workflow reference](../reference/design-workflow.md#aesthetics-and-ux-rubric-adr-4).

### 5. Where it runs

Orchestrated UI items get the `ui-reviewer` after the `visual-auditor` and before merge (only `PASS` merges); single sessions use `/ui-review`: [design-workflow reference](../reference/design-workflow.md#where-it-runs-adr-5).

## Consequences

- Small UI fixes no longer wait for a canvas; new design still does, and skipping it is caught as `ESCALATE` instead of being blocked up front.
- The mechanical half of design-system compliance is a guard, so it runs on every PR for free; the agent spends its time on what needs eyes.
- The "established base UI" layer is on: `src/budget_planner/web/static/rd/css/main.css` is on `main`. It switches off only where that file is absent at the merge base (an old branch).
- Cost: an extra agent per UI item, with screenshots in two themes at three widths for the touched routes only.
- Agent judgement is noisy. The rubric, the evidence rule and `ESCALATE` for taste questions keep it from blocking on opinion.

## Alternatives considered

- **Keep the designer skill ADR §6 as written (every UI change needs a reference first)**: rejected by the operator; it blocks small fixes and still leaves nobody checking the result.
- **One agent judges all layers, no script**: rejected; most design-system rules are exact and belong in a guard, where they cost nothing and cannot be talked around.
- **Fold the UI review into the code `reviewer`**: rejected; it needs screenshots, a running app and a separate context from the code review, and the code reviewer's runtime budget is 30 minutes.
