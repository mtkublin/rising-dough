# Frontend visual audit: starter CSS and Levi art (T-GS17a, #296)

Date 2026-12-12. Branch wi/feat/starter/T-GS17a at 7dfb312e. Skill run: frontend-visual-audit (Playwright, headless Chromium), under the heavy lock, on a scratch copy of data/demo.sqlite (logged in once with a scratch user; never data/budget.sqlite).

Change: starter.css, starter-motion.css, 14 `--starter-*` tokens, 10 Levi art/badge partials, starter section on /dev/components.

## Routes x viewports x themes

Route: `/dev/components` (whole page incl. the starter section). Every row below has horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0 (HTTP >=400 also counted), brokenImages=0, 10 `.rd-starter` elements.

| Viewport | Light | Dark |
|----------|-------|------|
| 1440 | 0/0/0/0/0 | 0/0/0/0/0 |
| 1024 | 0/0/0/0/0 | 0/0/0/0/0 |
| 375  | 0/0/0/0/0 | 0/0/0/0/0 |

(order: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures)

Reduced motion (`prefers-reduced-motion: reduce`, 1440, light and dark): 0 running animations on the page (147 running with no preference: rd-starter-* loops and rd-pulse). Diagnostics also 0 in these two rows.

## Step 3b

- Template logic: `rg` over fragments/starter/*.html and the starter section of pages/dev/components.html finds no arithmetic, float, set blocks or currency literals.
- The page has no form and no hx-target/hx-swap (counted in the DOM: 0 forms in the starter section, 0 hx-target), so there are no swap targets or failing saves to force; no money values rendered in the section.

## Screenshots (viewed)

Scratch dir /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/04200268-02fc-4d6a-96c0-998213d3c976/scratchpad/out: desktop/tablet/mobile_{light,dark}_no-preference.png (full page), starter_*.png (section), *_reduce.png. Checked: 5 card states and 5 badges render in both themes, palette and contrast read well on dark, no clipping at 375 (cards stack one per row; the fixed bottom nav overlaps only inside the element screenshot, it is the page shell), the rest of the page shows no regression from the token/CSS import.

## Package comparison

docs/design/goals-starter/ draws only the rising state (pages/starter/drawer.html: badge, compact, card). The app's rising card and badge match it (same jar, palette, face, crest) in both themes. dormant, sleepy, bubbly, overflowing have no package reference. Accepted deviations: sleepy/bubbly/overflowing badges derived from the rising badge (#605); rd-starter__* class renames.

## Findings

None.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/components.html
CHECK-UI: PASS (colours, lengths, tokens; HINTs: new-component .rd-starter, 10 new-template starter partials, 14 --starter-* tokens and motion custom properties, all from the accepted goals-starter handoff)
ROUTES: /dev/components[starter section: 5 card states, 5 badges; idle motion; prefers-reduced-motion] x 1440/1024/375 x light/dark (ui-reviewer run on 40551f61, scratch copy of data/demo.sqlite; screenshots and result.json in /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/04200268-02fc-4d6a-96c0-998213d3c976/scratchpad/uirev/out)
FINDINGS:
  - RETURN handoff /dev/components[idle motion, all card states] @ 1440/1024/375 light+dark: the per-cell sequence index rule is broken by stray commas between rules (`{ --n: 0; }, .rd-starter .rd-starter__trail > :nth-child(2) ...`), so the browser drops every rule after nth-child(1). `--n` is unset on 8 of 9 sleep-bubble cells (dormant, sleepy), 12/13 (sleepy), 29/31 (bubbly), 40/43 (rising) and 7/9 (overflowing) trail cells, their `calc(var(--n) * ...)` animation is invalid and computes to `none`: the sleep bubble and rising-bubble trails show one blinking cell instead of the MOTION-SPEC sequence. The handoff static/css/starter-motion.css:21 has no commas. Evidence: computed style counts in /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/04200268-02fc-4d6a-96c0-998213d3c976/scratchpad/uirev/out/result.json ("anim"), /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/04200268-02fc-4d6a-96c0-998213d3c976/scratchpad/uirev/out/starter_desktop_light_no-preference_t0.png..t2.png. Code: src/budget_planner/web/static/rd/css/components/starter-motion.css:41 (and the same text in app.bundle.css).
  - ESCALATE handoff /dev/components[badges] @ all widths light+dark: badge-sleepy, badge-bubbly and badge-overflowing are byte-identical to badge-rising (art and motion), so the badge does not show sleepy, bubbly or overflowing, against spec goals-starter.md §3 ("it shows the state"). Listed deviation (#605, open, needs-info, no operator answer yet). Acceptable as catalogue placeholders only if the operator agrees and #605 blocks the header badge task. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/04200268-02fc-4d6a-96c0-998213d3c976/scratchpad/uirev/out/starter_desktop_light_no-preference.png, src/budget_planner/web/templates/fragments/starter/badge-sleepy.html:1)
SUGGESTIONS:
  - Stills match the handoff cards (dormant, sleepy, bubbly, rising, overflowing) and the two drawn badges in both themes; dark is legible (ink face on light dough, jar walls visible). Reduced motion: 0 running animations, stills as drawn.
  - The catalogue badges sit without the 32 px slot circle the handoff draws; fine for the art partials, the slot belongs to the header-badge task.
  - Art is aria-hidden with focusable=false as the deviation states; no interactive control in this item, so keyboard and focus order are not in scope here.
VERDICT: RETURN
