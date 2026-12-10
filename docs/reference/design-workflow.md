# Design workflow: designer, handoff builder, UI reviewer

How the repo-based design workflow runs now. Why: [ADR-0155](../adr/0155-designer-skill-handoff-builder-and-package-template.md) (designer skill, handoff builder, package template) and [ADR-0175](../adr/0175-ui-reviewer-layered-design-references.md) (UI reviewer). Open work: plan [issue #188](https://github.com/mtkublin/rising-dough/issues/188). Later tweaks edit this file.

## UI-facing change and new design

- **UI-facing change**: anything a user can see or interact with: templates, CSS, static JS, user-visible copy, icons and images, layout and breakpoints, HTMX swap targets and what they render.
- **New design** (goes through `/designer` first, ADR-0175 §2): a new screen, flow, dialog, component, pattern or token, or a visible redesign of an existing surface.

## Design system

`docs/design/system/` (rules and publishing: its README). `just design-system` regenerates `project/tokens.json`, `project/components/bundle.css` and the component folders from the base package `docs/design/rising-dough-frontend/` (`static/css/tokens.css`, `main.css`, `components.html`); `--check` fails when they are stale (also a unit test). The app's `src/budget_planner/web/static/rd/css/tokens.css` is a copy of the base `tokens.css` plus app-only layout tokens.

## Designer and handoff builder

- `/designer` (`.claude/skills/designer/SKILL.md`, main session): design system check, current UI from the demo app, one to three directions, a canvas with a light and a dark artboard per screen and state, the comment loop, then a spec (`docs/design/specs/<slug>.md`) and change requests for scope (`docs/design/requests/<date>-<slug>.md`).
- `handoff-builder` (`.claude/agents/handoff-builder.md`, `sonnet`, own worktree): canvas and spec to a package under `docs/design/<name>/` in the shape of [`docs/design/handoff-template.md`](../design/handoff-template.md), which names the check behind each rule. It writes no app code.
- `just check-handoff <dir> [--render] [--parity <refs> [--canvas <dir>]] [--write-manifest]` (`scripts/ci/check_handoff.py`, check list in its docstring) is the builder's Definition of Done. `--render` uses Playwright Chromium.
- **Parity.** `--parity` compares each `[[board]]` page with `<refs>/<artboard stem>.png`: at most 0.1 % of pixels differ (`PARITY_RATIO`, the ratio of the handoff comparison rules in [ui-harness.md](ui-harness.md)) or the row's `[[deviation]]` ratio, and no differing region exceeds `MAX_DIFF_CLUSTER_PX` (52 px) or the row's `cluster`; a size mismatch fails (`tests/visual/handoff.py`).
- **Acceptance** ([ADR-0179](../adr/0179-fewer-operator-stops-handoffs-baselines-releases.md) §1): the dispatching agent accepts a package when `--render --parity` passes 1-to-1 against the agreed canvas, and approves a spec written from an agreed canvas. The operator decides only new design (canvas comments in `/designer`) and changed intent (`ESCALATE`); tolerance exceptions keep operator sign-off ([ui-harness.md](ui-harness.md)).
- **Artboard references** (scratch, never committed): `--canvas` renders them offline from a canvas download with the type's `dc-runtime.js` (T-DW07). Fallback: an operator export.

## UI reviewer

- **`just check-ui [base]`** (`scripts/ci/check_ui.py`, checks in its docstring) fails colour literals, literal spacing, radius and type lengths, undefined tokens and design-system tokens defined outside the system in the lines a branch adds under `src/budget_planner/web/templates/` and `web/static/`; it prints hints (new template, new `.rd-<block>` selector, new component property) and a `LAYERS` line. Base UI is on when `static/rd/css/main.css` exists at the merge base (true on `main`); handoff references come from `Design-Ref:` commit trailers and `docs/design/` paths in the diff.
- **Guard G33** (`tests/architecture/test_ui_review.py`) runs those checks on the branch diff and requires the G31 audit record of a UI-facing change to carry `## UI review` with `VERDICT: PASS`.
- **`ui-reviewer`** (`.claude/agents/ui-reviewer.md`: steps, the aesthetics and UX rubric, record format) runs in its own context and renders the touched routes and states at 1440, 1024 and 375 in light and dark on a scratch copy of the demo DB. **PASS**: no blocking finding. **RETURN**: a `check-ui` FAIL, a design-system violation, a base-UI break without a reason, a handoff difference not listed under `## Design deviations` in the PR, or a UX defect with evidence (route, viewport, theme, screenshot, file:line). **ESCALATE**: new design that skipped `/designer`, a listed deviation that changes the design's intent, or "this should be redesigned"; the reviewer never accepts changed intent itself. Taste is a suggestion and never blocks.
- **Where it runs.** Orchestrated runs: after the `visual-auditor` record exists and before merge, for every template, CSS or HTMX item; only `PASS` merges. `ESCALATE` joins the operator question batch; the answer, quoted in the PR, closes it on re-review. Single sessions: `/ui-review`. The `ui-reviewer` is not a hook-guarded role agent; its definition limits it to its record section.
