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
