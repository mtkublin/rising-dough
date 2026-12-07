# ADR-0155: Design Work From the Repo: a Designer Skill, a Handoff Builder and One Package Template

- **Status**: Accepted (§6 superseded by ADR-0175 §2)
- **Date**: 2026-11-25
- **Amends**: [ADR-0107](0107-sourdough-redesign-from-designer-handoff.md) §1 (who produces a handoff and the "byte-identical" rule, for new packages only); [ADR-0129](historical/0129-goals-starter-handoff-vendored-standalone.md) (new feature packages extend the base package instead of standing alone)
- **Related**: [ADR-0106](0106-ui-behaviour-test-harness.md), [ADR-0113](0113-csp-compatible-frontend.md), [ADR-0123](0123-frontend-stays-server-rendered-no-spa-framework.md), [ADR-0147](0147-handoff-parity-ci-rendered-references-and-data-overlay.md), [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md)
- **Tasks**: T-DW01 to T-DW08 (plan: [issue #188](https://github.com/mtkublin/rising-dough/issues/188))

## Context

Until now design work happened outside the repo. A designer session on claude.ai drew a canvas (Rising Dough · Sourdough redesign, Rising Dough · Goals & Starter) and delivered a zip of static HTML, which was vendored byte-identical under `docs/design/` (ADR-0107 §1, ADR-0129). The operator wants the same work done from Claude Code: a designer that knows the current app, uses the project's design system, proposes changes on a Canvas, and writes the handoff; and a second role that turns the canvas and handoff into the static package that implementation is built against.

The two packages delivered so far show why a fixed format is needed. They differ in almost every structural choice:

| | `rising-dough-frontend` | `rising-dough-goals-starter` |
|---|---|---|
| Themes | one markup per page, light and dark from tokens | every page twice (`.html` + `.light.html`) |
| Fonts | vendored | Google Fonts (the app cannot use them, ADR-0113) |
| Layout | `static/{css,js,fonts,icons,img}` | `css/`, `js/`, root `tokens.css` |
| Chrome | its own | `base.css` copies the base chrome, so the two drift |
| Notes | README with "what changed" and numbered deviations | in `index.html`, plus `MOTION-SPEC.md`, `COPY-DECK.md` |

There are also two claude.ai design systems for one product, *Rising Dough - Sourdough (dark)* and *Rising Dough - Sourdough (light)*. Their values disagree with each other (the dark system's light theme is a lime-on-off-white palette; the light system is white and apricot) and with what ships: the base handoff's `static/css/tokens.css`, which the app copies, carries the light system's colours in light and the dark system's in dark.

A canvas made from the claude.ai Design type is a set of `.dc.html` artboards under `project/` that Claude Code can read and publish through the Artifact tool, and comments on it reach the session. A subagent, however, runs one task and reports back: it cannot hold the propose, comment, revise loop with the operator.

## Decision

### 1. One combined design system, kept in the repo

- `docs/design/system/` holds **Rising Dough — Sourdough**, one design system with two themes (light, dark), in the claude.ai Design System file layout (`project/README.md`, `project/tokens.json`, `project/design-system.json`).
- `tokens.json` is **generated** from the base package's `static/css/tokens.css` by `scripts/design_system.py` (`just design-system`). That file is what the app ships, so the design system, the canvas and the app read the same values. Token names are the CSS custom property names without `--` (`color-ground`, `space-4`, `radius-lg`), so a value seen on the canvas is found in CSS by name.
- The README is a brand book merged from the two remote systems, with the light theme described as it ships.
- **Components are the app's own:** `components/bundle.css` is generated from the base package's CSS (its `main.css` imports, plus the base tokens the system does not carry), and each component's preview and README are generated from a section of the base `components.html` (Amount, Chip, Button, Segmented, Bar, YearCell, Toast, Field, Navigation, DialogHeader, EmptyState). The designer links `bundle.css` into the canvas so boards use the shipped classes.
- The repo is the source. The system is published to claude.ai as a **new** Design System artifact; its URL is recorded in `docs/design/system/README.md`. The five existing systems are left untouched (operator lock, 2026-11-25). Edits made on claude.ai do not flow back: the designer skill compares the remote `tokens.json` with the generated one before work starts and stops on a difference.
- A token change is a base-package change (§5): a new base delivery regenerates `tokens.css`, then `just design-system` regenerates `tokens.json`, then the remote system is republished.

### 2. The designer is a skill, not a subagent

`.claude/skills/designer/SKILL.md` (`/designer`) runs in the operator's main session, because design is a conversation: propose on a canvas, discuss through comments, write the spec and change requests. Procedure: [design-workflow reference](../reference/design-workflow.md#designer-skill-adr-0155-2).

### 3. One handoff package template

`docs/design/handoff-template.md` defines the package: a `handoff.toml` manifest, one markup per page (light and dark from tokens only), self-contained, every control wired, every artboard mapped 1-to-1 to a page. Details: [design-workflow reference](../reference/design-workflow.md#handoff-package-template-adr-0155-3).

### 4. A handoff builder agent and an executable check

`.claude/agents/handoff-builder.md` builds the package in its own worktree and `scripts/ci/check_handoff.py` (`just check-handoff <dir>`) is its Definition of Done; the builder writes no app code (package-to-Jinja stays with `implementer` + `visual-auditor`, ADR-0150). Checks and artboard references: [design-workflow reference](../reference/design-workflow.md#handoff-builder-and-check-adr-0155-4).

### 5. Vendoring and the existing packages

- A package produced under this ADR is **regenerated whole** by the builder in its own commit, never hand-edited, with a new checksum manifest. "Byte-identical to the designer's zip" (ADR-0107 §1) becomes "byte-identical to the builder's last passing run".
- New feature packages are `kind = "extension"`: they link the base package's `static/` by relative path (`../rising-dough-frontend/static/...`) instead of copying its chrome (amends ADR-0129 for future packages). A base re-delivery can break an extension; `just check-handoff` on every extension is part of the base re-delivery.
- `rising-dough-frontend/` and `rising-dough-goals-starter/` stay as delivered and are not checked against the template. A future base re-delivery through the builder brings `rising-dough-frontend/` under the template.

### 6. Design gate

Superseded by [ADR-0175](0175-ui-reviewer-layered-design-references.md) §2; the definition of a UI-facing change is in the [design-workflow reference](../reference/design-workflow.md#ui-facing-change-definition).

## Consequences

- Design runs from the repo with the same two-theme system the app ships; the remote design systems stop being a second source of colour values.
- Every new package has one shape, so the parity harness, the implementer and the reviewer read every package the same way.
- "Wired" and "1-to-1" are exit codes, not review opinions. The wiring check proves a control does something, not that it does the right thing; the right target is checked by the parity of the target state and by the reviewer.
- The skill and the agent are prompts and drift when repo rules change; they link CLAUDE.md and this ADR rather than restating them.
- Local artboard rendering is an open risk until T-DW07; the operator-export fallback keeps the check usable.

## Alternatives considered

- **A designer subagent.** Rejected: one-shot, no conversation with the operator, and the comment loop on the canvas would have no owner.
- **A builder that writes Jinja directly.** Rejected: duplicates `implementer` + `visual-auditor`, and loses the reviewed static package the parity harness compares against (ADR-0106, ADR-0147).
- **Keep the two remote design systems as the source.** Rejected: their values disagree with each other and with the shipped `tokens.css`.
- **Standalone feature packages (ADR-0129 as is).** Rejected for new packages: the copied chrome already drifts in `rising-dough-goals-starter/`.
- **Template enforced by the agent prompt only.** Rejected: prose rules drift (ADR-0150 context); the check script is the contract.
