# Design workflow: designer skill, handoff builder, package template, UI reviewer

Current mechanics of the repo-based design workflow. Why: [ADR-0155 designer skill, handoff builder and package template](../adr/0155-designer-skill-handoff-builder-and-package-template.md) and [ADR-0175 UI reviewer, layered design references](../adr/0175-ui-reviewer-layered-design-references.md). Moved out of those ADRs under ADR-0156 §7 (procedures live in `reference/`, the ADRs keep the decisions). Later tweaks edit this file.

## UI-facing change (definition)

A **UI-facing change** is any change a user can see or interact with: templates, CSS, static JS, user-visible copy, icons and images, layout and breakpoints, HTMX swap targets and what they render, a new screen, state, dialog, flow or interaction. (Moved from ADR-0155's former §6; the design gate itself is ADR-0175 §2.)

## Designer skill (ADR-0155 §2)

`.claude/skills/designer/SKILL.md` (`/designer`) runs in the operator's main session, because design is a conversation:

1. Learn the current UI from the running app (`just dev-demo`, screenshots through the `frontend-visual-audit` tooling), the base package and the templates, not from text baked into the skill.
2. Open a Canvas from the Design type with the repo design system installed. Every designed screen, component or state gets a **light and a dark artboard**, side by side, at the template's viewports (the template above).
3. Discuss through canvas comments; edits saved by another agent on the same canvas URL reach the session as republish notices and are re-read.
4. Write the handoff spec (`docs/design/specs/<slug>.md`, template in §3) and, for anything that changes scope, a **designer change request** (`docs/design/requests/<date>-<slug>.md`). Requirements and ADRs are updated from a change request before any code (CLAUDE.md change policy); the designer proposes, the operator decides.

## Handoff package template (ADR-0155 §3)

`docs/design/handoff-template.md` defines the package. Summary:

- **Manifest** `handoff.toml`: `name`, `kind` (`base` or `extension`), `base` (extension only), `canvas` URL, `spec` path, `delivered` date, and one `[[board]]` row per canvas artboard: `artboard` path, `page` path in the package, `viewport`, `theme`, optional `state`.
- **Layout**: `README.md`, `index.html` (links every page, overlay and state; theme switch), `components.html`, `pages/<area>/<screen>[--<state>].html`, `static/{css,js,fonts,icons,img}`. Optional `COPY-DECK.md`, `MOTION-SPEC.md`.
- **One markup per page.** Light and dark come from tokens only; no `.light.html` or `.dark.html` copies.
- **Tokens only.** No colour literal outside a `tokens.css`. An extension adds tokens in its own `static/css/tokens.css` and never redefines a base token.
- **Self-contained.** Every page opens from disk with no request outside the package (and, for an extension, the base package). Fonts are vendored.
- **Wired.** Every designed control does what the canvas shows: links navigate to the page or state, buttons open the overlay, menu, sheet, tab or state they lead to, forms show their error state, the theme switch switches. A control the canvas draws as inert carries `data-handoff-inert="<reason>"`.
- **Visually 1-to-1.** Every artboard maps to a package page at the artboard's width and theme (`[[board]]` rows), and every page in the package maps to at least one artboard. The rendered page matches the rendered artboard within the ADR-0147 tolerance (0.1 % of pixels; the cluster cap once `tests/visual/handoff.py` on `main` carries it, T-DW08).
- **README sections**: Source, What changed, Deviations (numbered; each one also an exception the parity check reads from `handoff.toml`), Not in this package.

## Handoff builder and check (ADR-0155 §4)

- `.claude/agents/handoff-builder.md` (model `sonnet`, full tools, its own worktree): reads the canvas and the spec, writes the package under `docs/design/<name>/`, and finishes only when the check passes. It writes no app code; package-to-Jinja stays with `implementer` + `visual-auditor` (ADR-0150).
- `scripts/ci/check_handoff.py` (`just check-handoff <dir>`) is the builder's Definition of Done. Static checks: manifest and layout, no theme copies, no colour literals outside `tokens.css`, no base-token redefinition, no outside URLs, every relative link resolves, every page reachable from `index.html`, every page covered by a `[[board]]` row, README sections present. With `--render` (Playwright Chromium, already a dev dependency): every page at its viewports in light and dark with 0 console errors, 0 failed requests, 0 requests outside the allowed roots, no horizontal scroll, dark differs from light, and every visible control is wired (a click navigates, changes the URL hash or changes the DOM; `data-handoff-inert` exempts). With `--parity <refs>`: each `[[board]]` page against its artboard reference PNG. `--write-manifest` writes `docs/design/<name>.sha256`.
- **Artboard references.** The builder renders each artboard to `<page>.<viewport>.<theme>.png` in a scratch directory and passes it to `--parity`. Rendering artboards locally (the `.dc.html` source with the Design type's runtime) is proven on the first real canvas (T-DW07); until then, and as the fallback, the operator exports the artboards from the canvas. References are not committed (as ADR-0147 §1 for the app references).

## UI reviewer

### Mechanical half: `check_ui.py` and G33 (ADR-0175 §3)

**`scripts/ci/check_ui.py` (`just check-ui [base]`)** checks the lines a branch adds under `src/budget_planner/web/templates/` and `src/budget_planner/web/static/` against its merge base:

- **FAIL `colours`**: a colour literal outside a `tokens.css` (reuses `check_handoff.colour_literals`).
- **FAIL `lengths`**: a literal length (`px`, `rem`, `em`) in `padding`, `margin`, `gap`, `inset`, `border-radius`, `font-size`, `line-height` or `letter-spacing` instead of a token. The base package has none.
- **FAIL `tokens`**: a `var(--x)` that nothing defines, or a new design-system token (`--color-`, `--space-`, `--radius-`, `--font-`, `--shadow-`, `--size-` families) defined outside the system.
- **Hints** (no failure, for the reviewer and the `ESCALATE` decision): a new template file, a new `.rd-<block>` selector the system's `bundle.css` lacks, a new component-scoped custom property, an `rd-*` class nothing defines.
- **Layers**: which of §1 apply (base UI on or off; handoff references from `Design-Ref:` commit trailers and from `docs/design/` paths the branch touches).

Guard **G33** (`tests/architecture/test_ui_review.py`) runs the script's checks on the branch diff in the suite and in PR CI. It also requires the frontend audit record (G31) of a UI-facing change to carry a `## UI review` section with `VERDICT: PASS`.

**`ui-reviewer` agent** (`.claude/agents/ui-reviewer.md`, read-only apart from its record section): runs `just check-ui`, renders the touched routes with the `frontend-visual-audit` skill at 1440, 1024 and 375 in light and dark, reaches the states the change touches (empty, error, loading, long content, menu open) on a scratch copy of the demo DB, compares with the layers that apply, and writes the `## UI review` section. It runs in its own context, separate from the session that made the change, and gets screenshots, the diff and the references, not the implementer's summary.

Verdicts:

- **PASS**: no blocking finding. Suggestions are listed and do not block.
- **RETURN**: a design-system violation, a break with the base UI without a reason, an undocumented deviation from the handoff, or a UX defect it can point at.
- **ESCALATE**: a question only the operator or the designer can answer: new design that skipped the designer, a documented deviation that changes the design's intent, or a "this should be redesigned" judgement.

The reviewer never approves a deviation from a handoff on its own judgement of the reasoning: it checks that the reason exists and that the design's intent survives; changed intent is `ESCALATE`.

### Aesthetics and UX rubric (ADR-0175 §4)

The agent judges against a fixed list, so findings are comparable and the noise stays low:

- **Visual:** one focal point and one primary action per surface; alignment and spacing rhythm; density consistent with sibling screens; the type scale; both themes balanced (nothing vanishes or glares in dark).
- **UX:** affordance; feedback for every action (pending, success, error); error recovery; empty states that say what to do next; destructive actions confirmed or undoable; keyboard reach and focus order; touch targets and thumb reach at 375; clear, consistent copy.
- Only a finding with evidence (route, viewport, theme, screenshot, file:line) can `RETURN`. Taste is a suggestion.

### Where it runs (ADR-0175 §5)

- **Orchestrated runs** (ADR-0150): for a template, CSS or HTMX item, the orchestrator dispatches the `ui-reviewer` after the `visual-auditor`'s record exists and before merging; only `PASS` merges a UI item. `ESCALATE` goes into the operator question batch; the operator's answer, quoted in the PR, closes it on the re-review.
- **Single sessions**: the `/ui-review` skill dispatches the agent for the current branch.
- The `ui-reviewer` is not one of the hook-guarded role agents (ADR-0150 amendment 2026-11-25); its own definition limits it to its record section.
