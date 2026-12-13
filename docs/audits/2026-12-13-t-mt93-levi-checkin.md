# Visual audit: Levi card check-in below md (T-MT93, #705)

Skill frontend-visual-audit at d0bb8679. Fresh migrated scratch DBs (never data/budget.sqlite), uvicorn on a free port per run, Chromium via Playwright, run under the heavy lock. Design ref: docs/design/specs/starter-followups-3.8.1.md (check-in option A). Change: CSS only, inside `@media (width < 48rem)` of `starter-motion.css` (git diff main...HEAD: one hunk, @@ -164); no template change.

Routes: `/today`, Levi card. Widths 1440, 1024, 390, 375 x light, dark (prefers-color-scheme). States (32 snapshots): dormant `[ log something ]`; open (button + "nothing on <weekday>?"); earlier day covered with undo; covered today with undo.

| Route | 1440 | 1024 | 390 | 375 |
|-------|------|------|-----|-----|
| /today, 4 states, light + dark | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light and dark. Exception: the forced 404/409/500 saves (light runs) each log one Chrome "Failed to load resource" console line (3 per width), provoked and excluded.

Measurement (`.rd-levi__check .rd-btn`, getBoundingClientRect height + Range client-rect line count + right edge inside `.rd-levi`), every state, light and dark:
- 375 and 390: every button is 44 px tall, 1 line, inside the card. "[ nothing to log today ]" 229 x 44, "nothing on <weekday>?" 166 x 44, "undo" 51 x 44, "[ log something ]" 175 x 44 (at 1440). Card 311 px wide at 375, 326 at 390. 0 buttons outside 44 px / 1 line / card in the 32 snapshots.
- 1440 and 1024: same 44 px, 1 line. The CSS diff is entirely inside the below-md media query, so md+ rules are unchanged vs main (card 592 x 137 at 1440, 440 x 178 at 1024; screenshot checked: Levi art, text and button row as before).

Screenshots (viewed 1440 light open, 375 dark earlier-covered): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt93/feat/feat__<state>__<width>__<scheme>.png`, states dormant, open, earlier-covered, today-covered-undo; forced 500: `feat__forced500__375.png`, `feat__forced500__1440.png`. At 375 the card is a two column grid (art | name, status, text) with the check-in row full width below; the covered line and undo sit on one line under the button.

Step 3b:
- Swap targets: `#starter-checkin`, `#starter-live`, `#modal-root` each match exactly 1 element in every state after each swap (open, earlier-covered, today-covered-undo, dormant).
- Duplicate ids after each swap: 0.
- Failing saves: forced 404, 409, 500 on `POST /starter/checkins` at all 4 widths each show a visible in-page alert ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side...") and leave the open button in place (no "covered" line, not left looking saved).
- No arithmetic or float in templates: no template touched (CSS-only change); `checkin-control.html` has no `float`, `/ 100`, `* 100` or `set`. No money printed by the card; items 4 and 5 (money formatting, rendered number vs service) do not apply.
- HX-Trigger: `starter-changed` (emitter: check-in/undo responses) has the listener on `#starter-checkin` (`hx-trigger="starter-changed from:body"`); unchanged.
- Scratch data only.

Findings:
- None. No layout, overflow, duplicate-id, console, request or failing-save finding.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/starter-followups-3.8.1.md
CHECK-UI: PASS (colours, lengths, tokens; base feat/starter-followups; re-run at a12211f4)
ROUTES: /today[Levi card: dormant, open, earlier-covered+undo, today-covered+undo, forced 404/409/500 check-in, Tab order] x 1440/1024/390/375 x light/dark (first pass at e58e9500); re-review at a12211f4: the same states x 390/375 x light/dark (fresh migrated scratch DBs), compared with the handoff page docs/design/starter-followups/pages/today/levi-card--phone.html at 390/375 light/dark. Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uir93/{feat,base,pkg,re}/`.
Checked:
  - Fix works: base at 390 renders `[ nothing to log today ]` 62 px, 2 lines (base/base__open__390__light__card.png). At a12211f4 every `.rd-levi__check .rd-btn` is 44 px, 1 line, inside the card in all 4 states at 390 and 375, both themes. 0 horizontal scroll, overflow, duplicate ids, request failures; console errors only the 3 provoked forced-failure lines.
  - Base UI md+: first pass, feat vs base `.rd-levi` element screenshots at 1440 and 1024, both themes, all states: same size, pixel diff only inside the animated jar art. a12211f4 only edits rules inside `@media (width < 48rem)`.
  - Design system: tokens only, both themes legible, no restyled component.
  - Failing saves: forced 404/409/500 on POST /starter/checkins show the error banner and leave the open button (re-checked at 390/375).
  - Keyboard: Tab from `open →` reaches the check-in controls in visual order, focus ring visible.
  - Re-review, closed: check-in row now 16 px under the jar (gap 8 + padding-top 8), as the package; `[ nothing to log today ]` now 0 18 px padding, 225 x 44, equal to the package button (re/re__earlier-covered__390__light__card.png vs pkg/pkg__open__390__light__card.png).
FINDINGS:
  - RETURN handoff /today[open, earlier-covered, today-covered-undo] @ 390 and 375 light+dark (still open at a12211f4, part of the first pass's padding finding): the link buttons (`nothing on <day>?`, `undo`) keep 0 10 px padding (space-2-5); the package gives them 18 px (space-4-5) inline below md (docs/design/starter-followups/static/css/starter-followups.css:375-381), so in the package `nothing on saturday?` lines up under the button label and here it starts 8 px left of it (measured: package link 182 px wide, padding 10px 18px; feat 166 px, padding 0 10px). Not listed as a design deviation. Fix: `padding-inline: var(--space-4-5)` on `.rd-levi__check .rd-btn--link` below md, or list it under `## Design deviations` in the PR with a reason (it does not change the design's intent, so a listed deviation closes it). (re/crop__open-checkrow__390__light.png vs pkg/pkg__open__390__light__card.png, src/budget_planner/web/static/rd/css/components/starter-motion.css:174)
SUGGESTIONS:
  - `open →` in the card head is 20 px tall at 375/390 (below size-control 44). Same on base; not this change.
  - Header at 390: the Levi badge overlaps the "Rising Dough" wordmark (feat/feat__open__390__dark.png). Same on base; owned by the header item #682.
  - A failed check-in shows its banner at the top of the page, off-screen when the card is scrolled into view at 375. Same on base; consider the toast region instead.
VERDICT: RETURN
