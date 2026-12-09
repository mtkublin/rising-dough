# ADR-0155: Design Work From the Repo: a Designer Skill, a Handoff Builder and One Package Template

- **Status**: Accepted (§6 superseded by ADR-0175 §2; §4 amended by [ADR-0179](0179-fewer-operator-stops-handoffs-baselines-releases.md): an agent accepts a parity-passing package)
- **Date**: 2026-11-25
- **Amends**: [ADR-0107](0107-sourdough-redesign-from-designer-handoff.md) §1 (who produces a handoff and the "byte-identical" rule, for new packages only); [ADR-0129](historical/0129-goals-starter-handoff-vendored-standalone.md) (new feature packages extend the base package instead of standing alone)
- **Related**: [ADR-0106](0106-ui-behaviour-test-harness.md), [ADR-0113](0113-csp-compatible-frontend.md), [ADR-0123](0123-frontend-stays-server-rendered-no-spa-framework.md), [ADR-0147](0147-handoff-parity-ci-rendered-references-and-data-overlay.md), [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md), [ADR-0154](0154-accepted-ui-screenshots-replace-the-handoff-references.md)
- **Tasks**: T-DW01 to T-DW08 (plan: [issue #188](https://github.com/mtkublin/rising-dough/issues/188))

## Context

Until now design work happened outside the repo. A designer session on claude.ai drew a canvas (Rising Dough · Sourdough redesign, Rising Dough · Goals & Starter) and delivered a zip of static HTML, vendored byte-identical under `docs/design/` (ADR-0107 §1, ADR-0129). The operator wants the same work done from Claude Code: a designer that knows the current app, uses the project's design system, proposes changes on a Canvas and writes the handoff, and a second role that turns canvas and handoff into the static package implementation is built against.

The two packages delivered so far differ in almost every structural choice:

| | `rising-dough-frontend` | `rising-dough-goals-starter` |
|---|---|---|
| Themes | one markup per page, light and dark from tokens | every page twice (`.html` + `.light.html`) |
| Fonts | vendored | Google Fonts (the app cannot use them, ADR-0113) |
| Layout | `static/{css,js,fonts,icons,img}` | `css/`, `js/`, root `tokens.css` |
| Chrome | its own | `base.css` copies the base chrome, so the two drift |
| Notes | README with "what changed" and numbered deviations | in `index.html`, plus `MOTION-SPEC.md`, `COPY-DECK.md` |

The two claude.ai design systems for the product, *Rising Dough - Sourdough (dark)* and *(light)*, disagree with each other and with what ships: the base package's `static/css/tokens.css`, which the app copies, carries the light system's colours in light and the dark system's in dark.

A canvas made from the claude.ai Design type is a set of `.dc.html` artboards that Claude Code can read and publish, and comments on it reach the session. A subagent runs one task and reports back: it cannot hold the propose, comment, revise loop with the operator.

## Decision

### 1. One combined design system, kept in the repo

- `docs/design/system/` holds **Rising Dough — Sourdough**, one system with a light and a dark theme, in the claude.ai Design System file layout.
- Its tokens and component CSS are **generated** from the base package (`just design-system`), whose `tokens.css` is what the app ships, so the system, the canvas and the app read the same values. Token names are the CSS custom property names without `--`, so a value seen on the canvas is found in CSS by name. Components are the app's own (the base package's CSS and `components.html` sections), so boards use the shipped classes.
- The repo is the source. The system is published to claude.ai as a **new** Design System artifact (URL in `docs/design/system/README.md`); the five older remote systems (Sourdough dark and light, Glaze, Starter, Bake) are left untouched (operator lock, 2026-11-25). Remote edits do not flow back: the designer compares the remote tokens with the repo's before work and stops on a difference.
- A token change is a base-package change (§5), then a regeneration and a republish.

### 2. The designer is a skill, not a subagent

`/designer` runs in the operator's main session, because design is a conversation: propose on a canvas, discuss through comments, write the spec and change requests.

### 3. One handoff package template

`docs/design/handoff-template.md` defines the package: a `handoff.toml` manifest, one markup per page with light and dark from tokens only, self-contained (vendored fonts, no outside URL), every designed control wired, every canvas artboard mapped 1-to-1 to a page and matching it visually.

### 4. A handoff builder agent and an executable check

The `handoff-builder` agent builds the package in its own worktree; `just check-handoff` is its Definition of Done. The builder writes no app code: package-to-Jinja stays with `implementer` + `visual-auditor` (ADR-0150).

### 5. Vendoring and the existing packages

- A package produced under this ADR is **regenerated whole** by the builder in its own commit, never hand-edited, with a new checksum manifest. "Byte-identical to the designer's zip" (ADR-0107 §1) becomes "byte-identical to the builder's last passing run".
- New feature packages are `kind = "extension"`: they link the base package's `static/` by relative path instead of copying its chrome (amends ADR-0129 for future packages). A base re-delivery runs `just check-handoff` on every extension.
- `rising-dough-frontend/` and `rising-dough-goals-starter/` stay as delivered and are not checked against the template; a base re-delivery through the builder brings `rising-dough-frontend/` under it.

### 6. Design gate

Superseded by [ADR-0175](0175-ui-reviewer-layered-design-references.md) §2.

Mechanics of §1 to §5: [design-workflow reference](../reference/design-workflow.md).

## Consequences

- Design runs from the repo with the same two-theme system the app ships; the remote systems stop being a second source of colour values.
- Every new package has one shape, so the builder, the implementer and the reviewer read every package the same way.
- "Wired" and "1-to-1" are exit codes, not review opinions. The wiring check proves a control does something, not that it does the right thing; that is the parity of the target state plus review.
- The skill and the agent are prompts and drift when repo rules change; they link CLAUDE.md and this ADR rather than restating them.
- Local artboard rendering is an open risk until T-DW07; an operator export from the canvas keeps the check usable.

## Alternatives considered

- **A designer subagent.** Rejected: one-shot, no conversation with the operator, and the comment loop on the canvas would have no owner.
- **A builder that writes Jinja directly.** Rejected: duplicates `implementer` + `visual-auditor` and loses the reviewed static package that parity compares against (ADR-0106, ADR-0147).
- **Keep the two remote design systems as the source.** Rejected: their values disagree with each other and with the shipped `tokens.css`.
- **Standalone feature packages (ADR-0129 as is).** Rejected for new packages: the copied chrome already drifts in `rising-dough-goals-starter/`.
- **Template enforced by the agent prompt only.** Rejected: prose rules drift (ADR-0150 context); the check script is the contract.
