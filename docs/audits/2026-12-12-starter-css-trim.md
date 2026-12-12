# Visual audit: starter CSS out of the app bundle (T-MT75, #662)

`starter-motion.css` (idle loops, card sizes, pops; wrapped in `@layer components`) left `app.bundle.css` (stylesheet budget); `/dev/components`, the only page that draws an animated Levi, links it from `head_extra`. `starter.css` (badge, cell bands, flashes) stays in the bundle. Skill frontend-visual-audit, scratch copy of demo.sqlite, Playwright, light and dark.

| Route | Viewports | Result |
|-------|-----------|--------|
| /dev/components | 1440, 1024, 375 | horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0; 10 `.rd-starter`, card 200px, badge 30px, pops opacity 0, dough fill rgb(239, 194, 127) light and rgb(244, 228, 193) dark, 251 running animations (same as the T-GS17a audit) |
| /today, /settings | 1440, 1024, 375 | the five diagnostics all 0; no `.rd-starter` drawn, no CSS change expected |

Screenshots: scratchpad `T-MT75/comp-{light,dark}-{1440,1024,375}.png`.

Gzip -9 of `app.bundle.css`: 39223 B before T-GS17a, 41596 B at the start of this item, 40167 B now (starter.css 840 B and the tokens remain); starter-motion.css 1496 B. Step 3b: no template logic changed beyond two `<link>` tags.

Findings: none.

## Card fed and waking (UI review return)

Only the sheen flash crossed files at equal specificity. The card's fed and waking flashes now sit in `starter-motion.css` after the idle rule; `starter.css` scopes its two to the badge. Nothing else crosses (`--k`, colours, sizes have no counterpart in the other file; the reduced-motion blocks set the same values). The link test keys on `rd-starter--card`/`--compact` in any template.

Computed `animation-name` on the sheen path of the rising card, /dev/components (1440 light and 375 dark, same both): idle `rd-starter-rise`; `--fed` `rd-starter-flash`; `--waking` `rd-starter-flash`; idle again after removal. Badge: idle none, fed and waking `rd-starter-flash`. 251 animations as before.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (Levi motion reference: docs/design/goals-starter/MOTION-SPEC.md)
CHECK-UI: PASS (HINT new-property `--k`, starter.css:76: moved from starter-motion.css, not new)
ROUTES: /dev/components[idle, reduced-motion, fed, waking], /today, /settings x 1440/1024/375 x light/dark; 6eb48e5e against feat/starter e29725e0, scratch copies of demo.sqlite
Evidence: five diagnostics 0 on all 30 rows; /today, /settings pixel-identical to base; Levi section pixel-identical (animations paused, idle and reduced motion); 580 `.rd-starter` nodes: computed sizes, fills, animations, transitions equal (opacity only mid-animation); 251 animations both sides. Fed and waking on all 10 Levis at 1440 light and 375 dark: sheen `animation-name` = `rd-starter-flash`, as on base; paused card captures pixel-identical to base. Cross-file scan: the only shared target was the sheen flash (card rule now in starter-motion.css after the idle rule, badge rule in starter.css scoped by `:is(badge)` where the idle rule excludes badges); `--k`, fills, sizes have no counterpart; both reduced-motion blocks set the same `!important` values. No bundled rule needs to beat a page-scoped one. Header (starter-motion.css:1-4) states the layer-order rule. Link test keys on `rd-starter--card`/`--compact` in any template (passes; one drawer: pages/dev/components.html). Shots: scratchpad `uir75b/`.
FINDINGS:
  - (closed) RETURN round 1, card fed/waking flash overridden by the idle sheen: fixed in 6eb48e5e, verified above.
SUGGESTIONS:
  - starter-motion.css:130 says the card flash rules have "equal specificity" to the idle rule; with `.rd-starter--fed` added they are (0,5,1) vs (0,4,1), so they win on specificity as well as order. Correct the comment when next touched.
  - T-GS17/T-GS18: list each card-drawing fragment in `FRAGMENT_HOSTS`; if the drawer lands in a layout on every page, revisit whether page-scoping still pays.
VERDICT: PASS
